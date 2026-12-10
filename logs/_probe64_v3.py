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
# Test A: single halfPrecision=1 driver, plus float driver for Z + crypto_object
nz = ai.addAOV("Z", aovType="float")
nn = ai.addAOV("N", aovType="vector")
nc = ai.addAOV("crypto_object", aovShader="cryptomatte")
for c in cmds.ls(type="cryptomatte") or []:
    cmds.setAttr(c + ".cryptomatteDepth", 6)
    cmds.setAttr(c + ".sidecarManifests", 0)
    cmds.setAttr(c + ".previewInExr", 0)
    cmds.setAttr(c + ".aovCryptoObject", "crypto_object", type="string")

# Also create float driver test in _probe64_v3b
out_dir = r"X:/Farm_Staging/smoke_test/aov_contract_test/_probe64_v3"
os.makedirs(out_dir, exist_ok=True)
cmds.workspace(fileRule=["images", out_dir])
cmds.setAttr("defaultRenderGlobals.imageFilePrefix", "probe64_v3a", type="string")
cmds.setAttr("defaultRenderGlobals.animation", 1)
cmds.setAttr("defaultRenderGlobals.putFrameBeforeExt", 1)
cmds.setAttr("defaultRenderGlobals.periodInExt", 1)
cmds.setAttr("defaultRenderGlobals.extensionPadding", 4)
cmds.setAttr("defaultRenderGlobals.startFrame", 1)
cmds.setAttr("defaultRenderGlobals.endFrame", 1)
cmds.arnoldExportAss(f=out_dir + "/v3a.ass", cam="perspShape")
cmds.arnoldRender(cam="perspShape")

# Test B: second driver with halfPrecision=0, mergeAOVs=1 on Z & crypto_object (using same filename/prefix)
drv_f = cmds.createNode("aiAOVDriver", name="floatExrDriver")
cmds.setAttr(drv_f + ".aiTranslator", "exr", type="string")
cmds.setAttr(drv_f + ".halfPrecision", 0)
cmds.setAttr(drv_f + ".mergeAOVs", 1)
cmds.setAttr(drv_f + ".exrCompression", 2)
cmds.setAttr(drv_f + ".preserveLayerName", 0)
cmds.connectAttr(drv_f + ".message", nz.node + ".outputs[0].driver", force=True)
cmds.connectAttr(drv_f + ".message", nc.node + ".outputs[0].driver", force=True)
cmds.setAttr("defaultRenderGlobals.imageFilePrefix", "probe64_v3b", type="string")
cmds.arnoldExportAss(f=out_dir + "/v3b.ass", cam="perspShape")
cmds.arnoldRender(cam="perspShape")

sys.stdout.flush(); os._exit(0)