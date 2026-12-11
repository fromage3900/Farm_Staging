"""Render the high-VFX shots in priority order (VFX_RENDER_PRIORITIES.md) through the team1080 lane, one at a time.
Status after every shot: logs/vfx_queue_status.json. Contact sheets: converged/images_backup/team1080/_sheets.
Create logs/vfx_queue.STOP to stop before the next shot. Finished frames are skipped on a rerun."""
import glob, json, os, subprocess, sys, time
STAGE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIPE = os.path.join(STAGE, "converged", "pipeline")
OUT = os.path.join(STAGE, "converged", "images_backup", "team1080")
OIIO = os.path.join(os.environ.get("ARNOLD_BIN", r"C:\Program Files\Autodesk\Arnold\Maya2027\bin"), "oiiotool.exe")
STATUS = os.path.join(STAGE, "logs", "vfx_queue_status.json")
STOP = os.path.join(STAGE, "logs", "vfx_queue.STOP")
QUEUE = sys.argv[1:] or ["C_Scene38_PMB_003", "S_Scene55_YJJ", "S_Scene21_YJJ", "C_Scene26_AC", "C_Scene35_PMB_002", "S_Scene54_YJJ",
                         "C_Scene41_PMB", "S_Scene43_YJJ", "S_Scene56_YJJ", "S_Scene63_CRP_Revised", "S_Scene62_AC", "S_Scene69_KS",
                         "S_Scene13_ENR", "S_Scene17_ENR", "S_Scene61_KS"]
shots = {s["shot_id"]: s for s in json.load(open(os.path.join(PIPE, "stamped_shots_summary.json")))["shots"]}
status = {"started": time.strftime("%H:%M:%S"), "queue": QUEUE, "shots": {}}
def sheet(shot, frames):
    files = sorted(glob.glob(os.path.join(OUT, shot, "*.exr")))
    if len(files) < 4:
        return None
    pick = [files[0], files[len(files) // 3], files[2 * len(files) // 3], files[-1]]
    os.makedirs(os.path.join(OUT, "_sheets"), exist_ok=True)
    tmp = []
    for i, f in enumerate(pick):
        t = os.path.join(OUT, "_sheets", "_%s_%d.jpg" % (shot, i))
        subprocess.run([OIIO, f, "--ch", "R,G,B", "--powc", "0.4545", "--resize", "960x540", "-d", "uint8", "-o", t])
        tmp.append(t)
    dst = os.path.join(OUT, "_sheets", shot + ".jpg")
    subprocess.run([OIIO] + tmp + ["--mosaic", "2x2", "-o", dst])
    for t in tmp:
        os.remove(t)
    return dst
for shot in QUEUE:
    if os.path.exists(STOP):
        status["stopped_before"] = shot
        break
    if shot not in shots:
        status["shots"][shot] = {"state": "not stamped"}
        continue
    s = shots[shot]
    n = len(range(s["start_frame"], s["end_frame"] + 1, s["step"]))
    status["current"] = shot
    status["shots"][shot] = {"state": "rendering", "frames": n, "began": time.strftime("%H:%M:%S")}
    json.dump(status, open(STATUS, "w"), indent=1)
    t = time.time()
    r = subprocess.run([sys.executable, os.path.join(PIPE, "backup_fast_render.py"), "--shots", shot, "--preset", "team1080", "--execute"],
                       capture_output=True, text=True)
    got = len(glob.glob(os.path.join(OUT, shot, "*.exr")))
    ok = r.returncode == 0 and got == n
    status["shots"][shot] = {"state": "done" if ok else "FAILED", "frames": n, "exr": got, "sec": round(time.time() - t),
                             "began": status["shots"][shot]["began"], "ended": time.strftime("%H:%M:%S"),
                             "sheet": sheet(shot, n) if got else None,
                             "tail": [] if ok else (r.stdout + r.stderr).strip().splitlines()[-6:]}
    print("QUEUE %s %s %d/%d frames %ds" % (shot, status["shots"][shot]["state"], got, n, status["shots"][shot]["sec"]), flush=True)
    json.dump(status, open(STATUS, "w"), indent=1)
status["current"] = None
status["finished"] = time.strftime("%H:%M:%S")
json.dump(status, open(STATUS, "w"), indent=1)
print("QUEUEDONE", flush=True)
