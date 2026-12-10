import json
import os
import re
import subprocess
import time

STAGE_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OR_ROOT = os.path.join(STAGE_ROOT, "overnight_readiness")
PROOFS_DIR = os.path.join(OR_ROOT, "proofs")
LOGS_DIR = os.path.join(OR_ROOT, "logs")
TOOLS_DIR = os.path.join(OR_ROOT, "tools")

MAYA_BIN = os.environ.get("MAYA_BIN", r"C:/Program Files/Autodesk/Maya2027/bin")
ARNOLD_BIN = os.environ.get("ARNOLD_BIN", r"C:/Program Files/Autodesk/Arnold/Maya2027/bin")
MAYAPY = os.path.join(MAYA_BIN, "mayapy.exe")
RENDER_EXE = os.path.join(MAYA_BIN, "Render.exe")
OIIOTOOL = os.path.join(ARNOLD_BIN, "oiiotool.exe")

BREAKROOM_PROJ = r"F:\Film304_CONVERGED_RENDER_SAFE\Breakroom_AiToonShaded"
BREAKROOM_SCENE = os.path.join(BREAKROOM_PROJ, "scenes", "S_Breakroom_AiToonShaded_v002_CONVERGED_20261209.mb")
HELPER = os.path.join(TOOLS_DIR, "maya_proof_helper.py")


def run_cmd(cmd, log_path, timeout=900):
    env = os.environ.copy()
    env["ARNOLD_DEFAULT_DENOISER"] = "0"
    t0 = time.time()
    timed_out = False
    try:
        proc = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", env=env, timeout=timeout,
        )
        rc = proc.returncode
        out = proc.stdout or ""
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        rc = -999
        out = exc.stdout if isinstance(exc.stdout, str) else ((exc.stdout or b"").decode("utf-8", errors="replace"))
        out += f"\n[TIMEOUT after {timeout}s]\n"
    dt = round(time.time() - t0, 3)
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(out)
    return rc, dt, timed_out, out


