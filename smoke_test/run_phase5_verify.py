import json
import os
import subprocess
import sys
import time

STAGE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONVERGED_ROOT = os.path.join(STAGE_ROOT, "converged")
SMOKE_ROOT = os.path.join(STAGE_ROOT, "smoke_test")
LOGS_DIR = os.path.join(STAGE_ROOT, "logs")
MAYAPY = r"C:\Program Files\Autodesk\Maya2027\bin\mayapy.exe"
RENDER_EXE = r"C:\Program Files\Autodesk\Maya2027\bin\Render.exe"
VERIFY_SCRIPT = os.path.join(SMOKE_ROOT, "verify_arnold_gpu.py")
OIIOTOOL = r"C:\Program Files\Autodesk\Arnold\Maya2027\bin\oiiotool.exe"


def run_step(cmd, log_path, timeout=180):
    env = os.environ.copy()
    env["ARNOLD_DEFAULT_DENOISER"] = "0"
    t0 = time.time()
    timed_out = False
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=timeout,
        )
        rc = proc.returncode
        out = proc.stdout or ""
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        rc = -999
        out = (exc.stdout or "") if isinstance(exc.stdout, str) else ((exc.stdout or b"").decode("utf-8", errors="replace"))
        out += f"\n[TIMEOUT after {timeout}s]\n"
    dt = round(time.time() - t0, 3)
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(out)
    return rc, dt, timed_out, out


def load_json_if(path):
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


def inspect_gpu():
    proc = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,driver_version,memory.total,memory.used,memory.free", "--format=csv,noheader"],
        capture_output=True,
        text=True,
    )
    raw = (proc.stdout or "").strip()
    parts = [p.strip() for p in raw.split(",")]
    driver_str = parts[1] if len(parts) > 1 else "0.0"
    try:
        d_parts = [int(x) for x in driver_str.split(".")[:2]]
        meets = (d_parts[0], d_parts[1] if len(d_parts) > 1 else 0) >= (591, 28)
    except Exception:
        meets = False
    return {
        "raw": raw,
        "gpu_name": parts[0] if len(parts) > 0 else "",
        "driver_version": driver_str,
        "driver_meets_591_28": meets,
        "memory_total": parts[2] if len(parts) > 2 else "",
        "memory_used": parts[3] if len(parts) > 3 else "",
        "memory_free": parts[4] if len(parts) > 4 else "",
    }


def write_render_sequence_queue():
    qpath = os.path.join(SMOKE_ROOT, "render_sequence_queue.py")
    content = '''"""Film 304 Maya GUI Render Sequence Queue Script (when Render.exe hits watermark/license fail).
Run inside Maya GUI Script Editor (Python) after opening project converged/.
"""
import glob
import os
import maya.cmds as cmds
import maya.mel as mel

PROJECT_DIR = cmds.workspace(query=True, rootDirectory=True)
LIGHTING_DIR = os.path.join(PROJECT_DIR, "scenes", "lighting")

def run_queue(scenes=None):
    if scenes is None:
        scenes = sorted(glob.glob(os.path.join(LIGHTING_DIR, "*.ma")))
    if not scenes:
        print("NO_LIGHTING_SCENES_FOUND in", LIGHTING_DIR)
        return
    cmds.loadPlugin("mtoa", quiet=True)
    for sc in scenes:
        print("QUEUING_SHOT:", sc)
        cmds.file(sc, open=True, force=True, ignoreVersion=True)
        cmds.setAttr("defaultRenderGlobals.currentRenderer", "arnold", type="string")
        mel.eval('renderSequence;')
        print("COMPLETED_SHOT:", sc)

if __name__ == "__main__":
    run_queue()
'''
    with open(qpath, "w", encoding="utf-8") as f:
        f.write(content)
    return qpath


