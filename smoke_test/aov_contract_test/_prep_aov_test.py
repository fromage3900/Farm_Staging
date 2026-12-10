import os, re, sys, traceback
os.environ["ARNOLD_DEFAULT_DENOISER"] = "0"
import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds

STAGE_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
CONVERGED = os.path.join(STAGE_ROOT, "converged")
SRC_SCENE = os.path.join(CONVERGED, "scenes", "Spline animation", "S_Scene1_JCF.mb")
DST_MA = os.path.join(STAGE_ROOT, "smoke_test", "aov_contract_test", "S_Scene1_JCF_aovtest.ma")

def safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default

def norm(p):
    return (p or "").replace("\\", "/")

cmds.loadPlugin("mtoa", quiet=True)
cmds.workspace(norm(CONVERGED), openWorkspace=True)
cmds.file(norm(SRC_SCENE), open=True, force=True, ignoreVersion=True, loadReferenceDepth="none")

for u in cmds.ls(type="unknown") or []:
    safe(lambda n=u: cmds.lockNode(n, lock=False))
    safe(lambda n=u: cmds.delete(n))
for up in cmds.unknownPlugin(query=True, list=True) or []:
    safe(lambda p=up: cmds.unknownPlugin(p, remove=True))

for ip in cmds.ls(type="imagePlane", long=True) or []:
    safe(lambda n=ip: cmds.setAttr(n + ".displayMode", 0))
    safe(lambda n=ip: cmds.setAttr(n + ".visibility", 0))
    for par in cmds.listRelatives(ip, parent=True, fullPath=True) or []:
        safe(lambda p=par: cmds.setAttr(p + ".visibility", 0))

cam = "|C_Scene2_JCF|C_Scene2_JCFShape"
for cs in cmds.ls(type="camera", long=True) or []:
    safe(lambda c=cs: cmds.setAttr(c + ".renderable", 1 if c == cam else 0))

import maya.app.renderSetup.model.renderSetup as renderSetup
rs = renderSetup.instance()
safe(lambda: rs.clearAll())
safe(lambda: rs.getDefaultRenderLayer().setRenderable(True))

cmds.setAttr("defaultRenderGlobals.currentRenderer", "arnold", type="string")
import mtoa.core as core
import mtoa.aovs as aovs
core.createOptions()
if not cmds.objExists("defaultArnoldFilter"):
    cmds.createNode("aiAOVFilter", name="defaultArnoldFilter")
if not cmds.objExists("defaultArnoldDriver"):
    cmds.createNode("aiAOVDriver", name="defaultArnoldDriver")

opts = "defaultArnoldRenderOptions"

# Disable all pre-existing aiAOVs (local + referenced) and disconnect local aovList/aovShaders
for aov in cmds.ls(type="aiAOV", long=True) or []:
    if cmds.objExists(aov + ".enabled"):
        safe(lambda a=aov: cmds.setAttr(a + ".enabled", 0))
    if not safe(lambda a=aov: cmds.referenceQuery(a, isNodeReferenced=True), False):
        safe(lambda a=aov: cmds.delete(a))

for plug_attr in ("aovList", "aovShaders"):
    conns = cmds.listConnections(opts + "." + plug_attr, source=True, destination=False, plugs=True, connections=True) or []
    for i in range(0, len(conns), 2):
        safe(lambda src=conns[i+1], dst=conns[i]: cmds.disconnectAttr(src, dst))

# Clean existing denoisers & imagers
for d in cmds.ls(type=("aiImagerDenoiserOidn", "aiImagerDenoiserOptix"), long=True) or []:
    if not safe(lambda n=d: cmds.referenceQuery(n, isNodeReferenced=True), False):
        safe(lambda n=d: cmds.delete(n))
existing_im = cmds.listConnections(opts + ".imagers", source=True, destination=False, plugs=True) or []
for idx, src in enumerate(existing_im):
    safe(lambda p=src, i=idx: cmds.disconnectAttr(p, f"{opts}.imagers[{i}]"))

# Arnold core options
for attr_name, val in (
    ("renderDevice", 0),
    ("aovMode", 1),
    ("outputVarianceAOVs", 0),
    ("ignoreDisplacement", 1),
    ("autoTx", 0),
    ("AASamples", 3),
    ("enableAdaptiveSampling", 1),
    ("AASamplesMax", 12),
    ("AAAdaptiveThreshold", 0.02),
    ("GIDiffuseSamples", 0),
    ("GISpecularSamples", 0),
    ("GITransmissionSamples", 0),
    ("GISssSamples", 0),
    ("GIVolumeSamples", 0),
    ("GIDiffuseDepth", 0),
    ("GISpecularDepth", 1),
    ("GITotalDepth", 2),
):
    if cmds.objExists(opts + "." + attr_name):
        cmds.setAttr(opts + "." + attr_name, val)

# Denoise RGBA beauty only via OIDN imager
den = cmds.createNode("aiImagerDenoiserOidn", name="film304_denoiser_oidn")
cmds.setAttr(den + ".layerSelection", "RGBA", type="string")
cmds.connectAttr(den + ".message", opts + ".imagers[0]", force=True)

