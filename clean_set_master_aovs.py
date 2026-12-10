"""Disable bloat aiAOV nodes and enforce RGBA Beauty+Alpha + ignoreDisplacement=1 + autoTx=0
on the converged Set Masters inside X:/Farm_Staging/converged/scenes/Refrences/.
"""
import json
import os
import sys
import time
import traceback

os.environ.setdefault("ARNOLD_DEFAULT_DENOISER", "0")

import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds

STAGE_ROOT = os.path.dirname(os.path.abspath(__file__))
CONVERGED = os.path.join(STAGE_ROOT, "converged")
MASTERS = [
    os.path.join(CONVERGED, "scenes", "Refrences", "S_OfficeScene01_AiToonShaded.mb"),
    os.path.join(CONVERGED, "scenes", "Refrences", "S_Breakroom_AiToonShaded_v002_20261203.mb"),
]
OUT_JSON = os.path.join(STAGE_ROOT, "logs", "set_master_aov_cleanup.json")


def safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default


def main():
    cmds.loadPlugin("mtoa", quiet=True)
    import mtoa.core as core
    core.createOptions()

    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "masters": [],
    }

    for path in MASTERS:
        cmds.file(new=True, force=True)
        cmds.workspace(CONVERGED.replace("\\", "/"), openWorkspace=True)
        cmds.file(path.replace("\\", "/"), open=True, force=True, ignoreVersion=True, loadReferenceDepth="none")

        opts = "defaultArnoldRenderOptions"
        aovs = cmds.ls(type="aiAOV", long=True) or []
        disabled = []
        already_off = []
        for aov in aovs:
            short = aov.split("|")[-1]
            was_enabled = safe(lambda a=aov: bool(cmds.getAttr(a + ".enabled")), None)
            if was_enabled:
                safe(lambda a=aov: cmds.setAttr(a + ".enabled", 0))
                disabled.append(short)
            else:
                already_off.append(short)

        for aname, val in (("aovMode", 1), ("ignoreDisplacement", 1), ("autoTx", 0)):
            if cmds.objExists(opts + "." + aname):
                safe(lambda n=aname, v=val: cmds.setAttr(opts + "." + n, v))

        cmds.file(save=True, force=True)
        entry = {
            "path": os.path.relpath(path, CONVERGED).replace("\\", "/"),
            "size_mb": round(os.path.getsize(path) / 1048576.0, 2),
            "total_aovs": len(aovs),
            "disabled_now": disabled,
            "already_disabled": already_off,
            "aovMode": safe(lambda: cmds.getAttr(opts + ".aovMode")),
            "ignoreDisplacement": safe(lambda: cmds.getAttr(opts + ".ignoreDisplacement")),
            "autoTx": safe(lambda: cmds.getAttr(opts + ".autoTx")),
        }
        report["masters"].append(entry)
        print("CLEANED_MASTER", json.dumps(entry), flush=True)

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print("SET_MASTER_AOV_CLEANUP_DONE", OUT_JSON, flush=True)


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
