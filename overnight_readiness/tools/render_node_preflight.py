"""Render-node preflight validator (called by render_node_preflight.bat).

Verifies >= 10 GB free disk space on the workspace drive, runs a 1-frame 160x90
Render.exe -ai:alf 1 -ai:lve 2 render of license_sanity.ma, fails on any
license/watermark warning, and checks OpenEXR magic header 0x762f3101.
"""
import json
import os
import shutil
import subprocess
import sys

tools_dir = os.path.abspath(sys.argv[1])
out_dir = os.path.abspath(sys.argv[2])
log_file = os.path.abspath(sys.argv[3])

maya_bin = os.environ.get("MAYA_BIN", r"C:\Program Files\Autodesk\Maya2027\bin")
render_exe = os.path.join(maya_bin, "Render.exe")
scene = os.path.join(tools_dir, "license_sanity.ma")
report_json = os.path.join(os.path.dirname(log_file), "preflight_last.json")

os.makedirs(out_dir, exist_ok=True)
os.makedirs(os.path.dirname(log_file), exist_ok=True)

usage = shutil.disk_usage(tools_dir)
free_gb = round(usage.free / (1024 ** 3), 2)
if free_gb < 10.0:
    print(f"[FAIL] Low free disk space on {tools_dir}: {free_gb} GB (< 10 GB required)")
    sys.exit(1)

for fn in os.listdir(out_dir):
    if fn.lower().endswith(".exr"):
        try:
            os.remove(os.path.join(out_dir, fn))
        except OSError:
            pass

env = os.environ.copy()
env["ARNOLD_DEFAULT_DENOISER"] = "0"
cmd = [
    render_exe,
    "-r", "arnold",
    "-rd", out_dir,
    "-im", "preflight",
    "-s", "1", "-e", "1",
    "-x", "160", "-y", "90",
    "-ai:device", "0",
    "-ai:alf", "1",
    "-ai:aerr", "1",
    "-ai:lve", "2",
    scene,
]
proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=env, timeout=180)
with open(log_file, "w", encoding="utf-8") as f:
    f.write(proc.stdout or "")

low = (proc.stdout or "").lower()
bad_tokens = [tok for tok in (
    "watermark",
    "failed to checkout",
    "no license",
    "licensing error",
    "aborting render",
    "clm error",
) if tok in low]

exrs = []
for r, _, fs in os.walk(out_dir):
    for fn in fs:
        if fn.lower().endswith(".exr"):
            fp = os.path.join(r, fn)
            sz = os.path.getsize(fp)
            magic_ok = False
            if sz >= 8:
                with open(fp, "rb") as f:
                    magic_ok = (f.read(4) == b"\x76\x2f\x31\x01")
            exrs.append({"path": fp.replace("\\", "/"), "size_bytes": sz, "magic_ok": magic_ok})

passed = (proc.returncode == 0) and (not bad_tokens) and bool(exrs) and all(x["magic_ok"] for x in exrs)
summary = {
    "pass": passed,
    "free_gb": free_gb,
    "render_exit_code": proc.returncode,
    "bad_license_tokens": bad_tokens,
    "exrs": exrs,
    "log_file": log_file.replace("\\", "/"),
}
with open(report_json, "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2)

if passed:
    print(f"NODE READY FOR OVERNIGHT QUEUE | free={free_gb} GB | exr={exrs[0]['size_bytes']} B | exit=0")
    sys.exit(0)
else:
    print("DO NOT QUEUE - LICENSE/ENV BLOCKED:", json.dumps(summary))
    sys.exit(1)
