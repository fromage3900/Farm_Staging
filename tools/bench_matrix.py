"""Sampling / threads / device matrix for Film 304 render-time tuning (1920x1080, one frame per case).

Reuses the cases of tools/bench_cpu_gpu.py; every run differs from the stamped scene only by the listed
Render.exe flags. Reference image per case = the as-stamped CPU render written by bench_cpu_gpu.py
(smoke_test/cpu_gpu_bench/<case>_cpu). Results: logs/render_tuning_matrix.json (+ logs/tuning_matrix/*.log).

Usage: python tools/bench_matrix.py [run_name_substring ...]
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench_cpu_gpu as B  # noqa: E402

OUT_ROOT = os.path.join(B.ROOT, "smoke_test", "tuning_matrix")
LOG_DIR = os.path.join(B.ROOT, "logs", "tuning_matrix")
OUT_JSON = os.path.join(B.ROOT, "logs", "render_tuning_matrix.json")
CASES = {c["case"]: c for c in B.CASES}
A, Bk, C = "A_office_single_pass", "B_breakroom_single_pass", "C_office_chr_layer"
FIX3 = ["-ai:enas", "0", "-ai:as", "3"]
FIX4 = ["-ai:enas", "0", "-ai:as", "4"]
FIX2 = ["-ai:enas", "0", "-ai:as", "2"]

# (run name, case, device flag, threads, extra flags)
MATRIX = [
    ("A_cpu_aa3_fixed", A, "0", 24, FIX3),
    ("A_cpu_aa4_fixed", A, "0", 24, FIX4),
    ("A_cpu_aa2_fixed", A, "0", 24, FIX2),
    ("A_cpu_aa3_adaptmax6", A, "0", 24, ["-ai:enas", "1", "-ai:as", "3", "-ai:maxaa", "6"]),
    ("A_cpu_aa3_fixed_t28", A, "0", 28, FIX3),
    ("A_cpu_aa3_fixed_t20", A, "0", 20, FIX3),
    ("B_cpu_aa3_fixed", Bk, "0", 24, FIX3),
    ("B_cpu_aa4_fixed", Bk, "0", 24, FIX4),
    ("C_cpu_aa3_fixed", C, "0", 24, FIX3),
    ("C_cpu_aa4_fixed", C, "0", 24, FIX4),
    ("A_gpu_aa3_fixed", A, "1", 24, FIX3),
    ("A_gpu_aa3_fixed_warm", A, "1", 24, FIX3),
    ("B_gpu_aa3_fixed", Bk, "1", 24, FIX3),
    ("B_gpu_aa3_fixed_warm", Bk, "1", 24, FIX3),
    ("C_gpu_aa3_fixed", C, "1", 24, FIX3),
    ("C_gpu_aa3_fixed_warm", C, "1", 24, FIX3),
]
ONLY = [a for a in sys.argv[1:] if not a.startswith("-")]


def run(name, case, device, threads, extra):
    out_dir = os.path.join(OUT_ROOT, name)
    os.makedirs(out_dir, exist_ok=True)
    for old in B.find_exr(out_dir):
        os.remove(old)
    log_path = os.path.join(LOG_DIR, name + ".log")
    cmd = [B.RENDER_EXE, "-r", "arnold", "-proj", B.CONVERGED, "-rd", out_dir,
           "-s", str(case["frame"]), "-e", str(case["frame"]), "-b", "1", "-x", "1920", "-y", "1080",
           "-cam", case["cam"]]
    if case["layer"]:
        cmd += ["-rl", case["layer"]]
    cmd += ["-ai:device", device, "-ai:threads", str(threads), "-ai:lve", "2", "-ai:alf", "1", "-ai:aerr", "1"]
    cmd += list(extra) + [case["scene"]]
    env = os.environ.copy()
    env["MAYA_APP_DIR"] = os.path.join(B.ROOT, "render_profile")
    env["ARNOLD_DEFAULT_DENOISER"] = "0"
    before = B.gpu_query()
    license_retries = 0
    while True:
        sampler = B.GpuSampler()
        sampler.start()
        t0 = time.time()
        with open(log_path, "w", encoding="utf-8", errors="replace") as lf:
            try:
                rc = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env, timeout=1800).returncode
            except subprocess.TimeoutExpired:
                rc = -999
        wall = round(time.time() - t0, 2)
        sampler.stop_flag = True
        sampler.join(timeout=3)
        txt = open(log_path, "r", encoding="utf-8", errors="replace").read()
        if "abort_on_license_fail" in txt and license_retries < 3:
            license_retries += 1
            time.sleep(20)
            continue
        break
    info = B.parse_log(txt)
    exrs = B.find_exr(out_dir)
    exr = exrs[0] if exrs else None
    res = {"run": name, "case": case["case"], "device_flag": device, "threads": threads, "extra_flags": extra,
           "exit_code": rc, "wall_sec": wall, "arnold_render_sec": info["arnold_render_sec"],
           "peak_cpu_memory_mb": info["peak_cpu_memory_mb"], "peak_ram_mb_log_col": info["peak_ram_mb_log_col"],
           "vram_used_before_mib": before[0] if before else None,
           "vram_peak_used_mib": max(s[0] for s in sampler.samples) if sampler.samples else None,
           "exr": exr.replace("\\", "/") if exr else None, "exr_bytes": os.path.getsize(exr) if exr else None,
           "log": log_path.replace("\\", "/"), "license_retries": license_retries,
           "sample_mem_errors": txt.count("Not enough memory available to store all possibly required samples")}
    res["ok"] = bool(rc == 0 and exr and res["exr_bytes"] > 50000 and info["arnold_render_sec"])
    ref_dir = os.path.join(B.OUT_ROOT, case["case"] + "_cpu")
    refs = B.find_exr(ref_dir)
    if res["ok"] and refs:
        d = subprocess.run([B.OIIOTOOL, refs[0], "--ch", "R,G,B", exr, "--ch", "R,G,B", "--diff"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        out = (d.stdout or "") + (d.stderr or "")
        for key, label in (("mean_error", "Mean error"), ("rms_error", "RMS error"), ("max_error", "Max error")):
            for line in out.splitlines():
                if label in line:
                    try:
                        res["vs_ref_" + key] = float(line.split("=")[1].split("@")[0].strip())
                    except Exception:
                        pass
        res["ref_exr"] = refs[0].replace("\\", "/")
    print("MATRIX", json.dumps({k: res.get(k) for k in ("run", "exit_code", "ok", "wall_sec", "arnold_render_sec",
                                                        "peak_cpu_memory_mb", "vram_peak_used_mib", "vs_ref_mean_error", "vs_ref_rms_error", "license_retries", "sample_mem_errors")}), flush=True)
    return res


def main():
    os.makedirs(OUT_ROOT, exist_ok=True)
    os.makedirs(LOG_DIR, exist_ok=True)
    report = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "resolution": "1920x1080", "results": []}
    if os.path.isfile(OUT_JSON) and ONLY:
        try:
            report = json.load(open(OUT_JSON, encoding="utf-8"))
        except Exception:
            pass
    for name, case_name, device, threads, extra in MATRIX:
        if ONLY and not any(o in name for o in ONLY):
            continue
        r = run(name, CASES[case_name], device, threads, extra)
        report["results"] = [x for x in report["results"] if x["run"] != name] + [r]
        with open(OUT_JSON, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
    print("MATRIX_COMPLETE", OUT_JSON, flush=True)


if __name__ == "__main__":
    main()
