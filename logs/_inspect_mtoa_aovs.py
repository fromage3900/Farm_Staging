import os, json
os.environ["ARNOLD_DEFAULT_DENOISER"] = "0"
import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds
cmds.loadPlugin("mtoa", quiet=True)
import mtoa.core as core
import mtoa.aovs as aovs
core.createOptions()

print("=== defaultArnoldDriver attrs ===")
for a in ("aiTranslator","halfPrecision","mergeAOVs","exrCompression","preserveLayerName","outputMode","autocrop","append","tiled"):
    if cmds.objExists("defaultArnoldDriver." + a):
        print(" ", a, "=", cmds.getAttr("defaultArnoldDriver." + a), "type=", cmds.getAttr("defaultArnoldDriver." + a, type=True))

print("=== defaultArnoldRenderOptions AOV attrs ===")
for a in ("aovMode","outputVarianceAOVs","ignoreDisplacement","autoTx","renderDevice"):
    if cmds.objExists("defaultArnoldRenderOptions." + a):
        print(" ", a, "=", cmds.getAttr("defaultArnoldRenderOptions." + a))

print("=== Create test AOVs via mtoa.aovs.AOVInterface() ===")
ai = aovs.AOVInterface()
for name in ("RGBA", "Z", "N", "crypto_object"):
    node = ai.addAOV(name)
    print("  added", name, "-> node=", node.node, "type=", cmds.getAttr(node.node + ".type"), "enabled=", cmds.getAttr(node.node + ".enabled"), "denoise=", cmds.getAttr(node.node + ".denoise") if cmds.objExists(node.node + ".denoise") else "N/A")
    print("   attrs:", [x for x in cmds.listAttr(node.node) or [] if any(k in x.lower() for k in ("type","prec","half","float","denois","filter","driver","out","pref","name","enab","data","layer"))])
    print("   conns:", cmds.listConnections(node.node, plugs=True, connections=True))

print("=== cryptomatte node check ===")
for c in cmds.ls(type="cryptomatte") or []:
    print("  cryptomatte node:", c, [(a, cmds.getAttr(c + "." + a)) for a in ("manifest","sidecarManifest","cryptoObject","depth","aovDepth") if cmds.objExists(c + "." + a)])
    print("   all attrs:", [x for x in cmds.listAttr(c) or [] if not x.startswith(("message","caching","frozen","isHistorically","nodeState","binMembership"))])

print("=== aiImagerDenoiserOidn attrs ===")
d = cmds.createNode("aiImagerDenoiserOidn")
print(" ", [(a, cmds.getAttr(d + "." + a)) for a in cmds.listAttr(d) or [] if any(k in a.lower() for k in ("layer","select","aov","albedo","normal","enable","clamp","out"))])

print("=== aiAOVFilter translator enums ===")
f = cmds.createNode("aiAOVFilter")
print("  filter attrs:", [a for a in cmds.listAttr(f) or [] if any(k in a.lower() for k in ("trans","width","type"))])
import sys; sys.stdout.flush(); os._exit(0)