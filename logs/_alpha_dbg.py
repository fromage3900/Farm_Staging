import os, sys, subprocess
os.environ["ARNOLD_DEFAULT_DENOISER"] = "0"
import maya.standalone; maya.standalone.initialize(name="python")
import maya.cmds as cmds
cmds.loadPlugin("mtoa", quiet=True)
import mtoa.core as core; core.createOptions()
cmds.polySphere()
cmds.directionalLight()
cmds.setAttr("defaultResolution.width", 64); cmds.setAttr("defaultResolution.height", 64)
opts = "defaultArnoldRenderOptions"
cmds.setAttr(opts + ".AASamples", 2)
cmds.setAttr("defaultArnoldDriver.aiTranslator", "exr", type="string")
cmds.setAttr("defaultArnoldDriver.halfPrecision", 1)
cmds.setAttr("defaultArnoldDriver.exrCompression", 2)
cmds.setAttr("defaultArnoldFilter.aiTranslator", "contour", type="string")
cmds.setAttr("defaultArnoldFilter.width", 1.65)
out_dir = r"X:/Farm_Staging/smoke_test/motion_proof/_alpha_dbg"
os.makedirs(out_dir, exist_ok=True)
cmds.workspace(fileRule=["images", out_dir])

# 1. standard_surface + contour_filter (no OIDN)
cmds.setAttr("defaultRenderGlobals.imageFilePrefix", "std_contour_no_oidn", type="string")
cmds.arnoldRender(cam="perspShape")

# 2. aiToon + contour_filter (no OIDN)
sh = cmds.shadingNode("aiToon", asShader=True)
sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True)
cmds.connectAttr(sh + ".outColor", sg + ".surfaceShader", f=True)
cmds.sets("pSphere1", e=True, forceElement=sg)
cmds.setAttr("defaultRenderGlobals.imageFilePrefix", "toon_contour_no_oidn", type="string")
cmds.arnoldRender(cam="perspShape")

# 3. aiToon + contour_filter + OIDN(layerSelection="RGBA")
den = cmds.createNode("aiImagerDenoiserOidn")
cmds.setAttr(den + ".layerSelection", "RGBA", type="string")
cmds.connectAttr(den + ".message", opts + ".imagers[0]", force=True)
cmds.setAttr("defaultRenderGlobals.imageFilePrefix", "toon_contour_oidn", type="string")
cmds.arnoldRender(cam="perspShape")

# 4. aiToon + gaussian_filter + OIDN(layerSelection="RGBA")
cmds.setAttr("defaultArnoldFilter.aiTranslator", "gaussian", type="string")
cmds.setAttr("defaultRenderGlobals.imageFilePrefix", "toon_gauss_oidn", type="string")
cmds.arnoldRender(cam="perspShape")
sys.stdout.flush(); os._exit(0)