"""Film 304 GPU shot renderer: aiToon + contour ink + VFX AOVs -> one 23-channel EXR per frame.

Two GPU passes per shot (contour + Cryptomatte in one GPU render crashes Arnold 7.5.2):
  ink    : RGBA (contour filter) + Z + N
  crypto : crypto_object (depth 6), gaussian filter, lighting skipped
then a per-frame merge -> <out>/<shot>/<shot>.####.exr (RGBA/N half, Z + crypto00-02 float, zips,
Cryptomatte manifest). Resumable: finished frames are skipped; a pass is retried for missing frames
(licence hiccups and crashes can exit 0 without an image, so only files on disk count).

  python render_shot_gpu.py --shot C_Scene35_PMB_002      (range/camera from stamped_shots_summary.json)
  python render_shot_gpu.py --scene X.ma --cam "|cam|camShape" --start 1 --end 80 --step 2 [--mp4]
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import time

PIPELINE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(PIPELINE)
STAGE = os.path.dirname(PROJECT)
MAYA_BIN = os.environ.get("MAYA_BIN", r"C:\Program Files\Autodesk\Maya2027\bin")
OIIO = os.path.join(os.environ.get("ARNOLD_BIN", r"C:\Program Files\Autodesk\Arnold\Maya2027\bin"), "oiiotool.exe")
RENDER = os.path.join(MAYA_BIN, "Render.exe")
INK = ["R", "G", "B", "A", "Z", "N.X", "N.Y", "N.Z"]
CRYPTO = ["crypto_object.R", "crypto_object.G", "crypto_object.B"] + [
    "crypto_object%02d.%s" % (i, c) for i in range(3) for c in "RGBA"]
FLOAT = ["Z"] + CRYPTO[3:]
PASS_SETS = {
    "balanced": (("ink", "f304_pass_ink"), ("crypto", "f304_pass_crypto")),
    "fast": (("ink", "f304fast_pass_ink"), ("crypto", "f304fast_pass_crypto")),
}


def frames_on_disk(folder):
    out = {}
    for r, _, fs in os.walk(folder):
        for f in fs:
            m = re.search(r"\.(\d{4})\.exr$", f)
            if m and os.path.getsize(os.path.join(r, f)) > 20000:
                out[int(m.group(1))] = os.path.join(r, f)
    return out


def channels(path):
    p = subprocess.run([OIIO, "--info", "-v", path], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"channel list: (.*)", p.stdout)
    if p.returncode or not m:
        return None, p.stdout
    head = p.stdout.splitlines()[0]
    default = "float" if ("float" in head and "half" not in head) else "half"
    chans = {}
    for c in m.group(1).split(","):
        t = re.match(r"\s*(\S+)(?: \((\w+)\))?", c)
        chans[t.group(1)] = t.group(2) or default
    return chans, p.stdout


def runs(frames, step):
    frames = sorted(frames)
    out, a, prev = [], frames[0], frames[0]
    for f in frames[1:]:
        if f - prev != step:
            out.append((a, prev))
            a = f
        prev = f
    out.append((a, prev))
    return out


def wait_for_vram(limit=600):
    need = int(os.environ.get("F304_MIN_FREE_VRAM_MB", "7000"))
    t0 = time.time()
    while need:
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=memory.free,memory.total", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, timeout=30).stdout
            free, total = (int(x) for x in out.splitlines()[0].split(","))
        except Exception:
            return
        want = min(need, int(total * 0.9))
        if free >= want:
            return
        if time.time() - t0 > limit:
            raise SystemExit("FAILED: GPU busy, %d MiB VRAM free, need %d. Close other GPU apps/renders and rerun." % (free, want))
        print("WAIT gpu: %d MiB VRAM free, need %d" % (free, want), flush=True)
        time.sleep(15)


def wait_or_kill(p, log):
    quiet = int(os.environ.get("F304_HANG_SEC", "600"))
    size, last = -1, time.time()
    while p.poll() is None:
        time.sleep(5)
        with open(log, "rb") as f:
            now = f.seek(0, 2)
        if now != size:
            size, last = now, time.time()
        elif quiet and time.time() - last > quiet:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
            p.wait()
            return "hung"
    return p.returncode


def render_pass(name, proc, scene, cam, frames, step, raw, logdir, res, tries=4):
    env = dict(os.environ, MAYA_APP_DIR=os.path.join(STAGE, "render_profile"), ARNOLD_DEFAULT_DENOISER="0",
               F304_ONE_DENOISER="1", F304_NO_ATMOS="1" if proc.startswith("f304fast") else "0",
               MAYA_SCRIPT_PATH=os.path.join(PIPELINE, "prerender"),
               F304_REPATH_SCRIPT=os.path.join(PIPELINE, "prerender", "f304_repath.py").replace("\\", "/"))
    for attempt in range(1, tries + 1):
        have = frames_on_disk(raw)
        missing = [f for f in frames if f not in have]
        if not missing:
            return have
        for a, b in runs(missing, step):
            log = os.path.join(logdir, "%s_%04d_%04d_try%d.log" % (name, a, b, attempt))
            cmd = [RENDER, "-r", "arnold", "-proj", PROJECT, "-rd", raw, "-s", str(a), "-e", str(b), "-b", str(step),
                   "-x", str(res[0]), "-y", str(res[1]), "-cam", cam, "-rl", "defaultRenderLayer", "-preRender", proc,
                   "-ai:device", "1", "-ai:lve", "2", "-ai:alf", "1", "-ai:aerr", "1", scene]
            wait_for_vram()
            t0 = time.time()
            with open(log, "w", encoding="utf-8", errors="replace") as lf:
                rc = wait_or_kill(subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env), log)
            txt = open(log, encoding="utf-8", errors="replace").read()
            why = "licence" if "abort_on_license_fail" in txt else ("crash" if "access violation" in txt else "")
            print("PASS %s frames %d-%d try %d: exit %s, %.0fs %s" % (name, a, b, attempt, rc, time.time() - t0, why),
                  flush=True)
            if why == "licence":
                time.sleep(20)
    have = frames_on_disk(raw)
    missing = [f for f in frames if f not in have]
    if missing:
        raise SystemExit("FAILED pass %s: missing frames %s (logs in %s)" % (name, missing, logdir))
    return have


def merge(ink, crypto, out):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = out + ".tmp.exr"
    cmd = [OIIO, crypto, ink, "--ch", ",".join(INK), crypto, "--ch", ",".join(CRYPTO), "--chappend", "--pastemeta",
           "--compression", "zips", "-d", "half"]
    for c in FLOAT:
        cmd += ["-d", c + "=float"]
    p = subprocess.run(cmd + ["-o", tmp], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode or (p.stdout + p.stderr).strip():
        if os.path.exists(tmp):
            os.remove(tmp)
        return "merge error: " + (p.stdout + p.stderr)[:300]
    chans, info = channels(tmp)
    want = {c: ("float" if c in FLOAT else "half") for c in INK + CRYPTO}
    if chans != want or list(chans) != INK + CRYPTO or "cryptomatte/" not in info or "manifest" not in info:
        os.remove(tmp)
        return "contract mismatch: %s" % chans
    os.replace(tmp, out)
    return None


def mp4(finals, frames, step, shot, out_dir):
    ff = shutil.which("ffmpeg")
    if not ff:
        print("ffmpeg not found; skipping mp4")
        return None
    png = os.path.join(out_dir, "_preview_png")
    os.makedirs(png, exist_ok=True)
    for i, f in enumerate(frames):
        subprocess.run([OIIO, finals[f], "--ch", "R,G,B", "--powc", "0.4545", "-d", "uint8", "-o",
                        os.path.join(png, "p.%04d.png" % i)], check=True)
    dst = os.path.join(out_dir, shot + "_preview.mp4")
    subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", "%g" % (24.0 / step),
                    "-i", os.path.join(png, "p.%04d.png"), "-r", "24", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-crf", "16", dst], check=True)
    return dst


MANIFEST_COLS = ["shot_id", "render_mode", "bg_path", "chr_path", "exr_path", "start_frame", "end_frame", "step",
                 "is_locked_cam", "is_glass_split"]


def update_manifest(out_root, shot, frames, step, res, pass_set, final):
    """<out_root>/exr_manifest.csv (+ .json): one row per shot, written only after every listed frame
    exists and passed the 23-channel contract check. This is the only list of renders TD may load."""
    import csv
    csv_path = os.path.join(out_root, "exr_manifest.csv")
    json_path = os.path.join(out_root, "exr_manifest.json")
    meta = json.load(open(json_path, encoding="utf-8")) if os.path.isfile(json_path) else {}
    rows = {}
    if os.path.isfile(csv_path):
        with open(csv_path, newline="", encoding="utf-8") as f:
            rows = {r["shot_id"]: r for r in csv.DictReader(f)}
    rows[shot] = {"shot_id": shot, "render_mode": "single_pass", "bg_path": "", "chr_path": "",
                  "exr_path": "%s/%s.####.exr" % (shot, shot), "start_frame": frames[0], "end_frame": frames[-1],
                  "step": step, "is_locked_cam": "false", "is_glass_split": "false"}
    meta[shot] = {"width": res[0], "height": res[1], "pass_set": pass_set, "frames": len(frames),
                  "bytes": sum(os.path.getsize(final[f]) for f in frames),
                  "rendered_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "device": "gpu",
                  "channels": INK + CRYPTO}
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=MANIFEST_COLS)
        w.writeheader()
        w.writerows(rows[k] for k in sorted(rows))
    json.dump(meta, open(json_path, "w", encoding="utf-8"), indent=1)
    return csv_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shot")
    ap.add_argument("--scene")
    ap.add_argument("--cam")
    ap.add_argument("--start", type=int)
    ap.add_argument("--end", type=int)
    ap.add_argument("--step", type=int)
    ap.add_argument("--out", default=os.path.join(PROJECT, "images"))
    ap.add_argument("--res", type=int, nargs=2, default=[1920, 1080])
    ap.add_argument("--mp4", action="store_true")
    ap.add_argument("--pass-set", default="balanced", choices=sorted(PASS_SETS))
    ap.add_argument("--keep-raw", action="store_true")
    a = ap.parse_args()
    if a.shot:
        shots = json.load(open(os.path.join(PIPELINE, "stamped_shots_summary.json")))["shots"]
        s = next(x for x in shots if x["shot_id"] == a.shot)
        a.scene = a.scene or os.path.join(PROJECT, s["lighting_file"])
        a.cam = a.cam or s["camera"]
        a.start = s["start_frame"] if a.start is None else a.start
        a.end = s["end_frame"] if a.end is None else a.end
        a.step = a.step or s["step"]
    step = a.step or 1
    shot = a.shot or os.path.splitext(os.path.basename(a.scene))[0]
    frames = list(range(a.start, a.end + 1, step))
    out_dir = os.path.join(os.path.abspath(a.out), shot)
    final = {f: os.path.join(out_dir, "%s.%04d.exr" % (shot, f)) for f in frames}
    todo = [f for f in frames if not os.path.isfile(final[f])]
    print("SHOT %s | %d frames (%d to render) | %s" % (shot, len(frames), len(todo), a.scene), flush=True)
    t0 = time.time()
    if todo:
        raw = os.path.join(STAGE, "render_raw", shot + "_" + a.pass_set)
        logdir = os.path.join(STAGE, "logs", "render", shot + "_" + a.pass_set)
        os.makedirs(logdir, exist_ok=True)
        got = {n: render_pass(n, proc, a.scene, a.cam, todo, step, os.path.join(raw, n), logdir, a.res)
               for n, proc in PASS_SETS[a.pass_set]}
        bad = {}
        for f in todo:
            err = merge(got["ink"][f], got["crypto"][f], final[f])
            if err:
                bad[f] = err
        if bad:
            raise SystemExit("FAILED merge: %s" % bad)
        if not a.keep_raw:
            shutil.rmtree(raw, ignore_errors=True)
    dt = time.time() - t0
    print("DONE %s | %d frames | %.0fs total | %.1fs/frame | %s" % (shot, len(todo), dt, dt / max(1, len(todo)), out_dir),
          flush=True)
    missing = [f for f in frames if not os.path.isfile(final[f])]
    if missing:
        raise SystemExit("FAILED %s: final frames missing %s" % (shot, missing))
    print("MANIFEST", update_manifest(os.path.abspath(a.out), shot, frames, step, a.res, a.pass_set, final), flush=True)
    if a.mp4:
        print("MP4", mp4(final, frames, step, shot, out_dir), flush=True)


if __name__ == "__main__":
    main()
