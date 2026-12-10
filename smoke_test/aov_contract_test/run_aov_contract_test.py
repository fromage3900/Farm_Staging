import json
import os
import re
import shutil
import subprocess
import sys
import time

STAGE_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
CONVERGED = os.path.join(STAGE_ROOT, "converged")
OUT_ROOT = os.path.join(STAGE_ROOT, "smoke_test", "aov_contract_test")
MAYA_BIN = os.environ.get("MAYA_BIN", r"C:/Program Files/Autodesk/Maya2027/bin")
ARNOLD_BIN = os.environ.get("ARNOLD_BIN", r"C:/Program Files/Autodesk/Arnold/Maya2027/bin")
MAYAPY = os.path.join(MAYA_BIN, "mayapy.exe")
RENDER_EXE = os.path.join(MAYA_BIN, "Render.exe")
OIIOTOOL = os.path.join(ARNOLD_BIN, "oiiotool.exe")
SRC_SCENE = os.path.join(CONVERGED, "scenes", "Spline animation", "S_Scene1_JCF.mb")
TEST_MA = os.path.join(OUT_ROOT, "S_Scene1_JCF_aovtest.ma")
RENDER_LOG = os.path.join(STAGE_ROOT, "logs", "aov_contract_render.log")
OUT_JSON = os.path.join(STAGE_ROOT, "logs", "aov_contract_validation.json")

PREP_SCRIPT = os.path.join(OUT_ROOT, "_prep_aov_test.py")

