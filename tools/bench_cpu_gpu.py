"""CPU vs GPU Arnold benchmark for Film 304 (same scene, same frame, same settings; only -ai:device differs).

Each case runs: cpu, gpu_cold (first GPU run, includes any OptiX shader-cache build), gpu_warm (second GPU run).
Outputs: logs/cpu_gpu_benchmark.json, logs/cpu_gpu_bench/*.log, smoke_test/cpu_gpu_bench/<case>_<run>/...,
         smoke_test/cpu_gpu_bench/_<case>_{cpu,gpu,diff}.png

Usage: python tools/bench_cpu_gpu.py [case_name ...]
"""
import json
import os
import re
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONVERGED = os.path.join(ROOT, "converged")
OUT_ROOT = os.path.join(ROOT, "smoke_test", "cpu_gpu_bench")
LOG_DIR = os.path.join(ROOT, "logs", "cpu_gpu_bench")
OUT_JSON = os.path.join(ROOT, "logs", "cpu_gpu_benchmark.json")
MAYA_BIN = os.environ.get("MAYA_BIN", r"C:\Program Files\Autodesk\Maya2027\bin")
ARNOLD_BIN = os.environ.get("ARNOLD_BIN", r"C:\Program Files\Autodesk\Arnold\Maya2027\bin")
RENDER_EXE = os.path.join(MAYA_BIN, "Render.exe")
OIIOTOOL = os.path.join(ARNOLD_BIN, "oiiotool.exe")

CASES = [
    {"case": "A_office_single_pass",
     "scene": os.path.join(ROOT, "smoke_test", "aov_contract_test", "S_Scene1_JCF_aovtest.ma"),
     "frame": 1, "cam": "|C_Scene2_JCF|C_Scene2_JCFShape", "layer": None},
    {"case": "B_breakroom_single_pass",
     "scene": os.path.join(CONVERGED, "scenes", "lighting", "SC012_Breakroom_AiToon_ShotReady.ma"),
     "frame": 36, "cam": "|camera1|cameraShape1", "layer": None},
    {"case": "C_office_chr_layer",
     "scene": os.path.join(CONVERGED, "scenes", "lighting", "S_Scene1_JCF.ma"),
     "frame": 45, "cam": "|C_Scene2_JCF|C_Scene2_JCFShape", "layer": "CHR_Beauty"},
]
RUNS = [("cpu", "0"), ("gpu_cold", "1"), ("gpu_warm", "1")]
ONLY = [a for a in sys.argv[1:] if not a.startswith("-")]


def gpu_query():
    try:
        p = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5)
        u, t, g = [int(x.strip()) for x in p.stdout.strip().splitlines()[0].split(",")]
        return u, t, g
    except Exception:
        return None


class GpuSampler(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.samples = []
        self.stop_flag = False

    def run(self):
        while not self.stop_flag:
            q = gpu_query()
            if q:
                self.samples.append(q)
            time.sleep(1.0)


def parse_log(txt):
    done = re.findall(r"render done in (\d+):(\d+\.\d+)", txt)
    arnold_sec = round(sum(int(m) * 60 + float(s) for m, s in done), 3) if done else None
    ram = [int(m) for m in re.findall(r"^\d{2}:\d{2}:\d{2}\s+(\d+)MB\b", txt, re.M)]
    peak_cpu = re.findall(r"peak CPU memory used\s+([\d.]+)MB", txt)
    gpu_lines = [l.strip()[:220] for l in txt.splitlines()
                 if re.search(r"\[gpu\]|optix|CUDA|not supported|falling back|fallback|ERROR", l, re.I)]
    return {"arnold_render_sec": arnold_sec, "frames_done": len(done),
            "peak_ram_mb_log_col": max(ram) if ram else None,
            "peak_cpu_memory_mb": float(peak_cpu[-1]) if peak_cpu else None,
            "gpu_or_error_lines": gpu_lines[:40]}


def find_exr(d):
    hits = []
    for r, _, fs in os.walk(d):
        for f in fs:
            if f.lower().endswith(".exr"):
                hits.append(os.path.join(r, f))
    return sorted(hits)


def run_one(case, run, device):
    tag = f"{case['case']}_{run}"
    out_dir = os.path.join(OUT_ROOT, tag)
    os.makedirs(out_dir, exist_ok=True)
    for old in find_exr(out_dir):
        os.remove(old)
    log_path = os.path.join(LOG_DIR, tag + ".log")
    cmd = [RENDER_EXE, "-r", "arnold", "-proj", CONVERGED, "-rd", out_dir,
           "-s", str(case["frame"]), "-e", str(case["frame"]), "-b", "1", "-x", "1920", "-y", "1080",
           "-cam", case["cam"]]
    if case["layer"]:
        cmd += ["-rl", case["layer"]]
    cmd += ["-ai:device", device, "-ai:threads", "24", "-ai:lve", "2", "-ai:alf", "1", "-ai:aerr", "1", case["scene"]]
    env = os.environ.copy()
    env["MAYA_APP_DIR"] = os.path.join(ROOT, "render_profile")
    env["ARNOLD_DEFAULT_DENOISER"] = "0"
    before = gpu_query()
    sampler = GpuSampler()
    sampler.start()
    t0 = time.time()
    timed_out = False
    with open(log_path, "w", encoding="utf-8", errors="replace") as lf:
        try:
            p = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env, timeout=1800)
            rc = p.returncode
        except subprocess.TimeoutExpired:
            rc = -999
            timed_out = True
    wall = round(time.time() - t0, 2)
    sampler.stop_flag = True
    sampler.join(timeout=3)
    with open(log_path, "r", encoding="utf-8", errors="replace") as lf:
        txt = lf.read()
    info = parse_log(txt)
    exrs = find_exr(out_dir)
    exr = exrs[0] if exrs else None
    res = {"case": case["case"], "run": run, "device_flag": device, "exit_code": rc, "timed_out": timed_out,
           "wall_sec": wall,
           "vram_used_before_mib": before[0] if before else None,
           "vram_total_mib": before[1] if before else None,
           "vram_peak_used_mib": max(s[0] for s in sampler.samples) if sampler.samples else None,
           "gpu_util_avg_pct": round(sum(s[2] for s in sampler.samples) / len(sampler.samples), 1) if sampler.samples else None,
           "gpu_util_max_pct": max(s[2] for s in sampler.samples) if sampler.samples else None,
           "exr": exr.replace("\\", "/") if exr else None,
           "exr_bytes": os.path.getsize(exr) if exr else None,
           "log": log_path.replace("\\", "/")}
    res.update(info)
    res["ok"] = bool(rc == 0 and exr and res["exr_bytes"] > 50000 and info["arnold_render_sec"])
    keys = ("case", "run", "exit_code", "ok", "wall_sec", "arnold_render_sec", "peak_cpu_memory_mb",
            "vram_used_before_mib", "vram_peak_used_mib", "gpu_util_avg_pct")
    print("BENCH", json.dumps({k: res[k] for k in keys}), flush=True)
    return res