def run_license_test():
    out_dir = os.path.join(SMOKE_ROOT, "render_exe_test")
    os.makedirs(out_dir, exist_ok=True)
    lic_scene = os.path.join(SMOKE_ROOT, "license_test_scene.ma")
    log_path = os.path.join(LOGS_DIR, "render_exe_license_test.log")
    cmd = [
        RENDER_EXE,
        "-r", "arnold",
        "-proj", CONVERGED_ROOT,
        "-rd", out_dir,
        "-s", "1", "-e", "1",
        "-x", "320", "-y", "180",
        "-ai:lve", "2",
        lic_scene,
    ]
    rc, dt, timed_out, out = run_step(cmd, log_path, timeout=120)

    rendered_exrs = []
    for r, _, fs in os.walk(out_dir):
        for fn in sorted(fs):
            if fn.lower().endswith(".exr"):
                fp = os.path.join(r, fn)
                magic_ok = False
                sz = os.path.getsize(fp)
                if sz >= 8:
                    with open(fp, "rb") as f:
                        magic_ok = (f.read(4) == b"\x76\x2f\x31\x01")
                rendered_exrs.append({"path": fp.replace("\\", "/"), "size_bytes": sz, "magic_ok": magic_ok})

    low = out.lower()
    watermark_flags = [
        tok for tok in (
            "rendering with watermarks",
            "watermark",
            "failed to checkout",
            "no license",
            "abort_on_license_fail",
            "render aborted",
            "licensing error",
            "clm error",
        )
        if tok in low
    ]
    clean = (rc == 0) and (not timed_out) and bool(rendered_exrs) and all(x["magic_ok"] for x in rendered_exrs) and (not watermark_flags)
    render_mode = "RENDER_EXE_LICENSED" if clean else "RENDER_SEQUENCE_GUI"
    queue_script = None if clean else write_render_sequence_queue()

    return {
        "exit_code": rc,
        "elapsed_sec": dt,
        "timed_out": timed_out,
        "watermark_or_license_flags": watermark_flags,
        "rendered_exrs": rendered_exrs,
        "render_mode": render_mode,
        "queue_script": queue_script.replace("\\", "/") if queue_script else None,
        "log_path": log_path.replace("\\", "/"),
    }


def main():
    os.makedirs(LOGS_DIR, exist_ok=True)
    gpu_hw = inspect_gpu()
    print("PHASE5_PREP...", flush=True)
    prep_rc, prep_dt, _, _ = run_step([MAYAPY, VERIFY_SCRIPT, "--mode", "prep"], os.path.join(LOGS_DIR, "phase5_prep.log"), timeout=120)
    prep_info = load_json_if(os.path.join(SMOKE_ROOT, "prep_info.json"))

    print("PHASE5_GPU_LIGHT...", flush=True)
    gl_rc, gl_dt, gl_to, _ = run_step([MAYAPY, VERIFY_SCRIPT, "--mode", "gpu_light"], os.path.join(LOGS_DIR, "phase5_gpu_light.log"), timeout=120)
    gl_info = load_json_if(os.path.join(SMOKE_ROOT, "gpu_light_result.json"))

    print("PHASE5_GPU_SHOT...", flush=True)
    gs_rc, gs_dt, gs_to, gs_out = run_step([MAYAPY, VERIFY_SCRIPT, "--mode", "gpu_shot"], os.path.join(LOGS_DIR, "phase5_gpu_shot.log"), timeout=180)
    gs_info = load_json_if(os.path.join(SMOKE_ROOT, "gpu_shot_result.json"))
    gpu_shot_ok = bool(gs_info and gs_info.get("ok"))

    cs_rc = None; cs_dt = None; cs_info = None
    if not gpu_shot_ok:
        print("PHASE5_CPU_SHOT (fallback)...", flush=True)
        cs_rc, cs_dt, cs_to, _ = run_step([MAYAPY, VERIFY_SCRIPT, "--mode", "cpu_shot"], os.path.join(LOGS_DIR, "phase5_cpu_shot.log"), timeout=300)
        cs_info = load_json_if(os.path.join(SMOKE_ROOT, "cpu_shot_result.json"))

    print("PHASE5_LICENSE_TEST...", flush=True)
    lic_info = run_license_test()

    verdict = "PASS_GPU" if gpu_shot_ok else "FALLBACK_TO_CPU"
    cpu_shot_ok = bool(cs_info and cs_info.get("ok"))

    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "gpu_hardware": gpu_hw,
        "verdict": verdict,
        "render_mode": lic_info["render_mode"],
        "prep": {"exit_code": prep_rc, "elapsed_sec": prep_dt, "info": prep_info},
        "gpu_light_test": {"exit_code": gl_rc, "elapsed_sec": gl_dt, "timed_out": gl_to, "result": gl_info},
        "gpu_shot_test": {
            "exit_code": gs_rc,
            "elapsed_sec": gs_dt,
            "timed_out": gs_to,
            "ok": gpu_shot_ok,
            "result": gs_info,
            "failure_excerpt": gs_out[-1200:] if not gpu_shot_ok else "",
        },
        "cpu_shot_fallback_test": {
            "executed": not gpu_shot_ok,
            "exit_code": cs_rc,
            "elapsed_sec": cs_dt,
            "ok": cpu_shot_ok,
            "result": cs_info,
        },
        "license_test": lic_info,
        "cpu_fallback_preset_path": os.path.join(SMOKE_ROOT, "arnold_cpu_fallback.json").replace("\\", "/"),
    }

    out_path = os.path.join(LOGS_DIR, "gpu_verification.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print("PHASE5_DONE", json.dumps({
        "verdict": verdict,
        "render_mode": lic_info["render_mode"],
        "gpu_light_ok": bool(gl_info and gl_info.get("ok")),
        "gpu_shot_ok": gpu_shot_ok,
        "cpu_shot_ok": cpu_shot_ok,
    }), flush=True)


if __name__ == "__main__":
    main()
