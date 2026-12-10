import argparse
import json
import os
import sys
import time
import traceback

os.environ.setdefault("ARNOLD_DEFAULT_DENOISER", "0")

import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds

BREAKROOM_PROJ = r"F:\Film304_CONVERGED_RENDER_SAFE\Breakroom_AiToonShaded"
BREAKROOM_SCENE = os.path.join(BREAKROOM_PROJ, "scenes", "S_Breakroom_AiToonShaded_v002_CONVERGED_20261209.mb")
STAGE_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
PROOFS_DIR = os.path.join(STAGE_ROOT, "overnight_readiness", "proofs")


def norm(p):
    return (p or "").replace("\\", "/")


def safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default


def remove_local_default_denoiser():
    removed = []
    for d in cmds.ls(type="aiImagerDenoiserOidn", long=True) or []:
        short = d.split("|")[-1].split(":")[-1]
        if "defaultArnoldDenoiser" in short:
            try:
                if not cmds.referenceQuery(d, isNodeReferenced=True):
                    cmds.delete(d)
                    removed.append(d)
            except Exception:
                pass
    return removed


def mode_interactive_960():
    out_dir = os.path.join(PROOFS_DIR, "interactive_960")
    os.makedirs(out_dir, exist_ok=True)
    cmds.workspace(norm(BREAKROOM_PROJ), openWorkspace=True)
    cmds.file(norm(BREAKROOM_SCENE), open=True, force=True, ignoreVersion=True)
    cmds.workspace(fileRule=["images", norm(out_dir)])

    removed = remove_local_default_denoiser()
    import maya.app.renderSetup.model.renderSetup as rs_mod
    rs = rs_mod.instance()
    layer = rs.getRenderLayer("Film304_Beauty")
    rs.switchToLayer(layer)

    cmds.setAttr("defaultResolution.width", 960)
    cmds.setAttr("defaultResolution.height", 540)
    cmds.setAttr("defaultResolution.deviceAspectRatio", 960.0 / 540.0)
    cmds.setAttr("defaultArnoldRenderOptions.renderDevice", 0)
    cmds.setAttr("defaultRenderGlobals.imageFilePrefix", "interactive_f001", type="string")
    cmds.setAttr("defaultRenderGlobals.startFrame", 1)
    cmds.setAttr("defaultRenderGlobals.endFrame", 1)
    cmds.currentTime(1, edit=True)

    cam = "CAM_BR_EspressoCounterShape"
    for cs in cmds.ls(type="camera", long=True) or []:
        short = cs.split("|")[-1].split(":")[-1]
        safe(lambda c=cs, s=short: cmds.setAttr(c + ".renderable", 1 if s == cam else 0))

    t0 = time.time()
    cmds.arnoldRender(cam=cam)
    dt = round(time.time() - t0, 3)

    found = []
    for r, _, fs in os.walk(out_dir):
        for fn in sorted(fs):
            if fn.lower().endswith(".exr"):
                fp = os.path.join(r, fn)
                found.append({"path": norm(fp), "size_bytes": os.path.getsize(fp), "mtime": os.path.getmtime(fp)})
    found.sort(key=lambda x: x["mtime"], reverse=True)
    res = {
        "elapsed_sec": dt,
        "removed_local_denoiser": removed,
        "filter_translator": safe(lambda: cmds.getAttr("defaultArnoldFilter.aiTranslator")),
        "filter_width": safe(lambda: cmds.getAttr("defaultArnoldFilter.width")),
        "exrs": found,
    }
    with open(os.path.join(PROOFS_DIR, "interactive_960_result.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)
    print("INTERACTIVE_960_DONE", json.dumps(res), flush=True)


def mode_mute_bifrost():
    cmds.workspace(norm(BREAKROOM_PROJ), openWorkspace=True)
    cmds.file(norm(BREAKROOM_SCENE), open=True, force=True, ignoreVersion=True)
    muted = []
    targets = [
        ("|GRP_Bifrost_FX", [("visibility", 0), ("lodVisibility", 0)]),
        ("|GRP_Bifrost_FX|BIF_DustMotes", [("visibility", 0)]),
        ("|GRP_Bifrost_FX|BIF_DustMotes|BIF_DustMotesShape", [("visibility", 0), ("primaryVisibility", 0)]),
        ("|GRP_Bifrost_FX|BIF_DustSource_Geo", [("visibility", 0)]),
        ("|GRP_Bifrost_FX|BIF_DustSource_Geo|BIF_DustSource_GeoShape", [("visibility", 0), ("primaryVisibility", 0)]),
    ]
    for node, attrs in targets:
        if cmds.objExists(node):
            item = {"node": node, "attrs": {}}
            for a, v in attrs:
                plug = f"{node}.{a}"
                if cmds.objExists(plug):
                    try:
                        cmds.setAttr(plug, v)
                        item["attrs"][a] = v
                    except Exception as exc:
                        item["attrs"][a] = str(exc)
            muted.append(item)
    removed = remove_local_default_denoiser()
    out_mb = os.path.join(PROOFS_DIR, "breakroom_bifrost_muted.mb")
    cmds.file(rename=norm(out_mb))
    cmds.file(save=True, type="mayaBinary", force=True)

    # Frosted glass / window transparency audit while scene is open
    glass_meshes = []
    for m in cmds.ls(type="mesh", long=True) or []:
        ml = m.lower()
        if any(k in ml for k in ("glass", "window", "frost", "pane", "door")):
            opaque = safe(lambda n=m: cmds.getAttr(n + ".aiOpaque"))
            glass_meshes.append({"mesh": m, "aiOpaque": opaque})

    glass_shaders = []
    for typ in ("aiToon", "aiStandardSurface", "standardSurface", "openPBRSurface"):
        for sh in cmds.ls(type=typ) or []:
            sl = sh.lower()
            tr = safe(lambda s=sh: cmds.getAttr(s + ".transmission"), 0.0)
            tr_w = safe(lambda s=sh: cmds.getAttr(s + ".transmissionWeight"), 0.0)
            tr_r = safe(lambda s=sh: cmds.getAttr(s + ".transmissionRoughness"), None)
            op = safe(lambda s=sh: cmds.getAttr(s + ".opacity"))
            is_non_opaque = isinstance(op, (list, tuple)) and op and isinstance(op[0], (list, tuple)) and min(op[0]) < 0.999
            if any(k in sl for k in ("glass", "window", "frost")) or (tr and tr > 0) or (tr_w and tr_w > 0) or is_non_opaque:
                glass_shaders.append({
                    "shader": sh,
                    "type": typ,
                    "transmission": tr,
                    "transmissionWeight": tr_w,
                    "transmissionRoughness": tr_r,
                    "opacity": op,
                })

    cams = []
    for cs in cmds.ls(type="camera", long=True) or []:
        short = cs.split("|")[-1].split(":")[-1]
        if short not in {"perspShape", "frontShape", "sideShape", "topShape", "bottomShape"}:
            cams.append(short)

    info = {
        "saved_muted_scene": norm(out_mb),
        "muted_nodes": muted,
        "removed_local_denoiser": removed,
        "transmission_samples": safe(lambda: cmds.getAttr("defaultArnoldRenderOptions.GITransmissionSamples")),
        "transmission_depth": safe(lambda: cmds.getAttr("defaultArnoldRenderOptions.GITransmissionDepth")),
        "glass_meshes_count": len(glass_meshes),
        "glass_meshes": glass_meshes[:40],
        "glass_shaders": glass_shaders,
        "cameras": sorted(cams),
    }
    with open(os.path.join(PROOFS_DIR, "bifrost_mute_and_glass_audit.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2)
    print("MUTE_AND_GLASS_DONE", json.dumps({"muted": len(muted), "glass_meshes": len(glass_meshes), "glass_shaders": len(glass_shaders)}), flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", required=True, choices=["interactive_960", "mute_bifrost"])
    args = p.parse_args()
    if args.mode == "interactive_960":
        mode_interactive_960()
    elif args.mode == "mute_bifrost":
        mode_mute_bifrost()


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
