"""Finalize raw Arnold EXR output into the Film 304 contract files.

Uses only stdlib + oiiotool subprocesses; runs under plain python and mayapy.

Contract:
  multi final = 23 channels in exact order:
    R,G,B,A,Z,N.X,N.Y,N.Z,crypto_object.R,crypto_object.G,crypto_object.B,
    crypto_object00.R,.G,.B,.A,crypto_object01.R,.G,.B,.A,crypto_object02.R,.G,.B,.A
    Z and crypto_object00/01/02.* float32, everything else half, zips compression.
  chr final = exactly R,G,B,A half, zips; cryptomatte/* and arnold/aovs/* attrs erased.
  Alpha (both kinds) = union(A, chr_fill.A) = clamp(A + F - A*F, 0, 1) when chr_fill.A exists.

CLI:
  finalize_exr.py --raw-root DIR --out-root DIR [--only REL_PREFIX] [--force] [--delete-raw] [--workers N]
  finalize_exr.py --selftest
"""
import argparse
import concurrent.futures
import os
import re
import subprocess
import sys
import tempfile

PIPELINE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(PIPELINE_DIR)  # the "converged" Maya project
STAGE_ROOT = os.path.dirname(PROJECT_ROOT)

OIIOTOOL = os.environ.get(
    "OIIOTOOL",
    os.path.join(os.environ.get("ARNOLD_BIN", r"C:\Program Files\Autodesk\Arnold\Maya2027\bin"), "oiiotool.exe"),
)

MULTI_CHANNELS = [
    "R", "G", "B", "A", "Z", "N.X", "N.Y", "N.Z",
    "crypto_object.R", "crypto_object.G", "crypto_object.B",
    "crypto_object00.R", "crypto_object00.G", "crypto_object00.B", "crypto_object00.A",
    "crypto_object01.R", "crypto_object01.G", "crypto_object01.B", "crypto_object01.A",
    "crypto_object02.R", "crypto_object02.G", "crypto_object02.B", "crypto_object02.A",
]
MULTI_FLOAT_CHANNELS = {"Z"}
for grp in ("crypto_object00", "crypto_object01", "crypto_object02"):
    for comp in ("R", "G", "B", "A"):
        MULTI_FLOAT_CHANNELS.add(grp + "." + comp)
CHR_CHANNELS = ["R", "G", "B", "A"]

CH_LIST_RE = re.compile(r"^\s*channel list:\s*(.+)$", re.MULTILINE)
CH_TOKEN_RE = re.compile(r"([A-Za-z0-9_.]+)\s*\((half|float|uint8|uint16|uint32|sint32|double)\)")
COMPRESSION_RE = re.compile(r'^\s*compression:\s*"([^"]+)"', re.MULTILINE)
ATTR_KEY_RE = re.compile(r"^    ([^\s].*?):\s", re.MULTILINE)


def norm(p):
    return (p or "").replace("\\", "/")


