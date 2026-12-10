"""One-click toggle to switch scenes/lighting/*.ma between CPU+OIDN (farm default) and GPU+OptiX (local RTX 4070 SUPER).

Usage:
  mayapy.exe pipeline/switch_to_gpu.py --mode gpu
  mayapy.exe pipeline/switch_to_gpu.py --mode cpu
"""
import argparse
import glob
import os
import sys
import traceback

os.environ.setdefault("ARNOLD_DEFAULT_DENOISER", "0")

import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds

PIPELINE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(PIPELINE_DIR)
LIGHTING_DIR = os.path.join(PROJECT_ROOT, "scenes", "lighting")


def safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default


def apply_mode_to_scene(scene_path, mode):
    cmds.file(new=True, force=True)
    cmds.workspace(PROJECT_ROOT.replace("\\", "/"), openWorkspace=True)
    cmds.loadPlugin("mtoa", quiet=True)
    cmds.file(scene_path.replace("\\", "/"), open=True, force=True, ignoreVersion=True, loadReferenceDepth="none")

    opts = "defaultArnoldRenderOptions"
    for d in cmds.ls(type=("aiImagerDenoiserOidn", "aiImagerDenoiserOptix"), long=True) or []:
        if not safe(lambda n=d: cmds.referenceQuery(n, isNodeReferenced=True), False):
            safe(lambda n=d: cmds.delete(n))

    existing = cmds.listConnections(opts + ".imagers", source=True, destination=False, plugs=True) or []
    for idx, src in enumerate(existing):
        safe(lambda p=src, i=idx: cmds.disconnectAttr(p, f"{opts}.imagers[{i}]"))

    if mode == "gpu":
        cmds.setAttr(opts + ".renderDevice", 1)
        if cmds.objExists(opts + ".gpuDeviceSelection"):
            safe(lambda: cmds.setAttr(opts + ".gpuDeviceSelection", 0))
        den = cmds.createNode("aiImagerDenoiserOptix", name="film304_denoiser_optix")
        cmds.setAttr(den + ".layerSelection", "RGBA", type="string")
    else:
        cmds.setAttr(opts + ".renderDevice", 0)
        den = cmds.createNode("aiImagerDenoiserOidn", name="film304_denoiser_oidn")
        cmds.setAttr(den + ".layerSelection", "RGBA", type="string")
    cmds.setAttr(opts + ".aovMode", 1)
    if cmds.objExists(opts + ".outputVarianceAOVs"):
        cmds.setAttr(opts + ".outputVarianceAOVs", 0)
    cmds.setAttr("defaultArnoldDriver.mergeAOVs", 1)
    cmds.connectAttr(den + ".message", opts + ".imagers[0]", force=True)
    cmds.file(save=True, type="mayaAscii", force=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", default="gpu", choices=["gpu", "cpu"])
    p.add_argument("--pattern", default="*.ma")
    args = p.parse_args()

    scenes = sorted(glob.glob(os.path.join(LIGHTING_DIR, args.pattern)))
    print(f"SWITCH_TO_{args.mode.upper()} scenes={len(scenes)} root={PROJECT_ROOT}", flush=True)
    for sc in scenes:
        apply_mode_to_scene(sc, args.mode)
        print("  UPDATED:", os.path.basename(sc), flush=True)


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
