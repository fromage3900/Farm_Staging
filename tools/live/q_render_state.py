import maya.cmds as cmds, json
O = "defaultArnoldRenderOptions"
con = cmds.listConnections(O + ".imagers", s=True, d=False, p=True, c=True) or []
out = {"imagers": [[s, cmds.nodeType(s.split(".")[0])] for s in con[1::2]],
       "opts": {a: cmds.getAttr(O + "." + a) for a in ("renderDevice", "AASamples", "ignoreLights", "ignoreShadows", "ignoreAtmosphere", "ignoreImagers", "ignoreShaders", "ignoreTextures", "aovMode", "progressive_rendering", "enableAdaptiveSampling", "outputOverscan", "denoiseBeauty") if cmds.attributeQuery(a, node=O, exists=True)},
       "filter": cmds.getAttr("defaultArnoldFilter.aiTranslator"), "driver": cmds.getAttr("defaultArnoldDriver.aiTranslator"),
       "aovs": [[cmds.getAttr(n + ".name"), cmds.getAttr(n + ".enabled")] for n in cmds.ls(type="aiAOV")],
       "layers": [[l, cmds.getAttr(l + ".renderable")] for l in cmds.ls(type="renderLayer")],
       "cur_layer": cmds.editRenderLayerGlobals(q=True, currentRenderLayer=True),
       "lights_visible": [[l.split(":")[-1], cmds.getAttr(l + ".visibility")] for l in cmds.ls(type=("directionalLight", "areaLight", "spotLight", "aiSkyDomeLight", "aiAreaLight"))]}
open("X:/Farm_Staging/smoke_test/live/render_state.json", "w").write(json.dumps(out, indent=1))