# Beauty filter: contour 1.65
cmds.setAttr("defaultArnoldFilter.aiTranslator", "contour", type="string")
cmds.setAttr("defaultArnoldFilter.width", 1.65)

# Driver: single merged EXR, zips, ACEScg, halfPrecision=1
cmds.setAttr("defaultArnoldDriver.aiTranslator", "exr", type="string")
cmds.setAttr("defaultArnoldDriver.mergeAOVs", 1)
cmds.setAttr("defaultArnoldDriver.halfPrecision", 1)
cmds.setAttr("defaultArnoldDriver.exrCompression", 2)  # zips
cmds.setAttr("defaultArnoldDriver.preserveLayerName", 0)
if cmds.objExists("defaultArnoldDriver.colorManagement"):
    safe(lambda: cmds.setAttr("defaultArnoldDriver.colorManagement", 0))
if cmds.objExists("defaultArnoldDriver.outputMode"):
    safe(lambda: cmds.setAttr("defaultArnoldDriver.outputMode", 2))

# Create whitelisted AOVs: Z, N, crypto_object (NO denoise flags)
ai = aovs.AOVInterface()
z_aov = ai.addAOV("Z", aovType="float")
if cmds.objExists(z_aov.node + ".denoise"):
    cmds.setAttr(z_aov.node + ".denoise", 0)

n_aov = ai.addAOV("N", aovType="vector")
if cmds.objExists(n_aov.node + ".denoise"):
    cmds.setAttr(n_aov.node + ".denoise", 0)
# Explicitly ensure N uses closest_filter, not contour_filter
n_filt = cmds.createNode("aiAOVFilter", name="film304_N_closest_filter")
cmds.setAttr(n_filt + ".aiTranslator", "closest", type="string")
cmds.connectAttr(n_filt + ".message", n_aov.node + ".outputs[0].filter", force=True)

c_aov = ai.addAOV("crypto_object", aovShader="cryptomatte")
if cmds.objExists(c_aov.node + ".denoise"):
    cmds.setAttr(c_aov.node + ".denoise", 0)
c_filt = cmds.createNode("aiAOVFilter", name="film304_crypto_gaussian_filter")
cmds.setAttr(c_filt + ".aiTranslator", "gaussian", type="string")
cmds.setAttr(c_filt + ".width", 2.0)
cmds.connectAttr(c_filt + ".message", c_aov.node + ".outputs[0].filter", force=True)

for cnode in cmds.ls(type="cryptomatte") or []:
    cmds.setAttr(cnode + ".cryptomatteDepth", 6)
    cmds.setAttr(cnode + ".sidecarManifests", 0)
    cmds.setAttr(cnode + ".previewInExr", 0)
    cmds.setAttr(cnode + ".aovCryptoObject", "crypto_object", type="string")
    cmds.setAttr(cnode + ".aovCryptoAsset", "", type="string")
    cmds.setAttr(cnode + ".aovCryptoMaterial", "", type="string")

# Common settings
cmds.setAttr("defaultResolution.width", 1920)
cmds.setAttr("defaultResolution.height", 1080)
cmds.setAttr("defaultResolution.deviceAspectRatio", 1920.0 / 1080.0)
cmds.setAttr("defaultRenderGlobals.imageFilePrefix", "<Scene>/<Scene>", type="string")
cmds.setAttr("defaultRenderGlobals.animation", 1)
cmds.setAttr("defaultRenderGlobals.putFrameBeforeExt", 1)
cmds.setAttr("defaultRenderGlobals.periodInExt", 1)
cmds.setAttr("defaultRenderGlobals.extensionPadding", 4)
cmds.setAttr("defaultRenderGlobals.byFrameStep", 2)
cmds.setAttr("defaultRenderGlobals.startFrame", 1)
cmds.setAttr("defaultRenderGlobals.endFrame", 1)

cmds.file(rename=norm(DST_MA))
cmds.file(save=True, type="mayaAscii", force=True)

# Multiline .ma reference remap
ref_map = {
    "c_guy.mb": "scenes/Refrences/C_Guy.mb",
    "s_officescene01_aitoonshaded.mb": "scenes/Refrences/S_OfficeScene01_AiToonShaded.mb",
}
ref_stmt_re = re.compile(r'(?:^|\n)file\s+-r(?:di)?\b[^;]+;', re.MULTILINE)
path_re = re.compile(r'(")([^"\r\n]+\.(?:ma|mb|fbx)(?:\{\d+\})?)(")', re.IGNORECASE)
with open(DST_MA, "r", encoding="utf-8", errors="replace") as f:
    txt = f.read()
def repl_stmt(m):
    stmt = re.sub(r"\s+-dr\s+1\b", "", m.group(0))
    return path_re.sub(lambda pm: (pm.group(1) + ref_map.get(os.path.basename(re.sub(r"\{\d+\}$", "", pm.group(2).replace("\\", "/"))).lower(), pm.group(2)) + pm.group(3)), stmt)
txt = ref_stmt_re.sub(repl_stmt, txt)
with open(DST_MA, "w", encoding="utf-8", errors="replace") as f:
    f.write(txt)

print("PREP_AOV_TEST_OK", DST_MA, flush=True)
sys.stdout.flush()
os._exit(0)
