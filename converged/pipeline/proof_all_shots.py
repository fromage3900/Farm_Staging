"""Proof that every stamped Film 304 shot renders with its set.

For every shot in stamped_shots_summary.json, renders ONE frame (nearest the middle of the
range on its step) of the fast ink pass only at 640x360, then records per-shot stats parsed
from the Arnold logs into <STAGE>/logs/ref_fix_proof/index.json, writes one PNG per shot and
contact sheets of 20 shots (5 columns x 4 rows) plus sheets.txt.

Resumable: shots whose EXR already exists are skipped. A failing shot does not stop the run.

  python proof_all_shots.py [--shots id1,id2]
"""
import json
import os
import re
import subprocess
import sys
import time

PIPELINE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(PIPELINE)
STAGE = os.path.dirname(PROJECT)
sys.path.insert(0, PIPELINE)

import render_shot_gpu

OIIO = os.path.join(os.environ.get("ARNOLD_BIN", r"C:\Program Files\Autodesk\Arnold\Maya2027\bin"), "oiiotool.exe")
PROOF_RAW = os.path.join(STAGE, "smoke_test", "ref_fix_proof")
PROOF_LOGS = os.path.join(STAGE, "logs", "ref_fix_proof")
INDEX_JSON = os.path.join(PROOF_LOGS, "index.json")

NODECOUNT_RE = re.compile(r"^\s+(\d+)\s+(polymesh|toon|standard_surface)\b", re.MULTILINE)
TEX_RE = re.compile(r'\[texturesys\][^\n]*unable to load[^\n]*', re.IGNORECASE)
REPATH_RE = re.compile(r"^F304_REPATH fixed=(\d+) missing=(\d+) tokenised=(\d+)", re.MULTILINE)


def mid_frame(start, end, step):
    frames = list(range(int(start), int(end) + 1, int(step)))
    mid = (int(start) + int(end)) / 2.0
    return min(frames, key=lambda f: abs(f - mid))


