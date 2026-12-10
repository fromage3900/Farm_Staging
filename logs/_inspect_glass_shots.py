import os, sys
os.environ["ARNOLD_DEFAULT_DENOISER"] = "0"
import maya.standalone; maya.standalone.initialize(name="python")
import maya.cmds as cmds
cmds.loadPlugin("mtoa", quiet=True)
CONVERGED = r"X:/Farm_Staging/converged"
SHOTS = [
    ("C_Scene41_PMB.mb", "scenes/Spline animation/C_Scene41_PMB.mb"),
    ("S_Scene43_YJJ.mb", "scenes/Spline animation/S_Scene43_YJJ.mb"),
    ("S_Sceen47_OSC.mb", "scenes/Spline animation/S_Sceen47_OSC.mb"),
]
for label, rel in SHOTS:
    cmds.file(new=True, force=True)
    cmds.workspace(CONVERGED, openWorkspace=True)
    cmds.file(CONVERGED + "/" + rel, open=True, force=True, ignoreVersion=True, loadReferenceDepth="none")
    print(f"=== {label} ===")
    print("  playback:", cmds.playbackOptions(q=True, minTime=True), "..", cmds.playbackOptions(q=True, maxTime=True))
    for rf in cmds.ls(type="reference") or []:
        try: fn = cmds.referenceQuery(rf, filename=True, withoutCopyNumber=True)
        except Exception: fn = "?"
        print("  ref:", rf, "->", fn)
    for cs in cmds.ls(type="camera", long=True) or []:
        short = cs.split("|")[-1]
        if short in ("perspShape","frontShape","sideShape","topShape","bottomShape"): continue
        print("  cam:", cs, "rnd=", cmds.getAttr(cs + ".renderable"))
    # check local shaders/meshes mentioning glass/door/frost/trans
    mats = [m for m in (cmds.ls(materials=True) or []) if any(k in m.lower() for k in ("glass","frost","door","window"))]
    meshes = [m for m in (cmds.ls(type="mesh") or []) if any(k in m.lower() for k in ("glass","frost","door","window"))]
    print("  local_glass_mats:", mats[:10], "local_glass_meshes:", meshes[:10])
sys.stdout.flush(); os._exit(0)