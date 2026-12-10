"""Multichannel EXR AOV unpacker for the Film 304 TouchDesigner pipeline.

Uses Arnold's bundled oiiotool to unpack multichannel farm EXRs into
TouchDesigner-friendly sibling AOVs:

  <stem>_Z.exr   float32, R=G=B=Z depth, A=1.0 (TD `hasD = step(0.05, dSamp.a)`)
  <stem>_N.exr   half16,  world-space normals encoded 0.5*N+0.5, A=1.0
  <stem>_ID.exr  half16,  semantic RGB cryptomatte buckets, A=1.0
                  R = frosted glass / door / window
                  G = characters & spider
                  B = props / coffee / floor

Supports both farm layouts:
  * locked cams (is_static_bg=true): BG_Set held frame + CHR_Beauty seq on 2s
  * moving cams (is_static_bg=false): single combined EXR or BG+CHR on 2s

CLI:
  python exr_aov_unpacker.py <exr_path> [cache_dir]
  python exr_aov_unpacker.py --inspect <exr_path>
  python exr_aov_unpacker.py --selftest
"""
from __future__ import annotations

import csv
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

OIIO = os.environ.get(
    "FILM304_OIIOTOOL",
    "C:/Program Files/Autodesk/Arnold/Maya2027/bin/oiiotool.exe",
)

GLASS_RE = re.compile(r"glass|frost|window|pane|door", re.IGNORECASE)
CHAR_RE = re.compile(r"spider|sam|dana|guy|albert|swatter|chr_", re.IGNORECASE)
PROP_RE = re.compile(r"coffee|espresso|mug|cup|kettle|floor|vct|counter", re.IGNORECASE)

FRAME_RE = re.compile(r"^(?P<stem>.+?)[._](?P<frame>\d{2,6})\.(?P<ext>exr|png|jpg|jpeg|tif|tiff|dpx)$", re.IGNORECASE)


def _run(cmd, check=True):
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if check and proc.returncode != 0:
        raise RuntimeError("command failed ({}): {}\n{}".format(proc.returncode, " ".join(cmd), proc.stderr[-500:]))
    return proc


def inspect_exr_channels(exr_path):
    """Parse `oiiotool --info -v` into a structured channel/format report."""
    proc = _run([OIIO, "--info", "-v", exr_path])
    out = proc.stdout
    info = {
        "path": exr_path,
        "exists": os.path.isfile(exr_path),
        "channels": [],
        "width": None,
        "height": None,
        "pixel_type": "",
        "compression": "",
        "color_space": "",
        "filter": "",
        "has_z": False,
        "has_normals": False,
        "normal_layout": "",
        "crypto_object_layers": [],
        "crypto_material_layers": [],
        "cryptomatte_manifests": {},
        "raw_head": out[:400],
    }
    if not info["exists"]:
        return info
    first = ""
    for line in out.splitlines():
        if " x " in line and "channel" in line and not first:
            first = line.strip()
    m = re.search(r":\s*(\d+)\s*x\s*(\d+),\s*(\d+) channel, (\w+)", out)
    if m:
        info["width"] = int(m.group(1))
        info["height"] = int(m.group(2))
        info["pixel_type"] = m.group(4)
    mc = re.search(r"channel list:\s*(.+)", out)
    if mc:
        raw_chans = [c.strip() for c in mc.group(1).split(",")]
        # oiiotool annotates entries with type suffixes like "Z (half)" -- strip them
        info["channels"] = [re.sub(r"\s*\([^)]*\)\s*$", "", c) for c in raw_chans]
    chans = set(info["channels"])
    info["has_z"] = "Z" in chans
    if {"N.X", "N.Y", "N.Z"} <= chans:
        info["has_normals"] = True
        info["normal_layout"] = "N.XYZ"
    elif {"N.R", "N.G", "N.B"} <= chans:
        info["has_normals"] = True
        info["normal_layout"] = "N.RGB"
    info["crypto_object_layers"] = sorted(
        c.rsplit(".", 1)[0] for c in chans if re.match(r"crypto_object\d\d\.R$", c)
    )
    info["crypto_material_layers"] = sorted(
        c.rsplit(".", 1)[0] for c in chans if re.match(r"crypto_material\d\d\.R$", c)
    )
    mf = re.search(r'arnold/aovs/RGBA/filter: "([^"]+)"', out)
    if mf:
        info["filter"] = mf.group(1)
    mc2 = re.search(r'compression: "([^"]+)"', out)
    if mc2:
        info["compression"] = mc2.group(1)
    cs = re.search(r'oiio:ColorSpace: "([^"]+)"', out)
    if cs:
        info["color_space"] = cs.group(1)
    for hm in re.finditer(r'cryptomatte/(\w+)/manifest: "(\{.*?\})"\s*$', out, re.M):
        hsh, payload = hm.group(1), hm.group(2)
        name_m = re.search(r"cryptomatte/{}/name: \"([^\"]+)\"".format(hsh), out)
        try:
            manifest = json.loads(payload)
        except Exception:
            manifest = {}
        info["cryptomatte_manifests"][name_m.group(1) if name_m else hsh] = {
            "hash": hsh,
            "manifest": manifest,
        }
    return info