PREP_CODE = r'''import os, re, sys, traceback
os.environ["ARNOLD_DEFAULT_DENOISER"] = "0"
import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds

STAGE_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
CONVERGED = os.path.join(STAGE_ROOT, "converged")
SRC_SCENE = os.path.join(CONVERGED, "scenes", "Spline animation", "S_Scene1_JCF.mb")
DST_MA = os.path.join(STAGE_ROOT, "smoke_test", "aov_contract_test", "S_Scene1_JCF_aovtest.ma")

def safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default

def norm(p):
    return (p or "").replace("\\", "/")

cmds.loadPlugin("mtoa", quiet=True)
cmds.workspace(norm(CONVERGED), openWorkspace=True)
cmds.file(norm(SRC_SCENE), open=True, force=True, ignoreVersion=True, loadReferenceDepth="none")

for u in cmds.ls(type="unknown") or []:
    safe(lambda n=u: cmds.lockNode(n, lock=False))
    safe(lambda n=u: cmds.delete(n))
for up in cmds.unknownPlugin(query=True, list=True) or []:
    safe(lambda p=up: cmds.unknownPlugin(p, remove=True))

for ip in cmds.ls(type="imagePlane", long=True) or []:
    safe(lambda n=ip: cmds.setAttr(n + ".displayMode", 0))
    safe(lambda n=ip: cmds.setAttr(n + ".visibility", 0))
    for par in cmds.listRelatives(ip, parent=True, fullPath=True) or []:
        safe(lambda p=par: cmds.setAttr(p + ".visibility", 0))

cam = "|C_Scene2_JCF|C_Scene2_JCFShape"
for cs in cmds.ls(type="camera", long=True) or []:
    safe(lambda c=cs: cmds.setAttr(c + ".renderable", 1 if c == cam else 0))

import maya.app.renderSetup.model.renderSetup as renderSetup
rs = renderSetup.instance()
safe(lambda: rs.clearAll())
safe(lambda: rs.getDefaultRenderLayer().setRenderable(True))

cmds.setAttr("defaultRenderGlobals.currentRenderer", "arnold", type="string")
import mtoa.core as core
import mtoa.aovs as aovs
core.createOptions()
if not cmds.objExists("defaultArnoldFilter"):
    cmds.createNode("aiAOVFilter", name="defaultArnoldFilter")
if not cmds.objExists("defaultArnoldDriver"):
    cmds.createNode("aiAOVDriver", name="defaultArnoldDriver")

opts = "defaultArnoldRenderOptions"

# Disable all pre-existing aiAOVs (local + referenced) and disconnect local aovList/aovShaders
for aov in cmds.ls(type="aiAOV", long=True) or []:
    if cmds.objExists(aov + ".enabled"):
        safe(lambda a=aov: cmds.setAttr(a + ".enabled", 0))
    if not safe(lambda a=aov: cmds.referenceQuery(a, isNodeReferenced=True), False):
        safe(lambda a=aov: cmds.delete(a))

for plug_attr in ("aovList", "aovShaders"):
    conns = cmds.listConnections(opts + "." + plug_attr, source=True, destination=False, plugs=True, connections=True) or []
    for i in range(0, len(conns), 2):
        safe(lambda src=conns[i+1], dst=conns[i]: cmds.disconnectAttr(src, dst))

# Clean existing denoisers & imagers
for d in cmds.ls(type=("aiImagerDenoiserOidn", "aiImagerDenoiserOptix"), long=True) or []:
    if not safe(lambda n=d: cmds.referenceQuery(n, isNodeReferenced=True), False):
        safe(lambda n=d: cmds.delete(n))
existing_im = cmds.listConnections(opts + ".imagers", source=True, destination=False, plugs=True) or []
for idx, src in enumerate(existing_im):
    safe(lambda p=src, i=idx: cmds.disconnectAttr(p, f"{opts}.imagers[{i}]"))

# Arnold core options
for attr_name, val in (
    ("renderDevice", 0),
    ("aovMode", 1),
    ("outputVarianceAOVs", 0),
    ("ignoreDisplacement", 1),
    ("autoTx", 0),
    ("AASamples", 3),
    ("enableAdaptiveSampling", 1),
    ("AASamplesMax", 12),
    ("AAAdaptiveThreshold", 0.02),
    ("GIDiffuseSamples", 0),
    ("GISpecularSamples", 0),
    ("GITransmissionSamples", 0),
    ("GISssSamples", 0),
    ("GIVolumeSamples", 0),
    ("GIDiffuseDepth", 0),
    ("GISpecularDepth", 1),
    ("GITotalDepth", 2),
):
    if cmds.objExists(opts + "." + attr_name):
        cmds.setAttr(opts + "." + attr_name, val)

# Denoise RGBA beauty only via OIDN imager
den = cmds.createNode("aiImagerDenoiserOidn", name="film304_denoiser_oidn")
cmds.setAttr(den + ".layerSelection", "RGBA", type="string")
cmds.connectAttr(den + ".message", opts + ".imagers[0]", force=True)

# Beauty filter: contour 1.65
cmds.setAttr("defaultArnoldFilter.aiTranslator", "contour", type="string")
cmds.setAttr("defaultArnoldFilter.width", 1.65)

# Driver: single merged EXR, zips, ACEScg, halfPrecision=1
cmds.setAttr("defaultArnoldDriver.aiTranslator", "exr", type="string")
cmds.setAttr("defaultArnoldDriver.mergeAOVs", 1)
cmds.setAttr("defaultArnoldDriver.halfPrecision", 1)
cmds.setAttr("defaultArnoldDriver.exrCompression", 2)  # zips
cmds.setAttr("defaultArnoldDriver.preserveLayerName", 0)
if cmds.objExists("defaultArnoldDriver.colorManagement"):
    safe(lambda: cmds.setAttr("defaultArnoldDriver.colorManagement", 0))
if cmds.objExists("defaultArnoldDriver.outputMode"):
    safe(lambda: cmds.setAttr("defaultArnoldDriver.outputMode", 2))

# Create whitelisted AOVs: Z, N, crypto_object (NO denoise flags)
ai = aovs.AOVInterface()
z_aov = ai.addAOV("Z", aovType="float")
if cmds.objExists(z_aov.node + ".denoise"):
    cmds.setAttr(z_aov.node + ".denoise", 0)

n_aov = ai.addAOV("N", aovType="vector")
if cmds.objExists(n_aov.node + ".denoise"):
    cmds.setAttr(n_aov.node + ".denoise", 0)
# Explicitly ensure N uses closest_filter, not contour_filter
n_filt = cmds.createNode("aiAOVFilter", name="film304_N_closest_filter")
cmds.setAttr(n_filt + ".aiTranslator", "closest", type="string")
cmds.connectAttr(n_filt + ".message", n_aov.node + ".outputs[0].filter", force=True)

c_aov = ai.addAOV("crypto_object", aovShader="cryptomatte")
if cmds.objExists(c_aov.node + ".denoise"):
    cmds.setAttr(c_aov.node + ".denoise", 0)
c_filt = cmds.createNode("aiAOVFilter", name="film304_crypto_gaussian_filter")
cmds.setAttr(c_filt + ".aiTranslator", "gaussian", type="string")
cmds.setAttr(c_filt + ".width", 2.0)
cmds.connectAttr(c_filt + ".message", c_aov.node + ".outputs[0].filter", force=True)

for cnode in cmds.ls(type="cryptomatte") or []:
    cmds.setAttr(cnode + ".cryptomatteDepth", 6)
    cmds.setAttr(cnode + ".sidecarManifests", 0)
    cmds.setAttr(cnode + ".previewInExr", 0)
    cmds.setAttr(cnode + ".aovCryptoObject", "crypto_object", type="string")
    cmds.setAttr(cnode + ".aovCryptoAsset", "", type="string")
    cmds.setAttr(cnode + ".aovCryptoMaterial", "", type="string")

# Common settings
cmds.setAttr("defaultResolution.width", 1920)
cmds.setAttr("defaultResolution.height", 1080)
cmds.setAttr("defaultResolution.deviceAspectRatio", 1920.0 / 1080.0)
cmds.setAttr("defaultRenderGlobals.imageFilePrefix", "<Scene>/<Scene>", type="string")
cmds.setAttr("defaultRenderGlobals.animation", 1)
cmds.setAttr("defaultRenderGlobals.putFrameBeforeExt", 1)
cmds.setAttr("defaultRenderGlobals.periodInExt", 1)
cmds.setAttr("defaultRenderGlobals.extensionPadding", 4)
cmds.setAttr("defaultRenderGlobals.byFrameStep", 2)
cmds.setAttr("defaultRenderGlobals.startFrame", 1)
cmds.setAttr("defaultRenderGlobals.endFrame", 1)

cmds.file(rename=norm(DST_MA))
cmds.file(save=True, type="mayaAscii", force=True)

# Multiline .ma reference remap
ref_map = {
    "c_guy.mb": "scenes/Refrences/C_Guy.mb",
    "s_officescene01_aitoonshaded.mb": "scenes/Refrences/S_OfficeScene01_AiToonShaded.mb",
}
ref_stmt_re = re.compile(r'(?:^|\n)file\s+-r(?:di)?\b[^;]+;', re.MULTILINE)
path_re = re.compile(r'(")([^"\r\n]+\.(?:ma|mb|fbx)(?:\{\d+\})?)(")', re.IGNORECASE)
with open(DST_MA, "r", encoding="utf-8", errors="replace") as f:
    txt = f.read()
def repl_stmt(m):
    stmt = re.sub(r"\s+-dr\s+1\b", "", m.group(0))
    return path_re.sub(lambda pm: (pm.group(1) + ref_map.get(os.path.basename(re.sub(r"\{\d+\}$", "", pm.group(2).replace("\\", "/"))).lower(), pm.group(2)) + pm.group(3)), stmt)
txt = ref_stmt_re.sub(repl_stmt, txt)
with open(DST_MA, "w", encoding="utf-8", errors="replace") as f:
    f.write(txt)

print("PREP_AOV_TEST_OK", DST_MA, flush=True)
sys.stdout.flush()
os._exit(0)
'''