def parse_logs(logdir):
    out = {
        "polymesh": 0, "toon": 0, "standard_surface": 0,
        "repath_line": "", "tex_fail_count": 0, "tex_fail_basenames": [],
        "access_violation": False,
    }
    tex_names = set()
    tex_count = 0
    if not os.path.isdir(logdir):
        return out
    for fn in sorted(os.listdir(logdir)):
        if not fn.endswith(".log"):
            continue
        try:
            txt = open(os.path.join(logdir, fn), encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for m in NODECOUNT_RE.finditer(txt):
            n = int(m.group(1))
            key = m.group(2)
            out[key] = max(out[key], n)
        rm = REPATH_RE.search(txt)
        if rm and not out["repath_line"]:
            out["repath_line"] = rm.group(0)
        for tm in TEX_RE.finditer(txt):
            tex_count += 1
            fm = re.search(r'"([^"]+)"', tm.group(0))
            target = fm.group(1) if fm else tm.group(0)
            tex_names.add(os.path.basename(target.replace("\\", "/")))
        if "access violation" in txt.lower():
            out["access_violation"] = True
    out["tex_fail_count"] = tex_count
    out["tex_fail_basenames"] = sorted(tex_names)
    return out


def main():
    only = None
    if "--shots" in sys.argv:
        i = sys.argv.index("--shots")
        only = set(s.strip() for s in sys.argv[i + 1].split(",") if s.strip())

    os.makedirs(PROOF_RAW, exist_ok=True)
    os.makedirs(PROOF_LOGS, exist_ok=True)

    summary = json.load(open(os.path.join(PIPELINE, "stamped_shots_summary.json"), encoding="utf-8"))
    shots = summary["shots"]
    if only:
        shots = [s for s in shots if s["shot_id"] in only]

    index = {}
    if os.path.isfile(INDEX_JSON):
        try:
            index = json.load(open(INDEX_JSON, encoding="utf-8"))
        except Exception:
            index = {}

    print("PROOF_START shots=%d" % len(shots), flush=True)
    for n, s in enumerate(shots):
        sid = s["shot_id"]
        frame = mid_frame(s["start_frame"], s["end_frame"], s["step"])
        raw_dir = os.path.join(PROOF_RAW, sid)
        log_dir = os.path.join(PROOF_LOGS, sid)
        os.makedirs(raw_dir, exist_ok=True)
        os.makedirs(log_dir, exist_ok=True)

        have = render_shot_gpu.frames_on_disk(raw_dir)
        entry = {"frame": frame, "ok": False, "exr": "", "error": ""}
        if frame in have:
            entry["ok"] = True
            entry["exr"] = have[frame].replace("\\", "/")
            entry["resumed"] = True
        else:
            scene = os.path.join(PROJECT, s["lighting_file"])
            cam = s["camera"]
            if not cam or cam == "NONE":
                entry["error"] = "no camera"
            else:
                t0 = time.time()
                try:
                    got = render_shot_gpu.render_pass(
                        "ink", "f304fast_pass_ink", scene, cam, [frame], int(s["step"]),
                        raw_dir, log_dir, [640, 360])
                    if frame in got:
                        entry["ok"] = True
                        entry["exr"] = got[frame].replace("\\", "/")
                except SystemExit as e:
                    entry["error"] = str(e)[:300]
                except Exception as e:
                    entry["error"] = "exception: %s" % e
                entry["wall_sec"] = round(time.time() - t0, 1)
        entry.update(parse_logs(log_dir))
        index[sid] = entry
        with open(INDEX_JSON, "w", encoding="utf-8") as f:
            json.dump(index, f, indent=1)
        print("PROOF [%d/%d] %s frame=%d ok=%s polymesh=%d %s" % (
            n + 1, len(shots), sid, frame, entry["ok"], entry["polymesh"], entry["error"][:80]), flush=True)

    # PNGs + contact sheets
    pngs = {}
    for sid, entry in index.items():
        if not entry.get("ok") or not entry.get("exr") or not os.path.isfile(entry["exr"]):
            continue
        png = os.path.join(PROOF_LOGS, sid + ".png")
        if not os.path.isfile(png) or os.path.getmtime(png) < os.path.getmtime(entry["exr"]):
            p = subprocess.run([OIIO, entry["exr"], "--ch", "R,G,B", "--powc", "0.4545", "-d", "uint8", "-o", png],
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            if p.returncode or not os.path.isfile(png):
                print("PNG_FAIL %s: %s" % (sid, (p.stdout + p.stderr)[:150]), flush=True)
                continue
        pngs[sid] = png

    ordered = [sid for sid in (s["shot_id"] for s in summary["shots"]) if sid in pngs]
    sheet_lines = []
    sheet_paths = []
    per_sheet = 20
    for si in range(0, len(ordered), per_sheet):
        batch = ordered[si:si + per_sheet]
        sheet_no = si // per_sheet + 1
        sheet = os.path.join(PROOF_LOGS, "sheet_%d.png" % sheet_no)
        cmd = [OIIO] + [pngs[sid] for sid in batch] + ["--mosaic", "5x4", "-d", "uint8", "-o", sheet]
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if os.path.isfile(sheet):
            sheet_paths.append(sheet.replace("\\", "/"))
            for j, sid in enumerate(batch):
                row, col = divmod(j, 5)
                sheet_lines.append("sheet_%d.png cell r%d c%d: %s" % (sheet_no, row + 1, col + 1, sid))
        else:
            print("SHEET_FAIL %d: %s" % (sheet_no, (p.stdout + p.stderr)[:200]), flush=True)
    with open(os.path.join(PROOF_LOGS, "sheets.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(sheet_lines) + "\n")

    n_ok = sum(1 for e in index.values() if e.get("ok"))
    print("PROOF_DONE ok=%d fail=%d sheets=%d index=%s" % (n_ok, len(index) - n_ok, len(sheet_paths), INDEX_JSON),
          flush=True)


if __name__ == "__main__":
    main()
