"""Reconnect the team's original shaders on partially transparent materials (aiToon has no opacity; its transmission
goes dark at ray depth 3 and blocks light). Edits the live reference files in place; originals of the swap are in
converged/_pre_toon_swap_20261210."""
import json
import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds
cmds.loadPlugin("mtoa", quiet=True)
P = "X:/Farm_Staging/converged"
cmds.workspace(P, openWorkspace=True)
JOBS = {
    "S_Breakroom_AiToonShaded_v002_20261203.mb": [("M_BR_C_windowSG", "M_BR_C_window")],
    "S_OfficeScene01_AiToonShaded.mb": [("MS_CanonWindowGlassSG", "MS_CanonWindowGlass"), ("set41", "M_Cubical_KMP")],
    "Albert_Rig.ma": [("Ctrl_BlueViolet_Shader_SG", "Ctrl_BlueViolet_Shader"), ("blinn1SG", "blinn8"), ("blinn3_SG", "blinn3")],
}
out = {}
for f, pairs in JOBS.items():
    path = P + "/scenes/Refrences/" + f
    cmds.file(path, open=True, force=True, ignoreVersion=True, prompt=False)
    res = []
    for sg, orig in pairs:
        was = cmds.listConnections(sg + ".surfaceShader", s=True, d=False) or [None]
        assert cmds.objExists(orig) and cmds.objExists(sg), (f, sg, orig)
        if was[0] != orig:
            cmds.connectAttr(orig + ".outColor", sg + ".surfaceShader", force=True)
        now = cmds.listConnections(sg + ".surfaceShader", s=True, d=False)[0]
        res.append({"sg": sg, "was": was[0], "now": now, "type": cmds.nodeType(now), "members": len(cmds.sets(sg, q=True) or [])})
    cmds.file(save=True, force=True, type="mayaAscii" if f.endswith(".ma") else "mayaBinary")
    out[f] = res
    print("RESTORED", f, json.dumps(res), flush=True)
json.dump(out, open("X:/Farm_Staging/converged/_pre_toon_swap_20261210/restored_transparent.json", "w"), indent=1)
print("RESTOREDONE", flush=True)
