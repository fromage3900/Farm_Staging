import os, sys, subprocess
os.environ["ARNOLD_DEFAULT_DENOISER"] = "0"
import maya.standalone; maya.standalone.initialize(name="python")
import maya.cmds as cmds
cmds.loadPlugin("mtoa", quiet=True)
import mtoa.core as core; core.createOptions()
import mtoa.aovs as aovs
cmds.polySphere()
cmds.directionalLight()
cmds.setAttr("defaultResolution.width", 64)
cmds.setAttr("defaultResolution.height", 64)
opts = "defaultArnoldRenderOptions"
cmds.setAttr(opts + ".aovMode", 1)
cmds.setAttr(opts + ".outputVarianceAOVs", 0)
cmds.setAttr(opts + ".AASamples", 1)
cmds.setAttr("defaultArnoldDriver.aiTranslator", "exr", type="string")
cmds.setAttr("defaultArnoldDriver.halfPrecision", 1)
cmds.setAttr("defaultArnoldDriver.mergeAOVs", 1)
cmds.setAttr("defaultArnoldDriver.exrCompression", 2)
cmds.setAttr("defaultArnoldFilter.aiTranslator", "contour", type="string")
cmds.setAttr("defaultArnoldFilter.width", 1.65)
den = cmds.createNode("aiImagerDenoiserOidn", name="test_oidn")
cmds.setAttr(den + ".layerSelection", "RGBA", type="string")
cmds.connectAttr(den + ".message", opts + ".imagers[0]", force=True)

ai = aovs.AOVInterface()
# Z -> float, closest
nz = ai.addAOV("Z", aovType="float")
fz = cmds.createNode("aiAOVFilter", name="filter_closest_Z")
cmds.setAttr(fz + ".aiTranslator", "closest", type="string")
cmds.connectAttr(fz + ".message", nz.node + ".outputs[0].filter", force=True)

# N -> vector, closest
nn = ai.addAOV("N", aovType="vector")
fn = cmds.createNode("aiAOVFilter", name="filter_closest_N")
cmds.setAttr(fn + ".aiTranslator", "closest", type="string")
cmds.connectAttr(fn + ".message", nn.node + ".outputs[0].filter", force=True)

# crypto_object
cnode = cmds.createNode("cryptomatte", name="film304_cryptomatte")
cmds.setAttr(cnode + ".cryptomatteDepth", 6)
cmds.setAttr(cnode + ".sidecarManifests", 0)
cmds.setAttr(cnode + ".previewInExr", 0)
cmds.setAttr(cnode + ".aovCryptoObject", "crypto_object", type="string")
cmds.setAttr(cnode + ".aovCryptoAsset", "", type="string")
cmds.setAttr(cnode + ".aovCryptoMaterial", "", type="string")
cmds.connectAttr(cnode + ".message", opts + ".aovShaders[0]", force=True)
nc = ai.addAOV("crypto_object", aovType="rgb")
fc = cmds.createNode("aiAOVFilter", name="filter_crypto")
cmds.setAttr(fc + ".aiTranslator", "cryptomatte", type="string")
cmds.connectAttr(fc + ".message", nc.node + ".outputs[0].filter", force=True)

out_dir = r"X:/Farm_Staging/smoke_test/aov_contract_test/_probe64"
os.makedirs(out_dir, exist_ok=True)
cmds.workspace(fileRule=["images", out_dir])
cmds.setAttr("defaultRenderGlobals.imageFilePrefix", "probe64", type="string")
cmds.setAttr("defaultRenderGlobals.animation", 1)
cmds.setAttr("defaultRenderGlobals.putFrameBeforeExt", 1)
cmds.setAttr("defaultRenderGlobals.periodInExt", 1)
cmds.setAttr("defaultRenderGlobals.extensionPadding", 4)
cmds.setAttr("defaultRenderGlobals.startFrame", 1)
cmds.setAttr("defaultRenderGlobals.endFrame", 1)
cmds.arnoldRender(cam="perspShape")
sys.stdout.flush(); os._exit(0)