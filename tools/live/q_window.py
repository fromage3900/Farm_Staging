import maya.cmds as cmds, json
out = {}
for s in cmds.ls("S_Breakroom_ZMJ1:O_Window_ZMJ*", type="mesh", long=True, noIntermediate=True):
    out[s.split("|")[-1]] = {"faces": cmds.polyEvaluate(s, face=True), "shells": cmds.polyEvaluate(s, shell=True), "uvShells": cmds.polyEvaluate(s, uvShell=True),
                             "sgs": sorted(set(cmds.listConnections(s, type="shadingEngine") or [])), "opaque": cmds.getAttr(s + ".aiOpaque"),
                             "bbox": [round(x, 1) for x in cmds.exactWorldBoundingBox(s)], "parent": s.split("|")[-2]}
near = []
keys = ("blind", "window", "curtain", "glass", "shade", "valance", "frame", "sky")
for s in cmds.ls("S_Breakroom_ZMJ1:*", type="mesh", long=True, noIntermediate=True):
    name = s.split("|")[-1]
    if [k for k in keys if k in name.lower()]:
        near.append([name, sorted(set(cmds.listConnections(s, type="shadingEngine") or []))])
out["window-ish meshes"] = near
out["sky"] = [[x, cmds.nodeType(x)] for x in cmds.ls("S_Breakroom_ZMJ1:*nurbsCylinder*", "S_Breakroom_ZMJ1:*Sky*", "S_Breakroom_ZMJ1:*sky*")][:20]
lights = []
for l in cmds.ls(type=("aiSkyDomeLight", "aiAreaLight", "directionalLight", "areaLight", "spotLight", "pointLight", "aiMeshLight")):
    lights.append([l.split(":")[-1], cmds.nodeType(l), round(cmds.getAttr(l + ".intensity"), 2),
                   round(cmds.getAttr(l + ".aiExposure"), 2) if cmds.attributeQuery("aiExposure", node=l, exists=True) else None])
out["lights"] = lights
m = "S_Breakroom_ZMJ1:AIT_F304_M_BR_C_window"
out["window toon now"] = {a: cmds.getAttr(m + "." + a) for a in ("base", "transmission", "IOR", "specular", "emission")}
open("X:/Farm_Staging/smoke_test/postswap_1815/live_window.json", "w").write(json.dumps(out, indent=1))
