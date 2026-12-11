import json, sys
import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds
cmds.loadPlugin("mtoa", quiet=True)
P = "X:/Farm_Staging/converged"
cmds.workspace(P, openWorkspace=True)
shots = {s["shot_id"]: s for s in json.load(open(P + "/pipeline/stamped_shots_summary.json"))["shots"]}
def snap():
    d = {}
    for t in cmds.ls(type="transform", long=True):
        try:
            d[t] = ([round(x, 3) for x in cmds.xform(t, q=True, ws=True, matrix=True)], bool(cmds.getAttr(t + ".visibility")))
        except Exception:
            pass
    for l in cmds.ls(type=("directionalLight", "areaLight", "spotLight", "pointLight", "aiAreaLight", "aiSkyDomeLight", "aiMeshLight"), long=True):
        try:
            d[l] = ([round(cmds.getAttr(l + ".intensity"), 4)] + [round(x, 4) for x in cmds.getAttr(l + ".color")[0]] +
                    ([round(cmds.getAttr(l + ".aiExposure"), 4)] if cmds.attributeQuery("aiExposure", node=l, exists=True) else []), bool(cmds.getAttr(l + ".visibility")))
        except Exception:
            pass
    return d
def diff(a, b):
    return [k for k in a if k in b and a[k] != b[k]]
out = {}
for shot in sys.argv[1:]:
    s = shots[shot]
    cmds.file(P + "/" + s["lighting_file"], open=True, force=True, ignoreVersion=True, prompt=False)
    t0 = cmds.currentTime(q=True)
    A = snap()
    cmds.currentTime(s["start_frame"]); A2 = snap()
    cmds.currentTime(s["start_frame"] + 1); cmds.currentTime(s["start_frame"]); B = snap()
    cmds.currentTime(s["start_frame"] + s["step"]); C = snap()
    dab = diff(A2, B)
    out[shot] = {"saved_time": t0, "start": s["start_frame"], "evalMode": cmds.evaluationManager(q=True, mode=True),
                 "open_vs_setStart": len(diff(A, A2)), "open_examples": [[k.split("|")[-1], A[k][1], A2[k][1], [round(A[k][0][i] - A2[k][0][i], 2) for i in (12, 13, 14)] if len(A[k][0]) == 16 else [A[k][0], A2[k][0]]] for k in diff(A, A2)[:10]], "beforeJog_vs_afterJog": len(dab),
                 "examples": [[k.split("|")[-1], A2[k][1], B[k][1], [round(A2[k][0][i] - B[k][0][i], 2) for i in (12, 13, 14)] if len(A2[k][0]) == 16 else [A2[k][0], B[k][0]]] for k in dab[:14]],
                 "afterJog_vs_nextFrame": len(diff(B, C))}
    json.dump(out, open("X:/Farm_Staging/smoke_test/first_frame_check.json", "w"), indent=1)
    print("FFCHECK", shot, json.dumps(out[shot])[:1500], flush=True)
print("FFDONE")
