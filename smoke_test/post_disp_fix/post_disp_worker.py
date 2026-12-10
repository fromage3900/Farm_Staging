import argparse
import json
import os
import subprocess
import sys
import time
import traceback

os.environ.setdefault("ARNOLD_DEFAULT_DENOISER", "0")

import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds

STAGE_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
CONVERGED_ROOT = os.path.join(STAGE_ROOT, "converged")
SCENE_PATH = os.path.join(CONVERGED_ROOT, "scenes", "Spline animation", "S_Scene1_JCF.mb")
BASE_OUT = os.path.join(STAGE_ROOT, "smoke_test", "post_disp_fix")
ARNOLD_BIN = os.environ.get("ARNOLD_BIN", r"C:/Program Files/Autodesk/Arnold/Maya2027/bin")
OIIOTOOL = os.path.join(ARNOLD_BIN, "oiiotool.exe")


def norm(p):
    return (p or "").replace("\\", "/")


def safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default


def nvidia_mem():
    try:
        p = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used,memory.free,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5,
        )
        return (p.stdout or "").strip()
    except Exception:
        return ""


def inspect_exr(path):
    info = {
        "path": norm(path),
        "exists": os.path.isfile(path),
        "size_bytes": os.path.getsize(path) if os.path.isfile(path) else 0,
        "magic_ok": False,
        "oiiotool_exit": None,
        "oiiotool_summary": "",
    }
    if not info["exists"] or info["size_bytes"] < 8:
        return info
    with open(path, "rb") as f:
        info["magic_ok"] = (f.read(4) == b"\x76\x2f\x31\x01")
    if os.path.isfile(OIIOTOOL):
        proc = subprocess.run([OIIOTOOL, "--info", path], capture_output=True, text=True)
        info["oiiotool_exit"] = proc.returncode
        info["oiiotool_summary"] = ((proc.stdout or "") + (proc.stderr or "")).strip()
    return info


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--device", required=True, choices=["cpu", "gpu"])
    args = p.parse_args()

    out_dir = os.path.join(BASE_OUT, args.device)
    os.makedirs(out_dir, exist_ok=True)
    vram_before = nvidia_mem()

    cmds.loadPlugin("mtoa", quiet=True)
    import mtoa.core as core
    core.createOptions()

    cmds.workspace(norm(CONVERGED_ROOT), openWorkspace=True)
    cmds.file(norm(SCENE_PATH), open=True, force=True, ignoreVersion=True)
    cmds.workspace(fileRule=["images", norm(out_dir)])

    # In-memory repath of C_GuyRN for smoke test only
    cguy = os.path.join(CONVERGED_ROOT, "scenes", "Refrences", "C_Guy.mb")
    for ref in cmds.ls(references=True, long=True) or []:
        if "C_Guy" in ref:
            safe(lambda r=ref: cmds.file(norm(cguy), loadReference=r))

    cam = "|C_Scene2_JCF|C_Scene2_JCFShape"
    for cs in cmds.ls(type="camera", long=True) or []:
        safe(lambda c=cs: cmds.setAttr(c + ".renderable", 1 if c == cam else 0))

    # Disable referenced AOVs (prevents 14x bloated referenced AOV sample buffers / GPU OOM)
    disabled_ref_aovs = 0
    for aov in cmds.ls(type="aiAOV", long=True) or []:
        if safe(lambda a=aov: cmds.referenceQuery(a, isNodeReferenced=True), False) and cmds.objExists(aov + ".enabled"):
            safe(lambda a=aov: cmds.setAttr(a + ".enabled", 0))
            disabled_ref_aovs += 1

    # Lock settings (1920x1080, ignoreDisplacement=1, autoTx=0, AA=3/12/0.02, GI=0, contour 1.65)
    opts = "defaultArnoldRenderOptions"
    for d in cmds.ls(type="aiImagerDenoiserOidn", long=True) or []:
        short = d.split("|")[-1].split(":")[-1]
        if "defaultArnoldDenoiser" in short and not safe(lambda n=d: cmds.referenceQuery(n, isNodeReferenced=True), False):
            safe(lambda n=d: cmds.delete(n))

    existing_imagers = cmds.listConnections(opts + ".imagers", source=True, destination=False, plugs=True) or []
    for idx, src_plug in enumerate(existing_imagers):
        safe(lambda sp=src_plug, i=idx: cmds.disconnectAttr(sp, f"{opts}.imagers[{i}]"))

    for aname, val in (
        ("ignoreDisplacement", 1),
        ("ignoreSss", 1),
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
        if cmds.objExists(opts + "." + aname):
            cmds.setAttr(opts + "." + aname, val)

    if args.device == "gpu":
        cmds.setAttr(opts + ".renderDevice", 1)
        if cmds.objExists(opts + ".gpuDeviceSelection"):
            safe(lambda: cmds.setAttr(opts + ".gpuDeviceSelection", 0))
        den = cmds.createNode("aiImagerDenoiserOptix", name="post_disp_optix")
    else:
        cmds.setAttr(opts + ".renderDevice", 0)
        den = cmds.createNode("aiImagerDenoiserOidn", name="post_disp_oidn")
    cmds.connectAttr(den + ".message", opts + ".imagers[0]", force=True)

    cmds.setAttr("defaultArnoldFilter.aiTranslator", "contour", type="string")
    cmds.setAttr("defaultArnoldFilter.width", 1.65)
    cmds.setAttr("defaultArnoldDriver.aiTranslator", "exr", type="string")
    cmds.setAttr("defaultArnoldDriver.halfPrecision", 1)
    cmds.setAttr("defaultArnoldDriver.exrCompression", 2)
    cmds.setAttr("defaultArnoldDriver.preserveLayerName", 0)
    if cmds.objExists("defaultArnoldDriver.outputMode"):
        safe(lambda: cmds.setAttr("defaultArnoldDriver.outputMode", 2))

    cmds.setAttr("defaultResolution.width", 1920)
    cmds.setAttr("defaultResolution.height", 1080)
    cmds.setAttr("defaultResolution.deviceAspectRatio", 1920.0 / 1080.0)
    cmds.setAttr("defaultRenderGlobals.animation", 1)
    cmds.setAttr("defaultRenderGlobals.putFrameBeforeExt", 1)
    cmds.setAttr("defaultRenderGlobals.periodInExt", 1)
    cmds.setAttr("defaultRenderGlobals.extensionPadding", 4)

    # Setup BG_Set and CHR_Beauty
    import maya.app.renderSetup.model.renderSetup as renderSetup
    rs = renderSetup.instance()
    try:
        rs.clearAll()
    except Exception:
        pass

    all_meshes = cmds.ls(type="mesh", long=True) or []
    set_trs, chr_trs, floor_sh = set(), set(), []
    for m in all_meshes:
        ml = m.lower()
        tr = (cmds.listRelatives(m, parent=True, fullPath=True) or [m])[0]
        if "c_guy" in ml:
            chr_trs.add(tr)
        else:
            set_trs.add(tr)
            if any(k in ml for k in ("floor", "ground", "pplane")):
                floor_sh.append(m)

    sm = cmds.shadingNode("aiShadowMatte", asShader=True, name="test_shadow_matte")
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name="test_shadow_matteSG")
    cmds.connectAttr(sm + ".outColor", sg + ".surfaceShader", force=True)

    bg_l = rs.createRenderLayer("BG_Set")
    bg_l.createCollection("set_geo").getSelector().staticSelection.set(sorted(set_trs))

    chr_l = rs.createRenderLayer("CHR_Beauty")
    chr_l.createCollection("chr_geo").getSelector().staticSelection.set(sorted(chr_trs))
    set_shapes = []
    for t in set_trs:
        set_shapes.extend(cmds.listRelatives(t, shapes=True, fullPath=True, type="mesh") or [])
    if set_shapes:
        pv = chr_l.createCollection("set_holdout")
        pv.getSelector().staticSelection.set(sorted(set(set_shapes)))
        ov = pv.createAbsoluteOverride(sorted(set(set_shapes))[0], "primaryVisibility")
        ov.setAttrValue(0)
    if floor_sh:
        fl = chr_l.createCollection("floor_matte")
        fl.getSelector().staticSelection.set(sorted(set(floor_sh)))
        mo = fl.createOverride("floor_matte_ov", "materialOverride")
        mo.setMaterial(sg)

    renders = {}
    vram_samples = [vram_before]
    for lname in ("BG_Set", "CHR_Beauty"):
        rs.switchToLayer(rs.getRenderLayer(lname))
        pref = f"S_Scene1_JCF_{lname}"
        cmds.setAttr("defaultRenderGlobals.imageFilePrefix", pref, type="string")
        cmds.setAttr("defaultRenderGlobals.startFrame", 1)
        cmds.setAttr("defaultRenderGlobals.endFrame", 1)
        cmds.currentTime(1, edit=True)
        t0 = time.time()
        cmds.arnoldRender(cam=cam)
        dt = round(time.time() - t0, 3)
        vram_samples.append(nvidia_mem())

        found = None
        for r, _, fs in os.walk(out_dir):
            for fn in sorted(fs):
                if pref in fn and fn.lower().endswith(".exr"):
                    found = os.path.join(r, fn)
                    break
            if found:
                break
        exr = inspect_exr(found) if found else {"exists": False, "size_bytes": 0, "magic_ok": False}
        exr["sec_per_frame"] = dt
        renders[lname] = exr

    res = {
        "device": args.device,
        "resolution": "1920x1080",
        "ignoreDisplacement": 1,
        "disabled_ref_aovs": disabled_ref_aovs,
        "vram_samples_used_free_total_mib": vram_samples,
        "ok": all(v.get("exists") and v.get("size_bytes", 0) > 0 and v.get("magic_ok") for v in renders.values()),
        "renders": renders,
    }
    with open(os.path.join(BASE_OUT, f"{args.device}_result.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)
    print(f"POST_DISP_{args.device.upper()}_DONE", json.dumps(res), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(1)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)
