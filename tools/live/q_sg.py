import maya.cmds as cmds, json
ns = "S_Breakroom_ZMJ1:"
out = {}
for sg in ("M_BR_C_windowSG", "standardSurface6SG", "SG_BR_SkyBackdrop", "M_BR_C_cabinetSG1", "MAT_V2_BR_BrushedSteelSG"):
    n = ns + sg
    if not cmds.objExists(n):
        out[sg] = "missing"; continue
    out[sg] = {"surfaceShader": cmds.listConnections(n + ".surfaceShader", s=True, d=False, p=True),
               "aiSurfaceShader": cmds.listConnections(n + ".aiSurfaceShader", s=True, d=False, p=True),
               "members": len(cmds.sets(n, q=True) or [])}
for t in ("AIT_F304_M_BR_C_window", "AIT_F304_M_Sky_KMP", "AIT_F304_M_BR_C_cabinet"):
    out[t] = cmds.listConnections(ns + t + ".outColor", s=False, d=True, p=True)
rn = cmds.referenceQuery(ns + "M_BR_C_windowSG", referenceNode=True)
ed = cmds.referenceQuery(rn, editStrings=True, successfulEdits=True, failedEdits=True) or []
out["ref"] = rn
out["edits_total"] = len(ed)
out["edits_window_sky"] = [e[:220] for e in ed if "M_BR_C_window" in e or "Sky" in e or "O_Window" in e]
open("X:/Farm_Staging/smoke_test/live/q_sg.json", "w").write(json.dumps(out, indent=1))