def compare(case, cpu, gpu):
    if not (cpu and gpu and cpu.get("exr") and gpu.get("exr")):
        return {"compared": False}
    d = subprocess.run([OIIOTOOL, cpu["exr"], "--ch", "R,G,B", gpu["exr"], "--ch", "R,G,B", "--diff"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    a = os.path.join(OUT_ROOT, f"_{case['case']}_cpu.png")
    b = os.path.join(OUT_ROOT, f"_{case['case']}_gpu.png")
    c = os.path.join(OUT_ROOT, f"_{case['case']}_diff.png")
    subprocess.run([OIIOTOOL, cpu["exr"], "--ch", "R,G,B", "--powc", "0.4545", "-d", "uint8", "-o", a], capture_output=True)
    subprocess.run([OIIOTOOL, gpu["exr"], "--ch", "R,G,B", "--powc", "0.4545", "-d", "uint8", "-o", b], capture_output=True)
    subprocess.run([OIIOTOOL, cpu["exr"], "--ch", "R,G,B", gpu["exr"], "--ch", "R,G,B", "--absdiff", "--mulc", "8",
                    "--powc", "0.4545", "-d", "uint8", "-o", c], capture_output=True)
    return {"compared": True, "diff_text": ((d.stdout or "") + (d.stderr or "")).strip()[-700:],
            "cpu_png": a.replace("\\", "/"), "gpu_png": b.replace("\\", "/"), "diff_png": c.replace("\\", "/")}


def main():
    os.makedirs(OUT_ROOT, exist_ok=True)
    os.makedirs(LOG_DIR, exist_ok=True)
    report = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "resolution": "1920x1080", "threads_flag": 24,
              "results": [], "comparisons": {}}
    for case in CASES:
        if ONLY and case["case"] not in ONLY:
            continue
        runs = {}
        for run, dev in RUNS:
            r = run_one(case, run, dev)
            runs[run] = r
            report["results"].append(r)
            with open(OUT_JSON, "w", encoding="utf-8") as f:
                json.dump(report, f, indent=2)
        gpu_best = runs["gpu_warm"] if runs["gpu_warm"]["ok"] else (runs["gpu_cold"] if runs["gpu_cold"]["ok"] else None)
        cmp_ = compare(case, runs["cpu"] if runs["cpu"]["ok"] else None, gpu_best)
        if runs["cpu"]["ok"] and gpu_best:
            cmp_["cpu_over_gpu_arnold_sec_ratio"] = round(runs["cpu"]["arnold_render_sec"] / gpu_best["arnold_render_sec"], 3)
            cmp_["cpu_over_gpu_wall_sec_ratio"] = round(runs["cpu"]["wall_sec"] / gpu_best["wall_sec"], 3)
        report["comparisons"][case["case"]] = cmp_
        with open(OUT_JSON, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
    print("BENCH_COMPLETE", OUT_JSON, flush=True)


if __name__ == "__main__":
    main()
