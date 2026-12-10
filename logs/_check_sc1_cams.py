import os, sys
os.environ["ARNOLD_DEFAULT_DENOISER"] = "0"
import maya.standalone; maya.standalone.initialize(name="python")
import maya.cmds as cmds
cmds.file(r"X:/Farm_Staging/converged/scenes/Spline animation/S_Scene1_JCF.mb", open=True, force=True, ignoreVersion=True, loadReferenceDepth="none")
for cs in cmds.ls(type="camera", long=True) or []:
    par = (cmds.listRelatives(cs, parent=True, fullPath=True) or [""])[0]
    rnd = cmds.getAttr(cs + ".renderable")
    pos = cmds.xform(par, q=True, ws=True, t=True) if par else None
    keys = cmds.keyframe(par, q=True, keyframeCount=True) if par else 0
    print(f"CAM: {cs} | renderable={rnd} | keys={keys} | pos={pos}")
sys.stdout.flush(); os._exit(0)