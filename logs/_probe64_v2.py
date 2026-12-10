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
ai.addAOV("Z", aovType="float")
nn = ai.addAOV("N", aovType="vector")
# check crypto via aovShader="cryptomatte"
nc = ai.addAOV("crypto_object", aovShader="cryptomatte")
fc = cmds.createNode("aiAOVFilter", name="filter_crypto")
cmds.setAttr(fc + ".aiTranslator", "cryptomatte", type="string")
cmds.connectAttr(fc + ".message", nc.node + ".outputs[0].filter", force=True)
for c in cmds.ls(type="cryptomatte") or []:
    cmds.setAttr(c + ".cryptomatteDepth", 6)
    cmds.setAttr(c + ".sidecarManifests", 0)
    cmds.setAttr(c + ".previewInExr", 0)

out_dir = r"X:/Farm_Staging/smoke_test/aov_contract_test/_probe64_v2"
os.makedirs(out_dir, exist_ok=True)
cmds.workspace(fileRule=["images", out_dir])
cmds.setAttr("defaultRenderGlobals.imageFilePrefix", "probe64_v2", type="string")
cmds.setAttr("defaultRenderGlobals.animation", 1)
cmds.setAttr("defaultRenderGlobals.putFrameBeforeExt", 1)
cmds.setAttr("defaultRenderGlobals.periodInExt", 1)
cmds.setAttr("defaultRenderGlobals.extensionPadding", 4)
cmds.setAttr("defaultRenderGlobals.startFrame", 1)
cmds.setAttr("defaultRenderGlobals.endFrame", 1)
cmds.arnoldExportAss(f=out_dir + "/test_v2.ass", cam="perspShape")
cmds.arnoldRender(cam="perspShape")
sys.stdout.flush(); os._exit(0)