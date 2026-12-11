import json, sys
import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds
cmds.loadPlugin("mtoa", quiet=True)
P = "X:/Farm_Staging/converged"
cmds.workspace(P, openWorkspace=True)
f = sys.argv[1]
cmds.file(P + "/scenes/Refrences/" + f, open=True, force=True, ignoreVersion=True, prompt=False)
out = {"saved_time": cmds.currentTime(q=True), "playback": [cmds.playbackOptions(q=True, min=True), cmds.playbackOptions(q=True, max=True)], "curves": []}
for c in cmds.ls(type="animCurve") or []:
    dst = cmds.listConnections(c + ".output", s=False, d=True, p=True) or []
    times = cmds.keyframe(c, q=True, timeChange=True) or []
    vals = cmds.keyframe(c, q=True, valueChange=True) or []
    if not dst:
        continue
    out["curves"].append({"curve": c, "to": dst[0], "n": len(times), "t0": times[0] if times else None, "t1": times[-1] if times else None,
                          "v0": round(vals[0], 3) if vals else None, "v1": round(vals[-1], 3) if vals else None, "varies": bool(vals) and (max(vals) - min(vals) > 1e-4)})
out["expressions"] = cmds.ls(type="expression")
out["constraints"] = len(cmds.ls(type="constraint") or [])
json.dump(out, open("X:/Farm_Staging/smoke_test/set_anim_%s.json" % f.split(".")[0], "w"), indent=1)
print("SETANIMDONE")
