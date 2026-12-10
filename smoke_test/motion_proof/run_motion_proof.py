import json
import os
import re
import subprocess
import time

STAGE_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
CONVERGED = os.path.join(STAGE_ROOT, "converged")
PROOF_ROOT = os.path.join(STAGE_ROOT, "smoke_test", "motion_proof")
IMG_ROOT = os.path.join(PROOF_ROOT, "images")
PREV_ROOT = os.path.join(PROOF_ROOT, "previews")
MAYA_BIN = os.environ.get("MAYA_BIN", r"C:/Program Files/Autodesk/Maya2027/bin")
RENDER_EXE = os.path.join(MAYA_BIN, "Render.exe")
ARNOLD_BIN = os.environ.get("ARNOLD_BIN", r"C:/Program Files/Autodesk/Arnold/Maya2027/bin")
OIIOTOOL = os.path.join(ARNOLD_BIN, "oiiotool.exe")
AUDITOR = os.path.join(CONVERGED, "pipeline", "audit_exrs.py")
OUT_JSON = os.path.join(STAGE_ROOT, "logs", "motion_proof_report.json")


def run_render(tag, extra_args, scene_path):
    log_path = os.path.join(STAGE_ROOT, "logs", f"motion_proof_{tag}.log")
    env = os.environ.copy()
    env["ARNOLD_DEFAULT_DENOISER"] = "0"
    cmd = [
        RENDER_EXE,
        "-r", "arnold",
        "-proj", CONVERGED,
        "-rd", IMG_ROOT,
        "-x", "960", "-y", "540",
        "-ai:device", "0",
        "-ai:threads", "24",
        "-ai:lve", "2",
        "-ai:alf", "1",
        "-ai:aerr", "1",
    ] + extra_args + [scene_path]
    t0 = time.time()
    with open(log_path, "w", encoding="utf-8", errors="replace") as lf:
        p = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env, timeout=1200)
    wall = round(time.time() - t0, 2)
    with open(log_path, "r", encoding="utf-8", errors="replace") as lf:
        txt = lf.read()
    ram_vals = [int(m) for m in re.findall(r"^\d{2}:\d{2}:\d{2}\s+(\d+)MB\b", txt, re.M)]
    return {
        "tag": tag,
        "exit": p.returncode,
        "wall_sec": wall,
        "peak_ram_mb": max(ram_vals) if ram_vals else None,
        "log_path": log_path.replace("\\", "/"),
    }


