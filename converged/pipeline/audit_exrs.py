"""Standalone Hybrid EXR Continuity Auditor & Manifest Builder for Film 304.

Supports both:
  - Locked-cam Hybrid Split: <SHOT_ID>/BG_Set/<SHOT_ID>_BG_Set.####.exr (23-ch multichannel)
                             + <SHOT_ID>/CHR_Beauty/<SHOT_ID>_CHR_Beauty.####.exr (4-ch RGBA)
  - Moving-cam Single Pass : <SHOT_ID>/<SHOT_ID>.####.exr (23-ch multichannel)

Usage:
  python pipeline/audit_exrs.py
  python pipeline/audit_exrs.py --images-dir X:\Farm_Staging\smoke_test\motion_proof\images --out-dir X:\Farm_Staging\smoke_test\motion_proof --rendered-only
"""
import argparse
import csv
import json
import os
import re
import statistics
import subprocess

PIPELINE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(PIPELINE_DIR)
DEFAULT_IMAGES_DIR = os.path.join(PROJECT_ROOT, "images")
SUMMARY_JSON = os.path.join(PIPELINE_DIR, "stamped_shots_summary.json")
OIIOTOOL = r"C:\Program Files\Autodesk\Arnold\Maya2027\bin\oiiotool.exe"

SPLIT_RE = re.compile(r"^(?P<shot_id>.+)_(?P<layer>BG_Set|CHR_Beauty)\.(?P<frame>\d{4})\.exr$")
SINGLE_RE = re.compile(r"^(?P<shot_id>.+)\.(?P<frame>\d{4})\.exr$")
EXR_MAGIC = b"\x76\x2f\x31\x01"
MULTICHANNEL_REQ = ("R", "G", "B", "A", "Z", "N.X", "N.Y", "N.Z", "crypto_object00.R", "crypto_object01.R", "crypto_object02.R")


def norm(p):
    return (p or "").replace("\\", "/")


