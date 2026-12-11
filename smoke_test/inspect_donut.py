import json
import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds
cmds.loadPlugin("mtoa", quiet=True)
P = "X:/Farm_Staging/converged"
cmds.workspace(P, openWorkspace=True)
cmds.file(P + "/scenes/lighting/S_Scene54_YJJ.ma", open=True, force=True, ignoreVersion=True, prompt=False)
out = {}
for rn in cmds.ls(type="reference"):
    try:
        f = cmds.referenceQuery(rn, filename=True)
    except Exception:
        continue
    failed = cmds.referenceQuery(rn, editStrings=True, failedEdits=True, successfulEdits=False) or []
    good = cmds.referenceQuery(rn, editStrings=True, failedEdits=False, successfulEdits=True) or []
    out[rn] = {"file": f.split("/")[-1], "ok": len(good), "failed": len(failed), "failed_sample": [e[:200] for e in failed[:8]],
               "donut_edits": [e[:220] for e in good + failed if "onut" in e][:12]}
ns = "S_BreakRoom:"
for n in ("O_DonutBoxLid_KS", "O_DonutBoxBase_KS"):
    t = (cmds.ls(ns + n, long=True) or [None])[0]
    if t:
        shp = cmds.listRelatives(t, shapes=True, fullPath=True, noIntermediate=True)[0]
        sg = cmds.listConnections(shp, type="shadingEngine")[0]
        sh = cmds.listConnections(sg + ".surfaceShader", s=True, d=False)[0]
        out[n] = {"path": t, "ws_t": [round(x, 2) for x in cmds.xform(t, q=True, ws=True, t=True)], "ws_ro": [round(x, 1) for x in cmds.xform(t, q=True, ws=True, ro=True)],
                  "bbox": [round(x, 1) for x in cmds.exactWorldBoundingBox(t)], "vis": cmds.getAttr(t + ".visibility"), "shader": [sh, cmds.nodeType(sh)],
                  "anim": bool(cmds.listConnections(t, type="animCurve")), "opaque": cmds.getAttr(shp + ".aiOpaque")}
orig = ns + "M_DounutBox_KMP"
if cmds.objExists(orig):
    out["orig_shader"] = {"type": cmds.nodeType(orig), "opacity": cmds.getAttr(orig + ".opacity"), "opacity_src": cmds.listConnections(orig + ".opacity", s=True, d=False, p=True),
                          "transmission": cmds.getAttr(orig + ".transmission"), "baseColor_src": cmds.listConnections(orig + ".baseColor", s=True, d=False, p=True)}
json.dump(out, open("X:/Farm_Staging/smoke_test/inspect_donut.json", "w"), indent=1)
print("DONUTDONE")