def crypto_id_to_float(hex_id):
    """MurmurHash3 32-bit cryptomatte hex id -> stored float32.

    VERIFIED against scene35_aitoon_f0080_raw.exr (2026-12-10): the float32
    values in crypto_objectNN.R/B channels match struct.unpack('>f') -- the
    big-endian interpretation of the manifest hex bytes (42/42 object ids
    matched vs 0/42 for little-endian).
    """
    return struct.unpack(">f", bytes.fromhex(hex_id.zfill(8)))[0]


def _oiio_extract_rgba(exr_path, layer_prefix, out_exr):
    """Extract one crypto layer (or any dotted 4-channel group) as R,G,B,A float EXR."""
    chans = "{0}.R,{0}.G,{0}.B,{0}.A".format(layer_prefix)
    _run([OIIO, exr_path, "--ch", chans, "--chnames", "R,G,B,A", "-d", "float", "-o", out_exr])


def _oiio_to_tiff(exr_path, tif_path, as_float=True):
    cmd = [OIIO, exr_path]
    if as_float:
        cmd += ["-d", "float"]
    cmd += ["-o", tif_path]
    _run(cmd)


def _write_exr_via_tiff(arr_rgba_float32, out_exr, half=True):
    """Write an HxWx4 float32 numpy array (R,G,B,A positional order) to EXR
    through a float TIFF + oiiotool.

    VERIFIED 2026-12-10: cv2.imwrite treats input arrays as B,G,R,A ordered and
    swaps to RGB(A) when writing TIFF planes, so we pre-swap the RGB triplet.
    End-to-end constant-channel probe: array[...,2]=0.55 lands in EXR R,
    array[...,0]=0.11 lands in EXR B after the swap.
    """
    cv2 = _cv2()
    arr_bgra = arr_rgba_float32.copy()
    arr_bgra[..., 0] = arr_rgba_float32[..., 2]
    arr_bgra[..., 2] = arr_rgba_float32[..., 0]
    tmpd = tempfile.mkdtemp(prefix="film304_exr_")
    tif = os.path.join(tmpd, "tmp.tif").replace("\\", "/")
    try:
        if not cv2.imwrite(tif, arr_bgra):
            raise RuntimeError("cv2.imwrite failed for " + tif)
        cmd = [OIIO, tif]
        cmd += ["-d", "half" if half else "float"]
        cmd += ["-o", out_exr]
        _run(cmd)
    finally:
        try:
            os.remove(tif)
            os.rmdir(tmpd)
        except OSError:
            pass
    return out_exr


def _cv2():
    import cv2  # noqa: WPS433 -- lazy import so inspect works without cv2
    return cv2


def _np():
    import numpy as np  # noqa: WPS433
    return np


