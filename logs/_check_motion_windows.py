import os, sys
os.environ["ARNOLD_DEFAULT_DENOISER"] = "0"
import maya.standalone; maya.standalone.initialize(name="python")
import maya.cmds as cmds
CONVERGED = r"X:/Farm_Staging/converged"
for sid, f_start, f_end in (("S_Scene1_JCF", 0, 180), ("SC012_Breakroom_AiToon_ShotReady", 1, 87)):
    cmds.file(new=True, force=True)
    cmds.workspace(CONVERGED, openWorkspace=True)
    cmds.file(f"{CONVERGED}/scenes/lighting/{sid}.ma", open=True, force=True, ignoreVersion=True)
    # Find keyed transforms/joints in scene
    crvs = cmds.ls(type=("animCurveTL","animCurveTA","animCurveTU")) or []
    print(f"=== {sid} | animCurves={len(crvs)} ===")
    # Sample a few keyed meshes/controls positions across frame steps
    samples = [f_start, f_start+10, f_start+20, f_start+40, min(f_end, f_start+60)]
    for ch_root in ("C_Guy:*Root*", "C_Guy:*Hips*", "C_Guy:*Head*", "C_Spider:*Root*", "C_Spider:*Main*", "camera1"):
        nodes = cmds.ls(ch_root, type="transform") or []
        if nodes:
            n = nodes[0]
            vals = []
            for fr in samples:
                cmds.currentTime(fr, e=True)
                vals.append((fr, [round(v, 2) for v in cmds.xform(n, q=True, ws=True, t=True)]))
            print("  node", n, "pos=", vals)
sys.stdout.flush(); os._exit(0)