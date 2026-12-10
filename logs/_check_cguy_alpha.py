import os, sys
os.environ["ARNOLD_DEFAULT_DENOISER"] = "0"
import maya.standalone; maya.standalone.initialize(name="python")
import maya.cmds as cmds
cmds.loadPlugin("mtoa", quiet=True)
cmds.file(r"X:/Farm_Staging/converged/scenes/Refrences/C_Guy.mb", open=True, force=True, ignoreVersion=True, loadReferenceDepth="none")
for st in ("aiToon", "aiStandardSurface", "lambert", "blinn"):
    nodes = cmds.ls(type=st) or []
    print(f"type={st}: count={len(nodes)} sample={nodes[:6]}")
    for n in nodes[:4]:
        for attr in ("opacity","baseColor","emission","transmission","contourFilterWidth"):
            if cmds.objExists(n + "." + attr):
                try: print(" ", n, attr, "=", cmds.getAttr(n + "." + attr), "conns=", cmds.listConnections(n + "." + attr, s=True, d=False))
                except Exception: pass
for m in (cmds.ls(type="mesh") or [])[:5]:
    for attr in ("aiOpaque","primaryVisibility"):
        if cmds.objExists(m + "." + attr):
            print("  mesh", m, attr, "=", cmds.getAttr(m + "." + attr))
sys.stdout.flush(); os._exit(0)