def unpack_exr_frame(exr_path, cache_dir, force=False):
    """Unpack one multichannel EXR frame into _Z/_N/_ID sibling EXRs + manifest.

    Returns dict with keys: z, normal, id, manifest, cached.
    """
    np = _np()
    cv2 = _cv2()
    exr_path = str(exr_path).replace("\\", "/")
    os.makedirs(cache_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(exr_path))[0]
    manifest_path = os.path.join(cache_dir, stem + "_unpack_manifest.json").replace("\\", "/")
    z_out = os.path.join(cache_dir, stem + "_Z.exr").replace("\\", "/")
    n_out = os.path.join(cache_dir, stem + "_N.exr").replace("\\", "/")
    id_out = os.path.join(cache_dir, stem + "_ID.exr").replace("\\", "/")

    src_stat = os.stat(exr_path) if os.path.isfile(exr_path) else None
    if src_stat is None:
        raise FileNotFoundError(exr_path)
    src_sig = {"mtime": src_stat.st_mtime, "size": src_stat.st_size}

    if not force and os.path.isfile(manifest_path):
        try:
            old = json.load(open(manifest_path, "r", encoding="utf-8"))
            if old.get("source_mtime") == src_sig["mtime"] and old.get("source_size") == src_sig["size"]:
                outs = old.get("outputs", {})
                if all((not p) or os.path.isfile(p) for p in outs.values()):
                    return {
                        "z": outs.get("z", ""),
                        "normal": outs.get("normal", ""),
                        "id": outs.get("id", ""),
                        "manifest": manifest_path,
                        "cached": True,
                    }
        except Exception:
            pass

    info = inspect_exr_channels(exr_path)
    tmpd = tempfile.mkdtemp(prefix="film304_unpack_").replace("\\", "/")
    outputs = {"z": "", "normal": "", "id": ""}
    report = {
        "source": exr_path,
        "source_mtime": src_sig["mtime"],
        "source_size": src_sig["size"],
        "width": info["width"],
        "height": info["height"],
        "filter": info["filter"],
        "color_space": info["color_space"],
        "channels_found": len(info["channels"]),
        "outputs": outputs,
    }

    try:
        # ---- Z depth: pure-oiiotool replication, verified R=G=B=Z, A=1.0, float32 ----
        if info["has_z"]:
            _run([
                OIIO, exr_path,
                "--ch", "R=Z,G=Z,B=Z,A=1.0",
                "-d", "float",
                "-o", z_out,
            ])
            chk = _run([OIIO, "--info", z_out]).stdout
            report["z_output_info"] = chk.strip().splitlines()[-1] if chk.strip() else ""
            outputs["z"] = z_out
            report["z_format"] = "float32_RRRA1"

        # ---- normals: extract N triplet, encode 0.5*N+0.5 in numpy, write half16 ----
        if info["has_normals"]:
            if info["normal_layout"] == "N.XYZ":
                chspec = "N.X,N.Y,N.Z,A"
            else:
                chspec = "N.R,N.G,N.B,A"
            n_src = os.path.join(tmpd, "n_src.exr").replace("\\", "/")
            _run([OIIO, exr_path, "--ch", chspec, "--chnames", "R,G,B,A", "-d", "float", "-o", n_src])
            n_tif = os.path.join(tmpd, "n_src.tif").replace("\\", "/")
            _oiio_to_tiff(n_src, n_tif)
            narr = cv2.imread(n_tif, cv2.IMREAD_UNCHANGED)
            if narr is None or narr.ndim != 3 or narr.shape[2] < 3:
                raise RuntimeError("failed reading extracted normals TIFF")
            narr = narr.astype(np.float32)
            # cv2.imread returns BGRA ordering: [...,2]=R=N.x, [...,1]=G=N.y, [...,0]=B=N.z
            enc = np.zeros((narr.shape[0], narr.shape[1], 4), dtype=np.float32)
            enc[..., 0] = np.clip(narr[..., 2] * 0.5 + 0.5, 0.0, 1.0)
            enc[..., 1] = np.clip(narr[..., 1] * 0.5 + 0.5, 0.0, 1.0)
            enc[..., 2] = np.clip(narr[..., 0] * 0.5 + 0.5, 0.0, 1.0)
            enc[..., 3] = 1.0
            _write_exr_via_tiff(enc, n_out, half=True)
            outputs["normal"] = n_out
            report["normal_space"] = "world_encoded_01_half16"

        # ---- cryptomatte object mattes -> semantic RGB buckets ----
        crypto_layers = info["crypto_object_layers"]
        obj_manifest = {}
        for cname, centry in info["cryptomatte_manifests"].items():
            if cname == "crypto_object":
                obj_manifest = centry.get("manifest", {})
        if crypto_layers and obj_manifest:
            id_float = {}
            for name, h in obj_manifest.items():
                try:
                    id_float.setdefault(crypto_id_to_float(h), name)
                except Exception:
                    pass
            accum_r = np.zeros((info["height"], info["width"]), dtype=np.float32)
            accum_g = np.zeros_like(accum_r)
            accum_b = np.zeros_like(accum_r)
            matched_objects = {"glass": set(), "character": set(), "prop": set(), "other": set()}

            pair_specs = []
            for layer in crypto_layers[:3]:
                pair_specs.append((layer, "R", "G"))
                pair_specs.append((layer, "B", "A"))

            layer_pixels = {}
            for layer in crypto_layers[:3]:
                lexr = os.path.join(tmpd, layer + ".exr").replace("\\", "/")
                _oiio_extract_rgba(exr_path, layer, lexr)
                ltif = os.path.join(tmpd, layer + ".tif").replace("\\", "/")
                _oiio_to_tiff(lexr, ltif)
                arr = cv2.imread(ltif, cv2.IMREAD_UNCHANGED)
                if arr is None or arr.ndim != 3 or arr.shape[2] < 4:
                    continue
                layer_pixels[layer] = arr.astype(np.float32)

            chan_index = {"B": 0, "G": 1, "R": 2, "A": 3}  # cv2.imread reorders float TIFFs to BGRA
            for layer, id_chan, cov_chan in pair_specs:
                arr = layer_pixels.get(layer)
                if arr is None:
                    continue
                ids = arr[..., chan_index[id_chan]]
                covs = arr[..., chan_index[cov_chan]]
                uniq = np.unique(ids[ids != 0.0])
                for val in uniq:
                    name = id_float.get(float(val))
                    if name is None:
                        continue
                    mask = (ids == val).astype(np.float32) * covs
                    low = name.lower()
                    if GLASS_RE.search(low):
                        accum_r += mask
                        matched_objects["glass"].add(name)
                    elif CHAR_RE.search(low):
                        accum_g += mask
                        matched_objects["character"].add(name)
                    elif PROP_RE.search(low):
                        accum_b += mask
                        matched_objects["prop"].add(name)
                    else:
                        matched_objects["other"].add(name)

            out = np.zeros((info["height"], info["width"], 4), dtype=np.float32)
            out[..., 0] = np.clip(accum_r, 0.0, 1.0)
            out[..., 1] = np.clip(accum_g, 0.0, 1.0)
            out[..., 2] = np.clip(accum_b, 0.0, 1.0)
            out[..., 3] = 1.0
            _write_exr_via_tiff(out, id_out, half=True)
            outputs["id"] = id_out
            report["crypto_objects_matched"] = {k: sorted(v) for k, v in matched_objects.items()}
            report["crypto_object_counts"] = {k: len(v) for k, v in matched_objects.items()}
            report["crypto_endianness"] = "big-endian (>f) -- verified against scene35_aitoon_f0080_raw.exr"
            report["id_coverage_mean"] = {
                "glass_R": float(accum_r.mean()),
                "character_G": float(accum_g.mean()),
                "prop_B": float(accum_b.mean()),
            }

        with open(manifest_path, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2)
            fh.write("\n")
    finally:
        import shutil
        shutil.rmtree(tmpd, ignore_errors=True)

    return {"z": outputs["z"], "normal": outputs["normal"], "id": outputs["id"], "manifest": manifest_path, "cached": False}