def run_oiio(args, timeout=600):
    proc = subprocess.run(
        [OIIOTOOL] + args,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode, out


def read_info(path):
    """Return dict with channels {name: type}, compression, attrs (set of keys); None on unreadable."""
    if not os.path.isfile(path):
        return None
    try:
        rc, out = run_oiio(["--info", "-v", path], timeout=120)
    except Exception as e:
        return None
    if rc != 0 or "openexr" not in out.lower():
        return None
    m = CH_LIST_RE.search(out)
    if not m:
        return None
    channels = {}
    order = []
    for tok in m.group(1).split(","):
        tok = tok.strip()
        cm = CH_TOKEN_RE.match(tok)
        if cm:
            channels[cm.group(1)] = cm.group(2)
            order.append(cm.group(1))
        elif tok:
            channels[tok] = "half"
            order.append(tok)
    comp = COMPRESSION_RE.search(out)
    attrs = set(ATTR_KEY_RE.findall(out))
    return {
        "channels": channels,
        "order": order,
        "compression": comp.group(1) if comp else "",
        "attrs": attrs,
        "raw": out,
    }


def kind_for_path(path):
    parent = os.path.basename(os.path.dirname(os.path.abspath(path)))
    return "chr" if parent == "CHR_Beauty" else "multi"


def is_valid_final(path, kind):
    """Validate a final EXR against the contract. Returns (bool, note)."""
    info = read_info(path)
    if info is None:
        return False, "unreadable"
    if kind == "chr":
        if info["order"] != CHR_CHANNELS:
            return False, "chr channel order mismatch: " + ",".join(info["order"])
        for ch in CHR_CHANNELS:
            if info["channels"].get(ch) != "half":
                return False, "chr channel %s not half" % ch
        if any(a.startswith("cryptomatte/") for a in info["attrs"]):
            return False, "chr residual cryptomatte attrs"
        if any(a.startswith("arnold/aovs/") for a in info["attrs"]):
            return False, "chr residual arnold/aovs attrs"
    else:
        if info["order"] != MULTI_CHANNELS:
            return False, "multi channel order mismatch: " + ",".join(info["order"])
        for ch in MULTI_CHANNELS:
            want = "float" if ch in MULTI_FLOAT_CHANNELS else "half"
            if info["channels"].get(ch) != want:
                return False, "multi channel %s type %s want %s" % (ch, info["channels"].get(ch), want)
        if not any(a.startswith("cryptomatte/") and a.endswith("/manifest") for a in info["attrs"]):
            return False, "multi missing cryptomatte manifest"
    if info["compression"] != "zips":
        return False, "compression %s" % info["compression"]
    if "chr_fill.R" in info["channels"] or "chr_fill.A" in info["channels"]:
        return False, "chr_fill not dropped"
    return True, "ok"


def _extract_alpha_union(raw_path, alpha_tmp):
    """Write single-channel float EXR with clamp(A + F - A*F, 0, 1). Returns (ok, err)."""
    # oiiotool --sub computes first_pushed - second_pushed, so the sum must be
    # pushed before the product: result = (A + F) - A*F.
    args = [
        norm(raw_path), "--ch", "A",
        norm(raw_path), "--ch", "chr_fill.A",
        "--add",
        norm(raw_path), "--ch", "A",
        norm(raw_path), "--ch", "chr_fill.A",
        "--mul",
        "--sub",
        "--clamp:min=0:max=1",
        "-d", "float",
        "-o", norm(alpha_tmp),
    ]
    rc, out = run_oiio(args)
    if rc != 0 or not os.path.isfile(alpha_tmp):
        return False, "alpha union failed rc=%d: %s" % (rc, out[-300:])
    if "ERROR" in out:
        return False, "alpha union error: " + out[-300:]
    return True, ""


def finalize_file(raw_path, out_path):
    """Convert one raw EXR into a contract final. Returns a status dict."""
    res = {
        "raw": norm(raw_path), "out": norm(out_path),
        "ok": False, "error": "", "alpha_fixed": False,
        "kind": kind_for_path(out_path),
    }
    kind = res["kind"]
    try:
        info = read_info(raw_path)
        if info is None:
            res["error"] = "raw unreadable"
            return res
        need = MULTI_CHANNELS if kind == "multi" else CHR_CHANNELS
        # alpha may come from chr_fill union; raw A required either way
        missing = [ch for ch in need if ch not in info["channels"]]
        if missing:
            res["error"] = "raw missing channels: " + ",".join(missing)
            return res
        has_fill = "chr_fill.A" in info["channels"]

        out_dir = os.path.dirname(os.path.abspath(out_path))
        os.makedirs(out_dir, exist_ok=True)
        tmp_out = os.path.abspath(out_path) + ".tmp.exr"
        alpha_tmp = os.path.join(out_dir, os.path.basename(os.path.abspath(out_path)) + ".alpha_tmp.exr")
        for stale in (tmp_out, alpha_tmp):
            if os.path.isfile(stale):
                try:
                    os.remove(stale)
                except OSError:
                    pass

        try:
            if has_fill:
                ok, err = _extract_alpha_union(raw_path, alpha_tmp)
                if not ok:
                    res["error"] = err
                    return res
                res["alpha_fixed"] = True
                rgb_part = [norm(raw_path), "--ch", "R,G,B", norm(alpha_tmp), "--chappend"]
                rest_channels = [ch for ch in need if ch not in ("R", "G", "B", "A")]
            else:
                rgb_part = [norm(raw_path), "--ch", "R,G,B,A"]
                rest_channels = [ch for ch in need if ch not in ("R", "G", "B", "A")]

            args = list(rgb_part)
            if rest_channels:
                args += [norm(raw_path), "--ch", ",".join(rest_channels), "--chappend"]
            if kind == "chr":
                args += ["--eraseattrib", "cryptomatte/.*", "--eraseattrib", "arnold/aovs/.*"]
            args += ["-d", "half"]
            for ch in need:
                if ch in MULTI_FLOAT_CHANNELS:
                    args += ["-d", ch + "=float"]
            args += ["--compression", "zips", "-o", norm(tmp_out)]
            rc, out = run_oiio(args)
            if rc != 0 or "ERROR" in out:
                res["error"] = "assembly failed rc=%d: %s" % (rc, out[-400:])
                return res
            if not os.path.isfile(tmp_out):
                res["error"] = "assembly produced no output"
                return res
        finally:
            if os.path.isfile(alpha_tmp):
                try:
                    os.remove(alpha_tmp)
                except OSError:
                    pass

        valid, note = is_valid_final(tmp_out, kind)
        if not valid:
            res["error"] = "final failed validation: " + note
            try:
                os.remove(tmp_out)
            except OSError:
                pass
            return res
        os.replace(tmp_out, os.path.abspath(out_path))
        res["ok"] = True
        return res
    except Exception as e:
        res["error"] = "exception: %s" % e
        return res


def _scan_raws(raw_root):
    raws = []
    for r, ds, fs in os.walk(raw_root):
        for fn in sorted(fs):
            if fn.lower().endswith(".exr") and not fn.endswith(".tmp.exr") and ".alpha_tmp." not in fn:
                fp = os.path.join(r, fn)
                rel = norm(os.path.relpath(fp, raw_root))
                raws.append((fp, rel))
    return raws


def cmd_selftest():
    src_dir = r"X:\Farm_Staging\logs\_devin_tmp\hybrid_truth_probe\tmp\masterLayer"
    bg_raw = os.path.join(src_dir, "bg_setonly_toon.exr")
    chr_raw = os.path.join(src_dir, "chr_holdout_matte.exr")
    failures = []

    def check(cond, label):
        print(("  [PASS] " if cond else "  [FAIL] ") + label, flush=True)
        if not cond:
            failures.append(label)

    tmpdir = tempfile.mkdtemp(prefix="finalize_selftest_")
    multi_out = os.path.join(tmpdir, "T_Shot", "BG_Set", "T_Shot_BG_Set.0045.exr")
    chr_out = os.path.join(tmpdir, "T_Shot", "CHR_Beauty", "T_Shot_CHR_Beauty.0045.exr")

    r1 = finalize_file(bg_raw, multi_out)
    r2 = finalize_file(chr_raw, chr_out)
    check(r1["ok"], "multi finalize ok err=%s" % r1["error"])
    check(r2["ok"], "chr finalize ok err=%s" % r2["error"])
    if failures:
        print("FINALIZE_SELFTEST_FAIL", failures, flush=True)
        return 1

    mi = read_info(multi_out)
    ci = read_info(chr_out)
    check(mi["order"] == MULTI_CHANNELS, "multi channel order exact")
    check(ci["order"] == CHR_CHANNELS, "chr channel order exact")
    type_ok = all(mi["channels"][ch] == ("float" if ch in MULTI_FLOAT_CHANNELS else "half") for ch in MULTI_CHANNELS)
    check(type_ok, "multi channel types exact")
    check(all(ci["channels"][ch] == "half" for ch in CHR_CHANNELS), "chr channels all half")
    check(mi["compression"] == "zips" and ci["compression"] == "zips", "zips compression both")
    check(any(a.startswith("cryptomatte/") and a.endswith("/manifest") for a in mi["attrs"]), "multi manifest attribute present")

    # crypto_object00/01/02 bit-identical to raw (oiiotool --diff, zero tolerance)
    crypto_chans = ",".join("crypto_object0%d.%s" % (i, c) for i in range(3) for c in "RGBA")
    rc, out = run_oiio([
        multi_out, "--ch", crypto_chans,
        bg_raw, "--ch", crypto_chans,
        "--diff:fail=0:warn=0",
    ])
    hard_fail = re.search(r"\d+ pixels \(", out) and "PASS" not in out
    check(rc == 0 and not hard_fail, "crypto_object00/01/02 bit-identical (--diff fail=0): " + out.strip().splitlines()[-1][:120] if out.strip() else "no output")

    # RGB of both finals equal to raw RGB within 1e-3
    for final, raw, tag in ((multi_out, bg_raw, "multi"), (chr_out, chr_raw, "chr")):
        rc, out = run_oiio([
            final, "--ch", "R,G,B",
            raw, "--ch", "R,G,B",
            "--diff:fail=1e-3:warn=1e-4",
        ])
        passed = "PASS" in out or rc == 0
        check(passed, "%s final RGB == raw RGB within 1e-3" % tag)

    # chr final A average >= chr_fill.A average of raw (0.0187)
    def chan_avg(path, ch):
        rc, out = run_oiio([path, "--ch", ch, "--printstats"])
        m = re.search(r"Stats Avg:\s*([0-9.eE+-]+)", out)
        return float(m.group(1)) if m else -1.0

    a_fin = chan_avg(chr_out, "A")
    a_fill = chan_avg(chr_raw, "chr_fill.A")
    print("  [info] chr final A avg=%.5f raw chr_fill.A avg=%.5f" % (a_fin, a_fill), flush=True)
    check(a_fill > 0.01, "raw chr_fill.A avg sane (%.5f, expect ~0.0187)" % a_fill)
    check(a_fin >= a_fill - 1e-6, "chr final A avg (%.5f) >= chr_fill.A avg (%.5f)" % (a_fin, a_fill))
    check("chr_fill.R" not in mi["channels"] and "chr_fill.A" not in mi["channels"], "multi final has no chr_fill")
    check("chr_fill.R" not in ci["channels"] and "chr_fill.A" not in ci["channels"], "chr final has no chr_fill")
    valid_c, note_c = is_valid_final(chr_out, "chr")
    valid_m, note_m = is_valid_final(multi_out, "multi")
    check(valid_c, "is_valid_final chr: " + note_c)
    check(valid_m, "is_valid_final multi: " + note_m)

    if failures:
        print("FINALIZE_SELFTEST_FAIL " + json_dump_short(failures), flush=True)
        return 1
    print("FINALIZE_SELFTEST_PASS", flush=True)
    return 0


def json_dump_short(obj):
    import json
    return json.dumps(obj)[:600]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-root")
    ap.add_argument("--out-root")
    ap.add_argument("--only", default="")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--delete-raw", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        sys.exit(cmd_selftest())

    if not args.raw_root or not args.out_root:
        ap.error("--raw-root and --out-root are required")
    raw_root = os.path.abspath(args.raw_root)
    out_root = os.path.abspath(args.out_root)

    raws = _scan_raws(raw_root)
    if args.only:
        prefix = norm(args.only)
        raws = [(fp, rel) for fp, rel in raws if norm(rel).startswith(prefix)]

    jobs = []
    skipped = 0
    for fp, rel in raws:
        out_path = os.path.join(out_root, rel.replace("/", os.sep))
        if not args.force and os.path.isfile(out_path):
            kind = kind_for_path(out_path)
            valid, _note = is_valid_final(out_path, kind)
            if valid and os.path.getmtime(out_path) >= os.path.getmtime(fp):
                skipped += 1
                continue
        jobs.append((fp, out_path))

    print("FINALIZE_SCAN raws=%d todo=%d skipped=%d" % (len(raws), len(jobs), skipped), flush=True)
    results = []
    if jobs:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
            futs = {ex.submit(finalize_file, fp, op): (fp, op) for fp, op in jobs}
            for fut in concurrent.futures.as_completed(futs):
                res = fut.result()
                results.append(res)
                tag = "OK" if res["ok"] else "ERR"
                print("  [%s] %s%s" % (tag, res["out"], "" if res["ok"] else " :: " + res["error"]), flush=True)
                if res["ok"] and args.delete_raw:
                    # delete raw only after the final validated (finalize_file already validated)
                    try:
                        os.remove(res["raw"])
                    except OSError:
                        pass

    n_ok = sum(1 for r in results if r["ok"])
    n_err = len(results) - n_ok
    print("FINALIZE_DONE ok=%d err=%d skipped=%d" % (n_ok, n_err, skipped), flush=True)
    sys.exit(1 if n_err else 0)


if __name__ == "__main__":
    main()
