import maya.cmds as cmds, json
ns = "S_Breakroom_ZMJ1:"
out = {"toon": {a: cmds.getAttr(ns + "AIT_F304_M_BR_C_window." + a) for a in ("base", "transmission", "IOR")},
       "opaque": [cmds.getAttr(ns + s + ".aiOpaque") for s in ("O_Window_ZMJShape", "O_Window_ZMJ1Shape")]}
for sg, orig in (("M_BR_C_windowSG", "M_BR_C_window"),):
    cur = cmds.listConnections(ns + sg + ".surfaceShader", s=True, d=False, p=True)
    out[sg] = {"was": cur, "orig_exists": cmds.objExists(ns + orig)}
    cmds.connectAttr(ns + orig + ".outColor", ns + sg + ".surfaceShader", force=True)
    out[sg]["ai"] = cmds.listConnections(ns + sg + ".aiSurfaceShader", s=True, d=False, p=True)
open("X:/Farm_Staging/smoke_test/live/ab.json", "w").write(json.dumps(out, indent=1))