# ---------------------------------------------------------------------------
# Manifest loading + shot plan resolution
# ---------------------------------------------------------------------------
def load_exr_manifest(manifest_csv_path):
    """Parse pipeline/exr_manifest.csv -> list of shot dicts."""
    rows = []
    if not os.path.isfile(manifest_csv_path):
        return rows
    with open(manifest_csv_path, "r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            if not row or not row.get("shot_id"):
                continue
            rows.append({
                "shot_id": row.get("shot_id", "").strip(),
                "bg_path": (row.get("bg_path") or "").strip(),
                "chr_path": (row.get("chr_path") or "").strip(),
                "start_frame": int(row.get("start_frame") or 1),
                "end_frame": int(row.get("end_frame") or 1),
                "step": int(row.get("step") or 1),
                "is_static_bg": str(row.get("is_static_bg") or row.get("is_locked_cam") or "").strip().lower() in ("1", "true", "yes"),
                "render_mode": (row.get("render_mode") or "").strip(),
                "exr_path": (row.get("exr_path") or "").strip(),
                "is_glass_split": str(row.get("is_glass_split") or "").strip().lower() in ("1", "true", "yes"),
            })
    return rows


def expand_frame_pattern(pattern):
    """Expand a #### style frame pattern (or folder) against real files on disk.

    Returns sorted list of dicts: [{'frame': int, 'path': str, 'bytes': int}].
    """
    pattern = str(pattern or "").replace("\\", "/")
    frames = []
    if not pattern:
        return frames
    if os.path.isdir(pattern):
        folder, rx = pattern, None
        try:
            for fn in os.listdir(folder):
                m = FRAME_RE.match(fn)
                if m:
                    fp = (folder.rstrip("/") + "/" + fn).replace("\\", "/")
                    frames.append({
                        "frame": int(m.group("frame")),
                        "path": fp,
                        "bytes": os.path.getsize(fp) if os.path.isfile(fp) else 0,
                    })
        except OSError:
            pass
    elif "####" in pattern or re.search(r"#+", os.path.basename(pattern)):
        hashes = re.search(r"(#+)", os.path.basename(pattern))
        width = len(hashes.group(1)) if hashes else 4
        folder = os.path.dirname(pattern) or "."
        stem_pre = os.path.basename(pattern).split("#")[0]
        ext = os.path.splitext(pattern)[1]
        try:
            for fn in os.listdir(folder):
                m = FRAME_RE.match(fn)
                if not m:
                    continue
                if not fn.startswith(stem_pre) or not fn.lower().endswith(ext.lower()):
                    continue
                fp = (folder.rstrip("/") + "/" + fn).replace("\\", "/")
                frames.append({
                    "frame": int(m.group("frame")),
                    "path": fp,
                    "bytes": os.path.getsize(fp) if os.path.isfile(fp) else 0,
                })
        except OSError:
            pass
    elif os.path.isfile(pattern):
        m = FRAME_RE.match(os.path.basename(pattern))
        frames.append({
            "frame": int(m.group("frame")) if m else 1,
            "path": pattern,
            "bytes": os.path.getsize(pattern),
        })
    frames.sort(key=lambda r: r["frame"])
    return frames


def resolve_shot_plan(row, project_root, cache_root, unpack_aovs=True):
    """Resolve one manifest row into a full playback plan for TouchDesigner.

    Handles:
      * locked cams (is_static_bg=true): held BG_Set frame + CHR_Beauty seq on 2s
      * moving cams: single combined EXR (bg_path only) or BG+CHR on 2s

    Returns a plan dict with explicit per-frame file lists, unpacked AOV paths,
    missing/zero-byte flags, and layout classification.
    """
    plan = {
        "shot_id": row.get("shot_id", ""),
        "is_static_bg": bool(row.get("is_static_bg")),
        "start_frame": row.get("start_frame", 1),
        "end_frame": row.get("end_frame", 1),
        "step": max(1, int(row.get("step") or 1)),
        "bg_frames": [],
        "chr_frames": [],
        "layout": "moving_combined",
        "missing_frames": [],
        "zero_byte_frames": [],
        "aovs": {},
        "errors": [],
    }
    bg = (row.get("bg_path") or "").replace("\\", "/")
    chrP = (row.get("chr_path") or "").replace("\\", "/")
    if bg and not os.path.isabs(bg):
        bg = os.path.join(project_root, bg).replace("\\", "/")
    if chrP and not os.path.isabs(chrP):
        chrP = os.path.join(project_root, chrP).replace("\\", "/")

    plan["bg_frames"] = expand_frame_pattern(bg) if bg else []
    plan["chr_frames"] = expand_frame_pattern(chrP) if chrP else []

    if plan["is_static_bg"]:
        plan["layout"] = "locked_bg_chr"
    elif plan["chr_frames"]:
        plan["layout"] = "moving_bg_chr"
    else:
        plan["layout"] = "moving_combined"

    for fr in plan["bg_frames"] + plan["chr_frames"]:
        if fr["bytes"] == 0:
            plan["zero_byte_frames"].append(fr["frame"])

    if not plan["bg_frames"] and not plan["chr_frames"]:
        plan["missing_frames"].append("all")
        plan["errors"].append("no frame files found for bg or chr paths")
    else:
        expected = list(range(plan["start_frame"], plan["end_frame"] + 1, plan["step"]))
        if plan["layout"] == "locked_bg_chr":
            have = {fr["frame"] for fr in plan["chr_frames"]}
        elif plan["layout"] == "moving_combined":
            have = {fr["frame"] for fr in plan["bg_frames"]}
        else:
            have = {fr["frame"] for fr in plan["bg_frames"]} | {fr["frame"] for fr in plan["chr_frames"]}
        missing = [f for f in expected if f not in have]
        if missing:
            plan["missing_frames"] = missing

    if unpack_aovs:
        cache_dir = os.path.join(cache_root, plan["shot_id"] or "unnamed").replace("\\", "/")
        aov_sources = []
        if plan["layout"] == "moving_combined":
            aov_sources = [fr["path"] for fr in plan["bg_frames"]]
        elif plan["bg_frames"]:
            aov_sources = [plan["bg_frames"][0]["path"]]
        elif plan["chr_frames"]:
            aov_sources = [plan["chr_frames"][0]["path"]]
        for src in aov_sources[:1]:
            try:
                res = unpack_exr_frame(src, cache_dir)
                plan["aovs"][os.path.basename(src)] = res
            except Exception as exc:
                plan["errors"].append("unpack failed for {}: {}".format(src, exc))
    return plan


# ---------------------------------------------------------------------------
# Self-test: synthetic N+Z EXR roundtrip (Test C)
# ---------------------------------------------------------------------------
def selftest():
    """Create a synthetic EXR with N+Z via oiiotool, unpack it, verify formats."""
    np = _np()
    cv2 = _cv2()
    tmpd = tempfile.mkdtemp(prefix="film304_selftest_").replace("\\", "/")
    results = {}
    try:
        noise = os.path.join(tmpd, "noise.exr").replace("\\", "/")
        _run([OIIO, "--pattern", "noise", "64x64", "4", "-d", "float", "-o", noise])
        src = os.path.join(tmpd, "synthetic_multichannel.exr").replace("\\", "/")
        # gaussian noise is signed -> perfect stand-in for signed world normals.
        # Z duplicates R (positive-ish noise magnitude is fine for format verification).
        _run([
            OIIO, noise,
            "--ch", "R,G,B,A,Z=R,N.X=G,N.Y=B,N.Z=R",
            "-d", "float", "-o", src,
        ])
        info = inspect_exr_channels(src)
        results["synthetic_channels"] = info["channels"]
        results["has_z"] = info["has_z"]
        results["has_normals"] = info["has_normals"]
        results["normal_layout"] = info["normal_layout"]

        outdir = os.path.join(tmpd, "out").replace("\\", "/")
        res = unpack_exr_frame(src, outdir, force=True)
        results["unpack"] = {k: res[k] for k in ("z", "normal", "id")}

        zchk = _run([OIIO, "--info", res["z"]]).stdout
        results["z_info"] = zchk.strip().splitlines()[-1] if zchk.strip() else ""
        results["z_is_float"] = "float" in zchk
        nchk = _run([OIIO, "--info", res["normal"]]).stdout if res["normal"] else ""
        results["n_info"] = nchk.strip().splitlines()[-1] if nchk.strip() else ""
        results["n_is_half"] = "half" in nchk

        # numeric verification against the source noise pixels
        ntif = os.path.join(tmpd, "nsrc.tif").replace("\\", "/")
        _oiio_to_tiff(noise, ntif)
        srcarr = cv2.imread(ntif, cv2.IMREAD_UNCHANGED).astype(np.float32)
        # cv2 ordering is BGRA: [...,2]=R, [...,1]=G, [...,0]=B
        # synthetic combo: Z=R, N.X=G, N.Y=B, N.Z=R
        nvecs = np.stack([srcarr[..., 1], srcarr[..., 0], srcarr[..., 2]], axis=-1)

        if res["normal"]:
            ntif2 = os.path.join(tmpd, "nverify.tif").replace("\\", "/")
            _oiio_to_tiff(res["normal"], ntif2)
            narr = cv2.imread(ntif2, cv2.IMREAD_UNCHANGED).astype(np.float32)
            rgb = narr[..., 0:3][..., ::-1]  # cv2 BGR -> RGB
            alpha = narr[..., 3]
            results["n_range"] = [float(rgb.min()), float(rgb.max())]
            results["n_in_01"] = bool(rgb.min() >= 0.0 and rgb.max() <= 1.0)
            results["n_alpha_one"] = bool(np.all(alpha == 1.0))
            dec = rgb * 2.0 - 1.0
            err = float(np.abs(dec - nvecs).max())
            results["n_decode_max_err"] = err
            results["n_decode_ok"] = err < 0.01

        ztif = os.path.join(tmpd, "zverify.tif").replace("\\", "/")
        _oiio_to_tiff(res["z"], ztif)
        zarr = cv2.imread(ztif, cv2.IMREAD_UNCHANGED).astype(np.float32)
        # Z output replicates depth into R=G=B so cv2 channel order is irrelevant here;
        # synthetic Z == noise R (cv2 index 2)
        zerr = float(np.abs(zarr[..., 0] - srcarr[..., 2]).max())
        results["z_max_err_vs_R"] = zerr
        results["z_alpha_one"] = bool(np.all(zarr[..., 3] == 1.0))
        results["z_channels_equal"] = bool(np.all(zarr[..., 0] == zarr[..., 1]) and np.all(zarr[..., 1] == zarr[..., 2]))
        results["z_ok"] = zerr < 0.01 and results["z_alpha_one"] and results["z_channels_equal"]
        results["ok"] = bool(results.get("z_ok") and results.get("n_decode_ok") and results["z_is_float"] and results["n_is_half"])
    finally:
        import shutil
        shutil.rmtree(tmpd, ignore_errors=True)
        results["cleaned"] = not os.path.isdir(tmpd)
    return results


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Multichannel EXR AOV unpacker (oiiotool)")
    ap.add_argument("cmd", nargs="?", help="unpack | inspect | selftest | <exr_path>")
    ap.add_argument("exr", nargs="?", help="exr path (or cache dir in positional fallback)")
    ap.add_argument("pos3", nargs="?", help="cache dir in positional fallback")
    ap.add_argument("--cache", default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--inspect", dest="inspect_flag", default=None)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    def _default_cache(exr):
        return os.path.join(os.path.dirname(exr), "aov_unpacked").replace("\\", "/")

    if args.selftest or args.cmd == "selftest":
        print(json.dumps(selftest(), indent=2))
        sys.exit(0)
    if args.inspect_flag:
        print(json.dumps(inspect_exr_channels(args.inspect_flag), indent=2, default=str))
        sys.exit(0)
    if args.cmd == "inspect" and args.exr:
        print(json.dumps(inspect_exr_channels(args.exr), indent=2, default=str))
        sys.exit(0)
    if args.cmd == "unpack" and args.exr:
        cache = args.cache or _default_cache(args.exr)
        print(json.dumps(unpack_exr_frame(args.exr, cache, force=args.force), indent=2))
        sys.exit(0)
    if args.cmd and args.cmd.lower().endswith(".exr"):
        cache = args.pos3 or args.cache or _default_cache(args.cmd)
        print(json.dumps(unpack_exr_frame(args.cmd, cache, force=args.force), indent=2))
        sys.exit(0)
    ap.print_help()
