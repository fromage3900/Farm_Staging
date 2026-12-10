import json
import os
import re
import subprocess
import time

STAGE_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
BASE_OUT = os.path.join(STAGE_ROOT, "smoke_test", "post_disp_fix")
LOGS_DIR = os.path.join(STAGE_ROOT, "logs")
MAYA_BIN = os.environ.get("MAYA_BIN", r"C:/Program Files/Autodesk/Maya2027/bin")
MAYAPY = os.path.join(MAYA_BIN, "mayapy.exe")
WORKER = os.path.join(BASE_OUT, "post_disp_worker.py")


def run_dev(dev):
    log_path = os.path.join(LOGS_DIR, f"post_disp_{dev}.log")
    env = os.environ.copy()
    env["ARNOLD_DEFAULT_DENOISER"] = "0"
    t0 = time.time()
    timed_out = False
    try:
        proc = subprocess.run(
            [MAYAPY, WORKER, "--device", dev],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", env=env, timeout=900,
        )
        rc = proc.returncode
        out = proc.stdout or ""
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        rc = -999
        out = exc.stdout if isinstance(exc.stdout, str) else ((exc.stdout or b"").decode("utf-8", errors="replace"))
    dt = round(time.time() - t0, 3)
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(out)

    peaks = [int(x) for x in re.findall(r"^\d{2}:\d{2}:\d{2}\s+(\d+)MB\b", out, flags=re.MULTILINE)]
    res_path = os.path.join(BASE_OUT, f"{dev}_result.json")
    res = None
    if os.path.isfile(res_path):
        with open(res_path, "r", encoding="utf-8") as f:
            res = json.load(f)
    return {
        "exit_code": rc,
        "timed_out": timed_out,
        "wall_sec": dt,
        "peak_ram_mb": max(peaks) if peaks else None,
        "ok": bool(res and res.get("ok")),
        "result": res,
        "log_tail": "\n".join(out.splitlines()[-15:]) if not (res and res.get("ok")) else "",
    }


def main():
    os.makedirs(BASE_OUT, exist_ok=True)
    print("RUNNING_POST_DISP_CPU...", flush=True)
    cpu = run_dev("cpu")
    print("RUNNING_POST_DISP_GPU...", flush=True)
    gpu = run_dev("gpu")

    out = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "scene": "scenes/Spline animation/S_Scene1_JCF.mb",
        "resolution": "1920x1080",
        "ignoreDisplacement": 1,
        "cpu": cpu,
        "gpu": gpu,
    }
    out_path = os.path.join(LOGS_DIR, "post_disp_fix_retest.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print("POST_DISP_RETEST_COMPLETE", json.dumps({
        "cpu_ok": cpu["ok"],
        "cpu_peak_mb": cpu["peak_ram_mb"],
        "cpu_bg_sec": cpu["result"]["renders"]["BG_Set"]["sec_per_frame"] if cpu["result"] else None,
        "cpu_chr_sec": cpu["result"]["renders"]["CHR_Beauty"]["sec_per_frame"] if cpu["result"] else None,
        "gpu_ok": gpu["ok"],
        "gpu_peak_mb": gpu["peak_ram_mb"],
        "gpu_bg_sec": gpu["result"]["renders"]["BG_Set"]["sec_per_frame"] if gpu["result"] else None,
        "gpu_chr_sec": gpu["result"]["renders"]["CHR_Beauty"]["sec_per_frame"] if gpu["result"] else None,
    }), flush=True)


if __name__ == "__main__":
    main()