def oiiotool_diff(a, b):
    if not (os.path.isfile(a) and os.path.isfile(b)):
        return {"ok": False, "reason": "missing_file"}
    p = subprocess.run([OIIOTOOL, a, b, "--ch", "R,G,B,A", "--diff"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (p.stdout or "") + (p.stderr or "")
    return {"exit": p.returncode, "output": out.strip()}


def oiiotool_stats(path):
    if not os.path.isfile(path):
        return ""
    p = subprocess.run([OIIOTOOL, "--stats", path], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return ((p.stdout or "") + (p.stderr or "")).strip()


def make_preview(exr_path, png_name, use_alpha=False):
    if not os.path.isfile(exr_path):
        return None
    out = os.path.join(PREV_ROOT, png_name)
    if use_alpha:
        subprocess.run([OIIOTOOL, exr_path, "--ch", "A", "-d", "uint8", "-o", out], capture_output=True)
    else:
        subprocess.run([OIIOTOOL, exr_path, "--ch", "R,G,B", "--powc", "0.4545,0.4545,0.4545", "-d", "uint8", "-o", out], capture_output=True)
    return out.replace("\\", "/") if os.path.isfile(out) else None


def main():
    os.makedirs(IMG_ROOT, exist_ok=True)
    os.makedirs(PREV_ROOT, exist_ok=True)

    sc1_ma = os.path.join(CONVERGED, "scenes", "lighting", "S_Scene1_JCF.ma")
    sc12_ma = os.path.join(CONVERGED, "scenes", "lighting", "SC012_Breakroom_AiToon_ShotReady.ma")

    jobs = []
    # 1. Office Locked (hybrid_split): BG_Set 1f @ 45 + CHR_Beauty 6f on 2s (45..55 b2)
    jobs.append(run_render(
        "S_Scene1_JCF_BG_Set",
        ["-s", "45", "-e", "45", "-b", "1", "-cam", "|C_Scene2_JCF|C_Scene2_JCFShape", "-rl", "BG_Set"],
        sc1_ma,
    ))
    jobs.append(run_render(
        "S_Scene1_JCF_CHR_Beauty",
        ["-s", "45", "-e", "55", "-b", "2", "-cam", "|C_Scene2_JCF|C_Scene2_JCFShape", "-rl", "CHR_Beauty"],
        sc1_ma,
    ))
    # 2. Breakroom Moving (single_pass): 6f on 2s (36..46 b2)
    jobs.append(run_render(
        "SC012_single_pass",
        ["-s", "36", "-e", "46", "-b", "2", "-cam", "|camera1|cameraShape1"],
        sc12_ma,
    ))

    # Run hybrid auditor against motion_proof/images
    aud_proc = subprocess.run(
        ["python", AUDITOR, "--images-dir", IMG_ROOT, "--out-dir", PROOF_ROOT, "--rendered-only"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )

    sc1_bg = os.path.join(IMG_ROOT, "S_Scene1_JCF", "BG_Set", "S_Scene1_JCF_BG_Set.0045.exr")
    sc1_c45 = os.path.join(IMG_ROOT, "S_Scene1_JCF", "CHR_Beauty", "S_Scene1_JCF_CHR_Beauty.0045.exr")
    sc1_c55 = os.path.join(IMG_ROOT, "S_Scene1_JCF", "CHR_Beauty", "S_Scene1_JCF_CHR_Beauty.0055.exr")
    sc12_36 = os.path.join(IMG_ROOT, "SC012_Breakroom_AiToon_ShotReady", "SC012_Breakroom_AiToon_ShotReady.0036.exr")
    sc12_46 = os.path.join(IMG_ROOT, "SC012_Breakroom_AiToon_ShotReady", "SC012_Breakroom_AiToon_ShotReady.0046.exr")

    previews = {
        "sc1_bg_0045": make_preview(sc1_bg, "sc1_bg_0045.png"),
        "sc1_chr_0045_rgb": make_preview(sc1_c45, "sc1_chr_0045_rgb.png"),
        "sc1_chr_0045_alpha": make_preview(sc1_c45, "sc1_chr_0045_alpha.png", use_alpha=True),
        "sc1_chr_0055_rgb": make_preview(sc1_c55, "sc1_chr_0055_rgb.png"),
        "sc12_0036_rgb": make_preview(sc12_36, "sc12_0036_rgb.png"),
        "sc12_0046_rgb": make_preview(sc12_46, "sc12_0046_rgb.png"),
    }

    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "resolution": "960x540",
        "jobs": jobs,
        "auditor_exit": aud_proc.returncode,
        "auditor_stdout": (aud_proc.stdout or "").strip(),
        "auditor_stderr": (aud_proc.stderr or "").strip(),
        "manifest_csv": os.path.join(PROOF_ROOT, "exr_manifest.csv").replace("\\", "/"),
        "diff_sc1_chr_45_vs_55": oiiotool_diff(sc1_c45, sc1_c55),
        "diff_sc12_36_vs_46": oiiotool_diff(sc12_36, sc12_46),
        "stats_sc1_chr_0045": oiiotool_stats(sc1_c45)[:1200],
        "previews": previews,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print("MOTION_PROOF_COMPLETE", json.dumps({
        "exits": [j["exit"] for j in jobs],
        "auditor_exit": aud_proc.returncode,
        "csv_exists": os.path.isfile(os.path.join(PROOF_ROOT, "exr_manifest.csv")),
    }), flush=True)


if __name__ == "__main__":
    main()