def vram_snapshot():
    try:
        p = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.used,memory.free,memory.total", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=5
        )
        return (p.stdout or "").strip()
    except Exception:
        return ""


def main():
    os.makedirs(OUT_ROOT, exist_ok=True)
    for sub in ("_probe64", "_probe64_v2", "_probe64_v3"):
        p = os.path.join(OUT_ROOT, sub)
        if os.path.isdir(p):
            shutil.rmtree(p, ignore_errors=True)

    with open(PREP_SCRIPT, "w", encoding="utf-8") as f:
        f.write(PREP_CODE)

    env = os.environ.copy()
    env["ARNOLD_DEFAULT_DENOISER"] = "0"

    p1_log = os.path.join(STAGE_ROOT, "logs", "aov_contract_prep.log")
    t_prep0 = time.time()
    if os.path.isfile(TEST_MA) and "--force-prep" not in sys.argv:
        prep_sec = 0.0
    else:
        with open(p1_log, "w", encoding="utf-8", errors="replace") as pf:
            p1 = subprocess.run([MAYAPY, PREP_SCRIPT], stdout=pf, stderr=subprocess.STDOUT, env=env, timeout=180)
        if p1.returncode != 0 or not os.path.isfile(TEST_MA):
            raise RuntimeError(f"Failed to create {TEST_MA}: exit={p1.returncode}")
        prep_sec = round(time.time() - t_prep0, 2)

    vram_before = vram_snapshot()
    cmd = [
        RENDER_EXE,
        "-r", "arnold",
        "-proj", CONVERGED,
        "-rd", OUT_ROOT,
        "-s", "1", "-e", "1", "-b", "1",
        "-cam", "|C_Scene2_JCF|C_Scene2_JCFShape",
        "-ai:device", "0",
        "-ai:threads", "24",
        "-ai:lve", "2",
        "-ai:alf", "1",
        "-ai:aerr", "1",
        TEST_MA,
    ]
    t0 = time.time()
    with open(RENDER_LOG, "w", encoding="utf-8", errors="replace") as rf:
        p2 = subprocess.run(cmd, stdout=rf, stderr=subprocess.STDOUT, env=env, timeout=1200)
    render_wall = round(time.time() - t0, 3)
    vram_after = vram_snapshot()

    with open(RENDER_LOG, "r", encoding="utf-8", errors="replace") as rf:
        combined_log = rf.read()

    exr_path = os.path.join(OUT_ROOT, "S_Scene1_JCF_aovtest", "S_Scene1_JCF_aovtest.0001.exr")
    if not os.path.isfile(exr_path):
        # Fallback search
        for r, _, fs in os.walk(OUT_ROOT):
            for fn in fs:
                if fn.endswith(".exr"):
                    exr_path = os.path.join(r, fn)
                    break

    oiiotool_info = ""
    oiiotool_stats = ""
    if os.path.isfile(exr_path):
        oi = subprocess.run([OIIOTOOL, "--info", "-v", exr_path], capture_output=True, text=True, encoding="utf-8", errors="replace")
        oiiotool_info = (oi.stdout or "") + (oi.stderr or "")
        os_p = subprocess.run([OIIOTOOL, "--stats", exr_path], capture_output=True, text=True, encoding="utf-8", errors="replace")
        oiiotool_stats = (os_p.stdout or "") + (os_p.stderr or "")

    # Extract peak process RAM from Arnold log lines (HH:MM:SS  1234MB)
    ram_vals = [int(m) for m in re.findall(r"^\d{2}:\d{2}:\d{2}\s+(\d+)MB\b", combined_log, re.M)]
    peak_ram_mb = max(ram_vals) if ram_vals else None
    stats_peak_m = re.search(r"arnold/stats/memory/peak:\s*([0-9.]+)", oiiotool_info)
    render_time_m = re.search(r"arnold/stats/time/render:\s*([0-9.]+)", oiiotool_info)

    result = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "scene": "scenes/Spline animation/S_Scene1_JCF.mb",
        "prep_sec": prep_sec,
        "render_exit": p2.returncode,
        "render_wall_sec": render_wall,
        "arnold_render_sec": float(render_time_m.group(1)) if render_time_m else None,
        "peak_ram_log_mb": peak_ram_mb,
        "arnold_stats_peak_mb": float(stats_peak_m.group(1)) if stats_peak_m else None,
        "vram_before": vram_before,
        "vram_after": vram_after,
        "exr_path": exr_path.replace("\\", "/"),
        "exr_exists": os.path.isfile(exr_path),
        "exr_size_mb": round(os.path.getsize(exr_path) / 1048576.0, 2) if os.path.isfile(exr_path) else 0.0,
        "oiiotool_info": oiiotool_info,
        "oiiotool_stats": oiiotool_stats,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print("AOV_CONTRACT_TEST_DONE", json.dumps({
        "exit": p2.returncode,
        "wall_sec": render_wall,
        "arnold_sec": result["arnold_render_sec"],
        "peak_mb": peak_ram_mb,
        "exr_mb": result["exr_size_mb"],
    }), flush=True)


if __name__ == "__main__":
    main()