def check_exr(path, expect_multichannel):
    if os.path.getsize(path) < 32:
        return False, "too_small"
    with open(path, "rb") as f:
        head = f.read(8192)
    if head[:4] != EXR_MAGIC:
        return False, "bad_magic"
    if os.path.isfile(OIIOTOOL):
        proc = subprocess.run([OIIOTOOL, "--info", "-v", path], capture_output=True, text=True, encoding="utf-8", errors="replace")
        out = (proc.stdout or "") + (proc.stderr or "")
        if proc.returncode != 0 or "openexr" not in out.lower():
            return False, out[:160]
        if expect_multichannel:
            missing_ch = [ch for ch in MULTICHANNEL_REQ if ch not in out]
            has_manifest = "cryptomatte/" in out and "/manifest" in out
            if missing_ch or not has_manifest:
                return False, f"missing_channels={missing_ch}, manifest={has_manifest}"
            return True, "oiiotool_multichannel_ok"
        has_rgba = all(ch in out for ch in ("R", "G", "B", "A"))
        no_extra = "Z (" not in out and "crypto_object00" not in out
        return (has_rgba and no_extra), ("oiiotool_rgba4_ok" if (has_rgba and no_extra) else "unexpected_channels_in_chr")
    return True, "magic_ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--images-dir", default=DEFAULT_IMAGES_DIR)
    ap.add_argument("--out-dir", default=PIPELINE_DIR)
    ap.add_argument("--rendered-only", action="store_true")
    args = ap.parse_args()

    images_dir = os.path.abspath(args.images_dir)
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    rel_base = os.path.dirname(images_dir) if args.images_dir != DEFAULT_IMAGES_DIR else PROJECT_ROOT

    stamped_meta = {}
    if os.path.isfile(SUMMARY_JSON):
        with open(SUMMARY_JSON, "r", encoding="utf-8") as f:
            sdata = json.load(f)
        for s in sdata.get("shots", []):
            stamped_meta[s["shot_id"]] = s

    groups = {}
    non_conforming = []

    if os.path.isdir(images_dir):
        for r, ds, fs in os.walk(images_dir):
            if os.path.basename(r).lower() == "tmp":
                continue
            for fn in sorted(fs):
                if not fn.lower().endswith(".exr"):
                    continue
                fp = os.path.join(r, fn)
                rel = norm(os.path.relpath(fp, rel_base))
                ms = SPLIT_RE.match(fn)
                if ms and os.path.basename(os.path.dirname(fp)) == ms.group("layer"):
                    sid = ms.group("shot_id")
                    layer = ms.group("layer")
                    frame = int(ms.group("frame"))
                    groups.setdefault((sid, layer), []).append((frame, fp, rel, os.path.getsize(fp)))
                    continue
                mg = SINGLE_RE.match(fn)
                if mg and os.path.basename(os.path.dirname(fp)) == mg.group("shot_id") and not SPLIT_RE.match(fn):
                    sid = mg.group("shot_id")
                    frame = int(mg.group("frame"))
                    groups.setdefault((sid, "SINGLE"), []).append((frame, fp, rel, os.path.getsize(fp)))
                    continue
                frame_m = re.search(r"(\d{3,4})\.exr$", fn, re.I)
                pad = f"{int(frame_m.group(1)):04d}" if frame_m else "0001"
                guess_shot = os.path.basename(os.path.dirname(fp)) or "SHOT"
                non_conforming.append({
                    "current_rel_path": rel,
                    "proposed_rel_path": f"images/{guess_shot}/{guess_shot}.{pad}.exr",
                    "size_bytes": os.path.getsize(fp),
                })

    audits = {}
    for (sid, bucket), items in sorted(groups.items()):
        items.sort(key=lambda x: x[0])
        frames = [x[0] for x in items]
        sizes = [x[3] for x in items]
        med = statistics.median(sizes) if sizes else 0
        diffs = [b - a for a, b in zip(frames, frames[1:]) if b > a]
        step = min(diffs) if diffs else 2
        expected = list(range(frames[0], frames[-1] + 1, step))
        missing_frames = sorted(set(expected) - set(frames))
        tiny_files = [x[2] for x in items if x[3] == 0 or (med > 0 and x[3] < 0.1 * med)]
        expect_mc = bucket in ("BG_Set", "SINGLE")
        first_ok, first_note = check_exr(items[0][1], expect_multichannel=expect_mc)

        if len(items) > 1:
            if bucket == "SINGLE":
                seq_pattern = norm(os.path.relpath(os.path.join(os.path.dirname(items[0][1]), f"{sid}.####.exr"), rel_base))
            else:
                seq_pattern = norm(os.path.relpath(os.path.join(os.path.dirname(items[0][1]), f"{sid}_{bucket}.####.exr"), rel_base))
        else:
            seq_pattern = items[0][2]

        audits[(sid, bucket)] = {
            "shot_id": sid,
            "bucket": bucket,
            "rendered_count": len(items),
            "start_frame": frames[0],
            "end_frame": frames[-1],
            "detected_step": step,
            "missing_frames": missing_frames,
            "tiny_or_zero_files": tiny_files,
            "header_ok": first_ok,
            "header_note": first_note,
            "median_bytes": int(med),
            "pattern": seq_pattern,
        }

    if args.rendered_only:
        all_shot_ids = sorted({sid for sid, _ in audits.keys()})
    else:
        all_shot_ids = sorted(set(stamped_meta.keys()) | {sid for sid, _ in audits.keys()})

    manifest_rows = []
    for sid in all_shot_ids:
        meta = stamped_meta.get(sid, {})
        bg = audits.get((sid, "BG_Set"))
        ch = audits.get((sid, "CHR_Beauty"))
        sg = audits.get((sid, "SINGLE"))

        is_locked = bool(meta.get("is_locked_cam", bool(bg or ch)))
        render_mode = meta.get("render_mode", "hybrid_split" if is_locked else "single_pass")
        is_glass_split = bool(meta.get("is_glass_split", False))

        primary = ch or bg or sg or {}
        start_f = primary.get("start_frame", meta.get("start_frame", 1))
        end_f = primary.get("end_frame", meta.get("end_frame", start_f))
        step = primary.get("detected_step", meta.get("step", 2))

        if render_mode == "hybrid_split":
            bg_path = bg["pattern"] if bg else "NOT_RENDERED"
            chr_path = ch["pattern"] if ch else "NOT_RENDERED"
            exr_path = ""
        else:
            bg_path = ""
            chr_path = ""
            exr_path = sg["pattern"] if sg else "NOT_RENDERED"

        manifest_rows.append({
            "shot_id": sid,
            "render_mode": render_mode,
            "bg_path": bg_path,
            "chr_path": chr_path,
            "exr_path": exr_path,
            "start_frame": start_f,
            "end_frame": end_f,
            "step": step,
            "is_locked_cam": str(is_locked).lower(),
            "is_glass_split": str(is_glass_split).lower(),
        })

    manifest_csv = os.path.join(out_dir, "exr_manifest.csv")
    manifest_json = os.path.join(out_dir, "exr_manifest.json")
    rename_plan = os.path.join(out_dir, "exr_rename_plan.json")

    fieldnames = ["shot_id", "render_mode", "bg_path", "chr_path", "exr_path", "start_frame", "end_frame", "step", "is_locked_cam", "is_glass_split"]
    with open(manifest_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(manifest_rows)

    rendered_cnt = sum(1 for r in manifest_rows if (r["bg_path"] not in ("", "NOT_RENDERED") or r["chr_path"] not in ("", "NOT_RENDERED") or r["exr_path"] not in ("", "NOT_RENDERED")))
    payload = {
        "shot_count": len(manifest_rows),
        "rendered_shots": rendered_cnt,
        "not_rendered_shots": len(manifest_rows) - rendered_cnt,
        "non_conforming_count": len(non_conforming),
        "audits": list(audits.values()),
        "rows": manifest_rows,
    }
    with open(manifest_json, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    rp = {"non_conforming_count": len(non_conforming), "proposals": non_conforming}
    with open(rename_plan, "w", encoding="utf-8") as f:
        json.dump(rp, f, indent=2)
    logs_rp = os.path.join(os.path.dirname(PROJECT_ROOT), "logs", "exr_rename_plan.json")
    if out_dir == PIPELINE_DIR and os.path.isdir(os.path.dirname(logs_rp)):
        with open(logs_rp, "w", encoding="utf-8") as f:
            json.dump(rp, f, indent=2)

    print("AUDIT_EXRS_DONE", json.dumps({
        "shots": len(manifest_rows),
        "rendered": rendered_cnt,
        "not_rendered": len(manifest_rows) - rendered_cnt,
        "non_conforming": len(non_conforming),
        "csv": norm(manifest_csv),
    }), flush=True)


if __name__ == "__main__":
    main()
