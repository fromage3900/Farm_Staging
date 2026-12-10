"""Portable Arnold GPU + Fast Toon Smoke Verification Script.

Usage:
  mayapy.exe pipeline/verify_arnold_gpu.py [scene_rel_path] [out_dir]
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import traceback

os.environ.setdefault("ARNOLD_DEFAULT_DENOISER", "0")

import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds

PIPELINE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(PIPELINE_DIR)


def norm(p):
    return (p or "").replace("\\", "/")


def safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default


def main():
    scene_rel = sys.argv[1] if len(sys.argv) > 1 else "scenes/lighting/S_Scene1_JCF.ma"
    out_dir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(tempfile.gettempdir(), "film304_gpu_verify")
    os.makedirs(out_dir, exist_ok=True)

    cmds.loadPlugin("mtoa", quiet=True)
    mtoa_ver = cmds.pluginInfo("mtoa", query=True, version=True)
    cmds.workspace(norm(PROJECT_ROOT), openWorkspace=True)
    abs_scene = scene_rel if os.path.isabs(scene_rel) else os.path.join(PROJECT_ROOT, scene_rel.replace("/", os.sep))
    cmds.file(norm(abs_scene), open=True, force=True, ignoreVersion=True)
    cmds.workspace(fileRule=["images", norm(out_dir)])

    opts = "defaultArnoldRenderOptions"
    for a, v in (
        ("renderDevice", 1),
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
    ):
        if cmds.objExists(opts + "." + a):
            cmds.setAttr(opts + "." + a, v)

    print(json.dumps({
        "project": norm(PROJECT_ROOT),
        "scene": norm(abs_scene),
        "mtoa_version": mtoa_ver,
        "aiToon_present": "aiToon" in (cmds.allNodeTypes() or []),
        "note": "GPU toon is direct lighting only - no GI bounce/reflections.",
    }), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        os._exit(1)
    os._exit(0)
