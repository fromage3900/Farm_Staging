"""Emergency backup render runner for Film 304.

Uses render_shot_gpu.py (two-pass GPU contour+VFX EXR renderer) with speed presets.
Default is a dry run; pass --execute to render.

Examples:
  python converged/pipeline/backup_fast_render.py --shots C_Scene35_PMB_002 --preset emergency540
  python converged/pipeline/backup_fast_render.py --shots C_Scene35* --preset backup720 --max-frames 4 --execute
"""
import argparse, csv, fnmatch, json, os, subprocess, sys

PIPELINE = os.path.dirname(os.path.abspath(__file__))
PRESETS = {
    # Deliberately conservative enough to preserve the contour look, but small/fast enough for emergency backup use.
    "emergency540": {"res": [960, 540], "pass": "fast", "note": "fastest emergency preview/backup"},
    "backup720": {"res": [1280, 720], "pass": "fast", "note": "balanced backup"},
    "team1080": {"res": [1920, 1080], "pass": "balanced", "note": "team resolution; slower"},
}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", required=True, help="comma list or glob, e.g. C_Scene35_PMB_002 or C_Scene35*")
    ap.add_argument("--preset", default="emergency540", choices=sorted(PRESETS))
    ap.add_argument("--out", default=os.path.join(os.path.dirname(PIPELINE), "images_backup"))
    ap.add_argument("--max-frames", type=int, default=0, help="optional emergency truncation per shot")
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--no-mp4", action="store_true")
    a = ap.parse_args()

    summary = json.load(open(os.path.join(PIPELINE, "stamped_shots_summary.json"), encoding="utf-8"))["shots"]
    pats = [x.strip() for x in a.shots.split(",") if x.strip()]
    chosen = [s for s in summary if any(fnmatch.fnmatchcase(s["shot_id"], p) for p in pats)]
    if not chosen:
        raise SystemExit("No shots matched " + a.shots)
    width, height = PRESETS[a.preset]["res"]
    out_root = os.path.join(os.path.abspath(a.out), a.preset)
    print("BACKUP_%s preset=%s res=%sx%s shots=%d out=%s" % (
        "RUN" if a.execute else "DRYRUN", a.preset, width, height, len(chosen), out_root))
    rc = 0
    for s in chosen:
        end = s["end_frame"]
        if a.max_frames:
            end = min(end, s["start_frame"] + (a.max_frames - 1) * s["step"])
        cmd = [sys.executable, os.path.join(PIPELINE, "render_shot_gpu.py"), "--shot", s["shot_id"],
               "--start", str(s["start_frame"]), "--end", str(end), "--step", str(s["step"]),
               "--res", str(width), str(height), "--pass-set", PRESETS[a.preset]["pass"], "--out", out_root]
        if not a.no_mp4:
            cmd.append("--mp4")
        print("  " + s["shot_id"] + ": " + " ".join(cmd))
        if a.execute:
            rc = subprocess.call(cmd)
            if rc:
                print("FAILED " + s["shot_id"], flush=True)
                break
    print("BACKUP_DONE rc=%d" % rc)
    sys.exit(rc)

if __name__ == "__main__":
    main()
