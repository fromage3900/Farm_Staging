"""Film 304 helpers for an interactive Maya session (same settings the batch passes use).

    import sys; sys.path.insert(0, "X:/Farm_Staging/converged/pipeline")
    import f304_gui
    f304_gui.open_shot("C_Scene35_PMB_002")   # opens the stamped scene, sets the project, applies gpu_ready()
    f304_gui.gpu_ready()                       # GPU + aiToon contour ink + Z + N   (what you look at / render in Arnold RenderView)
    f304_gui.crypto_mode()                     # GPU + Cryptomatte, gaussian filter (never together with contour: Arnold GPU crashes)
    f304_gui.fx_mode()                         # volumes only, solids as matte holdouts (FX pass look-dev)

Nothing here saves the scene.
"""
import json
import os
import sys

import maya.cmds as cmds

PIPELINE = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
PROJECT = os.path.dirname(PIPELINE)
OPTS = "defaultArnoldRenderOptions"


def _ensure():
    if not cmds.pluginInfo("mtoa", q=True, loaded=True):
        cmds.loadPlugin("mtoa", quiet=True)
    if not cmds.objExists(OPTS):
        import mtoa.core
        mtoa.core.createOptions()


def _keep_aovs(names):
    on = []
    for n in cmds.ls(type="aiAOV") or []:
        keep = (not cmds.referenceQuery(n, isNodeReferenced=True)) and cmds.getAttr(n + ".name") in names
        try:
            cmds.setAttr(n + ".enabled", int(keep))
        except Exception:
            pass
        if keep:
            on.append(cmds.getAttr(n + ".name"))
    return sorted(on)


def _one_denoiser():
    seen = False
    for plug in cmds.listConnections(OPTS + ".imagers", s=True, d=False, p=True, c=True) or []:
        pass
    con = cmds.listConnections(OPTS + ".imagers", s=True, d=False, p=True, c=True) or []
    for dst, src in zip(con[0::2], con[1::2]):
        if cmds.nodeType(src.split(".")[0]) in ("aiImagerDenoiserOidn", "aiImagerDenoiserOptix"):
            if seen:
                cmds.disconnectAttr(src, dst)
            seen = True


def _no_oidn():
    con = cmds.listConnections(OPTS + ".imagers", s=True, d=False, p=True, c=True) or []
    for dst, src in zip(con[0::2], con[1::2]):
        if cmds.nodeType(src.split(".")[0]) == "aiImagerDenoiserOidn":
            cmds.disconnectAttr(src, dst)


def repath():
    """Point file textures whose path does not exist at the copy under <project>/sourceimages."""
    pre = PIPELINE + "/prerender"
    if pre not in sys.path:
        sys.path.insert(0, pre)
    import f304_repath
    return f304_repath.run()


def _common(aa):
    _ensure()
    cmds.setAttr(OPTS + ".renderDevice", 1)
    cmds.setAttr(OPTS + ".enableAdaptiveSampling", 0)
    cmds.setAttr(OPTS + ".AASamples", aa)
    cmds.setAttr(OPTS + ".GITotalDepth", 3)
    cmds.setAttr(OPTS + ".aovMode", 1)
    cmds.setAttr("defaultArnoldDriver.mergeAOVs", 1)
    cmds.setAttr("defaultRenderGlobals.currentRenderer", "arnold", type="string")
    _one_denoiser()


def gpu_ready(aa=3, atmosphere=True):
    """GPU, aiToon with contour ink lines, Z + N AOVs. Cryptomatte is off (it crashes with contour on GPU)."""
    _common(aa)
    cmds.setAttr("defaultArnoldFilter.aiTranslator", "contour", type="string")
    _no_oidn()
    cmds.setAttr(OPTS + ".ignoreAtmosphere", 0 if atmosphere else 1)
    for a in ("ignoreLights", "ignoreShadows"):
        cmds.setAttr(OPTS + "." + a, 0)
    on = _keep_aovs(("Z", "N"))
    print("F304 gpu_ready: GPU, contour, AA %d, AOVs %s, atmosphere %s" % (aa, on, "on" if atmosphere else "off"))


def crypto_mode(aa=3):
    """GPU Cryptomatte pass settings (gaussian filter, lighting skipped)."""
    _common(aa)
    cmds.setAttr("defaultArnoldFilter.aiTranslator", "gaussian", type="string")
    for a in ("ignoreLights", "ignoreShadows", "ignoreAtmosphere"):
        cmds.setAttr(OPTS + "." + a, 1)
    print("F304 crypto_mode: GPU, gaussian, AOVs %s" % _keep_aovs(("crypto_object",)))


def fx_mode(aa=3):
    """Volumes only: every solid shape becomes a matte holdout (in memory; not saved)."""
    _common(aa)
    cmds.setAttr("defaultArnoldFilter.aiTranslator", "gaussian", type="string")
    cmds.setAttr(OPTS + ".aovMode", 0)
    for a in ("ignoreLights", "ignoreShadows", "ignoreAtmosphere"):
        cmds.setAttr(OPTS + "." + a, 0)
    n = 0
    for s in cmds.ls(type=("mesh", "nurbsSurface"), noIntermediate=True) or []:
        if not cmds.attributeQuery("aiMatte", node=s, exists=True):
            continue
        if cmds.attributeQuery("aiStepSize", node=s, exists=True) and cmds.getAttr(s + ".aiStepSize") > 0:
            continue
        try:
            cmds.setAttr(s + ".aiMatte", 1)
            n += 1
        except Exception:
            pass
    print("F304 fx_mode: GPU, gaussian, RGBA only, %d matte shapes" % n)


def shots():
    return json.load(open(PIPELINE + "/stamped_shots_summary.json"))["shots"]


def open_shot(shot_id, frame=None):
    s = next(x for x in shots() if x["shot_id"] == shot_id)
    cmds.workspace(PROJECT, openWorkspace=True)
    cmds.file(PROJECT + "/" + s["lighting_file"], open=True, force=True, ignoreVersion=True, prompt=False)
    cmds.playbackOptions(min=s["start_frame"], max=s["end_frame"])
    cmds.currentTime(s["start_frame"] if frame is None else frame)
    cam = s["camera"]
    for c in cmds.ls(type="camera") or []:
        cmds.setAttr(c + ".renderable", int(cmds.ls(c, long=True)[0] == cam))
    try:
        repath()
    except Exception as e:
        print("F304 repath skipped:", e)
    gpu_ready()
    print("F304 open_shot %s | camera %s | frames %s-%s step %s" % (shot_id, cam, s["start_frame"], s["end_frame"], s["step"]))
    return s