def oiio_run(args):
    proc = subprocess.run([OIIOTOOL] + args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return proc.returncode, ((proc.stdout or "") + (proc.stderr or "")).strip()


def parse_oiio_info(path):
    rc, txt = oiio_run(["--info", "-v", path])
    channels = []
    m = re.search(r"channel list:\s*([^\r\n]+)", txt)
    if m:
        channels = [c.strip() for c in m.group(1).split(",") if c.strip()]
    flt = re.search(r'arnold/aovs/RGBA/filter:\s*"([^"]+)"', txt)
    fw = re.search(r"arnold/aovs/RGBA/filter_width:\s*([^\r\n]+)", txt)
    crypto_manifests = re.findall(r"(cryptomatte/[^/\s]+/manifest):\s*([^\r\n]+)", txt)
    return {
        "oiiotool_exit": rc,
        "channels": channels,
        "rgba_filter": flt.group(1) if flt else None,
        "rgba_filter_width": fw.group(1).strip() if fw else None,
        "cryptomatte_manifests": {k: len(v) for k, v in crypto_manifests},
        "info_head": "\n".join(txt.splitlines()[:30]),
    }


def parse_stats(args):
    rc, txt = oiio_run(args)
    out = {"exit": rc, "raw": txt}
    for key, pat in (
        ("min", r"Stats Min:\s*([^\r\n]+)"),
        ("max", r"Stats Max:\s*([^\r\n]+)"),
        ("avg", r"Stats Avg:\s*([^\r\n]+)"),
        ("stddev", r"Stats StdDev:\s*([^\r\n]+)"),
        ("nan", r"Stats NanCount:\s*([^\r\n]+)"),
    ):
        m = re.search(pat, txt)
        if m:
            out[key] = m.group(1).strip()
    return out


def parse_arnold_log_metrics(text):
    frame_times = []
    # Match lines like: 00:08:52 3400MB | frame time  0:08:52  OR  render done in 0:08.52
    for ln in text.splitlines():
        m_rd = re.search(r"render done in\s+(\d+):(\d+(?:\.\d+)?)", ln)
        if m_rd:
            mins = int(m_rd.group(1)) + float(m_rd.group(2)) / 60.0
            frame_times.append({"line": ln.strip(), "minutes": round(mins, 3)})
    peaks = [int(x) for x in re.findall(r"\b(\d+)MB\b", text)]
    rays = [ln.strip() for ln in text.splitlines() if "ray" in ln.lower() and ("transmission" in ln.lower() or "total" in ln.lower())]
    return {
        "render_done_timings": frame_times,
        "peak_memory_mb": max(peaks) if peaks else None,
        "ray_lines": rays[:20],
    }


def find_newest_exr(root_dir):
    hits = []
    for r, _, fs in os.walk(root_dir):
        for fn in fs:
            if fn.lower().endswith(".exr"):
                fp = os.path.join(r, fn)
                hits.append((os.path.getmtime(fp), fp))
    hits.sort(reverse=True)
    return hits[0][1] if hits else None


def main():
    os.makedirs(PROOFS_DIR, exist_ok=True)
    os.makedirs(LOGS_DIR, exist_ok=True)
    report = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S")}

    # --- SUBTEST 2A: Interactive vs Batch 960x540 + Cryptomatte ---
    print("SUBTEST_2A_INTERACTIVE_960...", flush=True)
    irc, idt, ito, _ = run_cmd([MAYAPY, HELPER, "--mode", "interactive_960"], os.path.join(LOGS_DIR, "proof2a_interactive_960.log"), timeout=1500)
    int_res_path = os.path.join(PROOFS_DIR, "interactive_960_result.json")
    int_json = {}
    if os.path.isfile(int_res_path):
        with open(int_res_path, "r", encoding="utf-8") as f:
            int_json = json.load(f)
    int_exr = int_json["exrs"][0]["path"] if int_json.get("exrs") else find_newest_exr(os.path.join(PROOFS_DIR, "interactive_960"))

    print("SUBTEST_2A_BATCH_960...", flush=True)
    batch960_dir = os.path.join(PROOFS_DIR, "batch_960")
    os.makedirs(batch960_dir, exist_ok=True)
    brc, bdt, bto, bout = run_cmd([
        RENDER_EXE, "-r", "arnold",
        "-proj", BREAKROOM_PROJ,
        "-rd", batch960_dir,
        "-im", "batch_f001",
        "-s", "1", "-e", "1",
        "-x", "960", "-y", "540",
        "-cam", "CAM_BR_EspressoCounterShape",
        "-rl", "Film304_Beauty",
        "-ai:device", "0", "-ai:threads", "16", "-ai:lve", "2",
        BREAKROOM_SCENE,
    ], os.path.join(LOGS_DIR, "proof2a_batch_960.log"), timeout=1500)
    batch_exr = find_newest_exr(batch960_dir)

    sub2a = {
        "interactive": {"exit": irc, "timed_out": ito, "wall_sec": idt, "arnold_sec": int_json.get("elapsed_sec"), "exr": int_exr},
        "batch": {"exit": brc, "timed_out": bto, "wall_sec": bdt, "exr": batch_exr, "size_bytes": os.path.getsize(batch_exr) if batch_exr else 0, "metrics": parse_arnold_log_metrics(bout)},
    }
    if int_exr and batch_exr:
        sub2a["interactive_info"] = parse_oiio_info(int_exr)
        sub2a["batch_info"] = parse_oiio_info(batch_exr)
        drc, dtxt = oiio_run([int_exr, batch_exr, "--ch", "R,G,B,A", "--diff"])
        sub2a["diff_rgba"] = {"exit": drc, "output": dtxt}
        sub2a["interactive_alpha_stats"] = parse_stats([int_exr, "--ch", "A", "--printstats"])
        sub2a["batch_alpha_stats"] = parse_stats([batch_exr, "--ch", "A", "--printstats"])
        chans = sub2a["batch_info"]["channels"]
        co_ch = next((c for c in chans if c.startswith("crypto_object00.R") or c == "crypto_object00.red" or "crypto_object00" in c), None)
        cm_ch = next((c for c in chans if c.startswith("crypto_material00.R") or c == "crypto_material00.red" or "crypto_material00" in c), None)
        if co_ch:
            sub2a["batch_crypto_object_stats"] = parse_stats([batch_exr, "--ch", co_ch, "--printstats"])
        if cm_ch:
            sub2a["batch_crypto_material_stats"] = parse_stats([batch_exr, "--ch", cm_ch, "--printstats"])
    report["subtest_2a_batch_vs_interactive"] = sub2a

    # --- SUBTEST 2B: Mute Bifrost + 1080p Frames 1..2 Benchmark ---
    print("SUBTEST_2B_MUTE_BIFROST...", flush=True)
    mrc, mdt, mto, _ = run_cmd([MAYAPY, HELPER, "--mode", "mute_bifrost"], os.path.join(LOGS_DIR, "proof2b_mute_bifrost.log"), timeout=180)
    with open(os.path.join(PROOFS_DIR, "bifrost_mute_and_glass_audit.json"), "r", encoding="utf-8") as f:
        mute_glass_audit = json.load(f)

    muted_scene = os.path.join(PROOFS_DIR, "breakroom_bifrost_muted.mb")
    bm1080_dir = os.path.join(PROOFS_DIR, "bifrost_muted_1080")
    os.makedirs(bm1080_dir, exist_ok=True)
    print("SUBTEST_2B_RENDER_1080_F1_F2...", flush=True)
    r2rc, r2dt, r2to, r2out = run_cmd([
        RENDER_EXE, "-r", "arnold",
        "-proj", BREAKROOM_PROJ,
        "-rd", bm1080_dir,
        "-im", "bif_muted_1080",
        "-s", "1", "-e", "2",
        "-x", "1920", "-y", "1080",
        "-cam", "CAM_BR_EspressoCounterShape",
        "-rl", "Film304_Beauty",
        "-ai:device", "0", "-ai:threads", "16", "-ai:lve", "2",
        muted_scene,
    ], os.path.join(LOGS_DIR, "proof2b_bifrost_muted_1080.log"), timeout=1800)
    bm_exrs = []
    for r, _, fs in os.walk(bm1080_dir):
        for fn in sorted(fs):
            if fn.lower().endswith(".exr"):
                fp = os.path.join(r, fn)
                bm_exrs.append({"path": fp.replace("\\", "/"), "size_bytes": os.path.getsize(fp)})
    report["subtest_2b_bifrost_muted_1080"] = {
        "mute_audit": mute_glass_audit,
        "exit": r2rc,
        "timed_out": r2to,
        "total_wall_sec": r2dt,
        "metrics": parse_arnold_log_metrics(r2out),
        "exrs": bm_exrs,
    }

    # --- SUBTEST 2C: Frosted Glass 960x540 Test ---
    fg_dir = os.path.join(PROOFS_DIR, "frosted_glass_960")
    os.makedirs(fg_dir, exist_ok=True)
    fg_cam = "CAM_BR_WideEstablishShape" if "CAM_BR_WideEstablishShape" in mute_glass_audit.get("cameras", []) else "BR_WideShape"
    print(f"SUBTEST_2C_FROSTED_GLASS_960 ({fg_cam})...", flush=True)
    fgrc, fgdt, fgto, fgout = run_cmd([
        RENDER_EXE, "-r", "arnold",
        "-proj", BREAKROOM_PROJ,
        "-rd", fg_dir,
        "-im", "frosted_glass_960",
        "-s", "1", "-e", "1",
        "-x", "960", "-y", "540",
        "-cam", fg_cam,
        "-rl", "Film304_Beauty",
        "-ai:device", "0", "-ai:threads", "16", "-ai:lve", "2",
        muted_scene,
    ], os.path.join(LOGS_DIR, "proof2c_frosted_glass_960.log"), timeout=600)
    fg_exr = find_newest_exr(fg_dir)
    sub2c = {
        "camera": fg_cam,
        "exit": fgrc,
        "wall_sec": fgdt,
        "exr": fg_exr.replace("\\", "/") if fg_exr else None,
        "size_bytes": os.path.getsize(fg_exr) if fg_exr else 0,
        "metrics": parse_arnold_log_metrics(fgout),
        "glass_audit": {
            "glass_meshes_count": mute_glass_audit.get("glass_meshes_count"),
            "glass_shaders": mute_glass_audit.get("glass_shaders"),
            "transmission_samples": mute_glass_audit.get("transmission_samples"),
            "transmission_depth": mute_glass_audit.get("transmission_depth"),
        },
    }
    if fg_exr:
        sub2c["alpha_stats"] = parse_stats([fg_exr, "--ch", "A", "--printstats"])
    with open(os.path.join(PROOFS_DIR, "frosted_glass_probe.json"), "w", encoding="utf-8") as f:
        json.dump(sub2c, f, indent=2)
    report["subtest_2c_frosted_glass"] = sub2c

    with open(os.path.join(LOGS_DIR, "batch_and_vfx_proofs.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print("ALL_PROOFS_DONE", flush=True)


if __name__ == "__main__":
    main()
