"""Stamp Hybrid 64-Shot Pipeline (Locked=2-Layer Split / Moving=Single Combined Pass)
with Multichannel AOV Contract, fast-toon Arnold settings, and relative refs into scenes/lighting/*.ma.

Never overwrites source animation scenes.
"""
import json
import os
import re
import sys
import traceback

os.environ.setdefault("ARNOLD_DEFAULT_DENOISER", "0")

cmds = None


def init_maya():
    """Initialise Maya only when stamping is actually going to happen, so the
    text-only --refs-only mode runs under plain python."""
    global cmds
    if cmds is None:
        import maya.standalone
        maya.standalone.initialize(name="python")
        import maya.cmds as _cmds
        cmds = _cmds
        globals()["cmds"] = _cmds

PIPELINE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(PIPELINE_DIR)
SPLINE_DIR = os.path.join(PROJECT_ROOT, "scenes", "Spline animation")
LIGHTING_DIR = os.path.join(PROJECT_ROOT, "scenes", "lighting")
OLD_TEMPLATE = os.path.join(PIPELINE_DIR, "render_setup_template.json")
LOCKED_TEMPLATE_OUT = os.path.join(PIPELINE_DIR, "render_setup_template_locked.json")
SUMMARY_OUT = os.path.join(PIPELINE_DIR, "stamped_shots_summary.json")
DEFAULT_CAMS = {"perspShape", "frontShape", "sideShape", "topShape", "bottomShape"}
GLASS_SHOT_NUMS = {"41", "43", "47"}

# Two extra missing shots staged non-destructively (read-only from source paths)
EXTRA_SOURCES = [
    {
        "source_path": r"F:/Film304_SPIDER_RENDER_SAFE/scenes/SC012_Breakroom_AiToon_ShotReady.mb",
        "source_name": "SC012_Breakroom_AiToon_ShotReady.mb",
        "force_start": 1,
        "force_end": 87,
    },
    {
        "source_path": r"F:/film-304-toon-spine/Humber_FinalYear_Prep/Film304_SceneLibrary_2026-11-19/SC026/C_Scene26_AC.mb",
        "source_name": "C_Scene26_AC.mb",
        "force_start": 0,
        "force_end": 24,
    },
]

SKIP_SCENES = {
    # WIP / Blocking / Layout
    "B_Scene23_KS.mb": "SKIP_WIP_BLOCKING (no spline version yet)",
    "B_Scene24_KS.mb": "SKIP_WIP_BLOCKING (superseded by S_Scene24_YJJ.mb)",
    "B_Scene62_AC.mb": "SKIP_WIP_BLOCKING (superseded by S_Scene62_AC.mb)",
    "L_Scene30_KMP.0012.mb": "SKIP_WIP_LAYOUT (no spline version yet)",
    "L_Scene31_KMP.0005.ma": "SKIP_WIP_LAYOUT (no spline version yet)",
    # Missing camera
    "S_Sceen52_OSC.mb": "BLOCKED: NO_CAMERA",
    # Superseded duplicate variants
    "S_Scene38_JCF.mb": "SKIP_DUPLICATE (kept C_Scene38_PMB_003.mb)",
    "S_Scene39_JCF.mb": "SKIP_DUPLICATE (kept C_Scene39_PMB_002.mb)",
    "S_Scene39_YJJ.mb": "SKIP_DUPLICATE (kept C_Scene39_PMB_002.mb)",
    "S_Scene63_CRP.mb.mb": "SKIP_DUPLICATE (kept S_Scene63_CRP_Revised.mb)",
    "S_Scene56_KS.mb": "SKIP_DUPLICATE_OLDER (Dec 02; kept Dec 08 S_Scene56_YJJ.mb)",
    "S_Scene57_KS.mb": "SKIP_DUPLICATE_OLDER (Dec 03; kept Dec 09 S_Scene57_YJJ.mb)",
}

# Approved reference filename remaps. Keys are normalised basenames (lowercase,
# trailing {N} stripped, incremental-save suffix .\\d{3,5} stripped, copy suffix " (N)" stripped).
REF_BASENAME_MAP = {
    "dana_rig_v1.5.mb": "scenes/Refrences/Dana_Rig_v1.5.mb",
    "c_spider.ma": "scenes/Refrences/C_Spider.ma",
    "c_spider.mb": "scenes/Refrences/C_Spider.ma",
    "c_guy.mb": "scenes/Refrences/C_Guy.mb",
    "sam_rig_v1.2.mb": "scenes/Refrences/C_Guy.mb",
    "flyswatter_kmp.mb": "scenes/Refrences/FlySwatter_KMP.mb",
    "s_breakroom.mb": "scenes/Refrences/S_Breakroom_AiToonShaded_v002_20261203.mb",
    "s_breakroom_aitoonshaded_v002_20261203.mb": "scenes/Refrences/S_Breakroom_AiToonShaded_v002_20261203.mb",
    "s_breakroom_aitoonshaded_goldenflat.mb": "scenes/Refrences/S_Breakroom_AiToonShaded_v002_20261203.mb",
    "s_breakroom_zmj1.mb": "scenes/Refrences/S_Breakroom_AiToonShaded_v002_20261203.mb",
    "s_breakroom_zmj1withprops.mb": "scenes/Refrences/S_Breakroom_AiToonShaded_v002_20261203.mb",
    "s_breakroom_standardpbrsurfaceshaded.mb": "scenes/Refrences/S_Breakroom_AiToonShaded_v002_20261203.mb",
    "s_officescene01_enr.mb": "scenes/Refrences/S_OfficeScene01_AiToonShaded.mb",
    "s_officescene01_osc.mb": "scenes/Refrences/S_OfficeScene01_AiToonShaded.mb",
    "albert_rig.ma": "scenes/Refrences/Albert_Rig.ma",
    "s_officescene01_aitoonshaded.mb": "scenes/Refrences/S_OfficeScene01_AiToonShaded.mb",
    "david_rig_v1.51.mb": "scenes/Refrences/David_Rig_v1.51.mb",
    "p_swatter_ks.fbx": "scenes/Refrences/P_Swatter_KS.fbx",
    "p_rigmop_kmp.ma": "scenes/Refrences/P_RigMop_KMP.ma",
    "p_laptop_ks.ma": "scenes/Refrences/P_Laptop_KS.ma",
    "o_coffeemuglarge_zmj.ma": "scenes/Refrences/O_CoffeeMugLarge_ZMJ.ma",
    "p_bugspray_ks.fbx": "scenes/Refrences/P_BugSpray_KS.fbx",
    "p_ lighter_kmp.fbx": "scenes/Refrences/P_ Lighter_KMP.fbx",
    "c_spiderwalk_superfast_pmb_001.mb": "scenes/Refrences/C_SpiderWalk_SuperFast_PMB_001.mb",
    "c_spiderwalk_superslow_pmb_003.mb": "scenes/Refrences/C_SpiderWalk_SuperSlow_PMB_003.mb",
    "c_spiderwalk_fast_pmb_001.mb": "scenes/Refrences/C_SpiderWalk_Fast_PMB_001.mb",
    "c_spiderwalk_medium_pmb_002.mb": "scenes/Refrences/C_SpiderWalk_Medium_PMB_002.mb",
}
# NOTE: p_laptoptwo_ks.ma has no file in the project - intentionally left unresolved.


def norm(p):
    return (p or "").replace("\\", "/").strip()


def safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default


def sanitize_shot_id(filename):
    stem = filename
    if stem.lower().endswith((".mb.mb", ".ma.ma")):
        stem = stem[:-3]
    stem = os.path.splitext(stem)[0]
    stem = re.sub(r"[^A-Za-z0-9_]+", "_", stem)
    stem = re.sub(r"_+", "_", stem).strip("_")
    return stem


def extract_shot_num(shot_id):
    m = re.search(r"(\d+)", shot_id)
    return m.group(1) if m else ""


def build_sourceimages_index():
    si_idx = {}
    si_root = os.path.join(PROJECT_ROOT, "sourceimages")
    for r, ds, fs in os.walk(si_root):
        if ".mayaswatches" in r.lower():
            continue
        for fn in fs:
            if fn.lower().endswith(".swatch"):
                continue
            rel = norm(os.path.relpath(os.path.join(r, fn), PROJECT_ROOT))
            si_idx.setdefault(fn.lower(), []).append(rel)
    return si_idx


def ensure_mtoa():
    cmds.loadPlugin("mtoa", quiet=True)
    import mtoa.core as core
    core.createOptions()


def clean_unknown_data():
    for u in cmds.ls(type="unknown") or []:
        safe(lambda n=u: cmds.lockNode(n, lock=False))
        safe(lambda n=u: cmds.delete(n))
    for up in cmds.unknownPlugin(query=True, list=True) or []:
        safe(lambda p=up: cmds.unknownPlugin(p, remove=True))


def hide_image_planes():
    hidden = []
    for ip in cmds.ls(type="imagePlane", long=True) or []:
        safe(lambda n=ip: cmds.setAttr(n + ".displayMode", 0))
        safe(lambda n=ip: cmds.setAttr(n + ".visibility", 0))
        if not safe(lambda n=ip: cmds.referenceQuery(n, isNodeReferenced=True), False):
            for par in cmds.listRelatives(ip, parent=True, fullPath=True) or []:
                safe(lambda p=par: cmds.setAttr(p + ".visibility", 0))
        hidden.append(ip)
    return hidden


def repath_local_textures(si_idx):
    repathed = 0
    for fnode in cmds.ls(type="file", long=True) or []:
        if safe(lambda n=fnode: cmds.referenceQuery(n, isNodeReferenced=True), False):
            continue
        raw = safe(lambda n=fnode: cmds.getAttr(n + ".fileTextureName"), "") or ""
        if not raw:
            continue
        if not re.match(r"^[A-Za-z]:(/|$)", norm(raw)) and os.path.isfile(os.path.join(PROJECT_ROOT, norm(raw).replace("/", os.sep))):
            continue
        bn = os.path.basename(norm(raw)).lower()
        cands = si_idx.get(bn, [])
        if cands:
            best = sorted(cands, key=len)[0]
            try:
                cmds.setAttr(fnode + ".fileTextureName", best, type="string")
                repathed += 1
            except Exception:
                pass
    return repathed


def pick_best_camera(shot_id):
    shot_num = extract_shot_num(shot_id)
    local_cams = []
    for cs in cmds.ls(type="camera", long=True) or []:
        short = cs.split("|")[-1].split(":")[-1]
        if short in DEFAULT_CAMS:
            continue
        if safe(lambda c=cs: cmds.referenceQuery(c, isNodeReferenced=True), False):
            continue
        parents = cmds.listRelatives(cs, parent=True, fullPath=True) or []
        tr_short = parents[0].split("|")[-1].split(":")[-1] if parents else short
        rend = bool(safe(lambda c=cs: cmds.getAttr(c + ".renderable"), False))
        name_low = tr_short.lower()
        is_bad_helper = any(k in name_low for k in ("testcam", "back", "left"))
        is_generic_cam = bool(re.match(r"^camera\d*$", name_low))
        matches_num = bool(
            shot_num
            and not is_generic_cam
            and re.search(rf"(?<!\d){re.escape(shot_num)}(?!\d)", tr_short)
        )
        is_hero_cam = any(k in name_low for k in ("maincam", "rendercam", "scene", "sceen", "camara", "shot"))
        num_m = re.search(r"(\d+)", tr_short)
        first_num = int(num_m.group(1)) if num_m else 9999
        score = (
            1 if not is_bad_helper else 0,
            1 if rend else 0,
            1 if matches_num else 0,
            1 if is_hero_cam else 0,
            1 if not is_generic_cam else 0,
            -first_num,
            -len(tr_short),
        )
        local_cams.append((score, cs))

    if not local_cams:
        return None
    local_cams.sort(reverse=True)
    chosen = local_cams[0][1]

    for cs in cmds.ls(type="camera", long=True) or []:
        safe(lambda c=cs: cmds.setAttr(c + ".renderable", 1 if c == chosen else 0))
    return chosen


def detect_locked_camera(cam_shape, start_f, end_f):
    if not cam_shape:
        return False
    parents = cmds.listRelatives(cam_shape, parent=True, fullPath=True) or []
    cam_tr = parents[0] if parents else cam_shape
    mid_f = int(round((start_f + end_f) * 0.5))
    frames = sorted({int(start_f), int(mid_f), int(end_f)})
    samples = []
    for f in frames:
        cmds.currentTime(f, edit=True)
        mat = safe(lambda: cmds.xform(cam_tr, query=True, worldSpace=True, matrix=True), []) or []
        fl = safe(lambda: cmds.getAttr(cam_shape + ".focalLength"), 35.0)
        samples.append(list(mat) + [fl])
    base = samples[0]
    max_delta = 0.0
    for s in samples[1:]:
        for a, b in zip(base, s):
            max_delta = max(max_delta, abs(float(a) - float(b)))
    cmds.currentTime(start_f, edit=True)
    return max_delta < 1e-4


def configure_arnold_core(start_f, end_f, is_locked_cam, export_locked_template=False):
    import maya.app.renderSetup.model.renderSetup as renderSetup
    rs = renderSetup.instance()
    safe(lambda: rs.clearAll())

    cmds.setAttr("defaultRenderGlobals.currentRenderer", "arnold", type="string")
    import mtoa.core as core
    import mtoa.aovs as aovs
    core.createOptions()
    if not cmds.objExists("defaultArnoldFilter"):
        cmds.createNode("aiAOVFilter", name="defaultArnoldFilter")
    if not cmds.objExists("defaultArnoldDriver"):
        cmds.createNode("aiAOVDriver", name="defaultArnoldDriver")

    opts = "defaultArnoldRenderOptions"

    # Disable all pre-existing aiAOVs (local + referenced) and remove local ones
    for aov in cmds.ls(type="aiAOV", long=True) or []:
        if cmds.objExists(aov + ".enabled"):
            safe(lambda a=aov: cmds.setAttr(a + ".enabled", 0))
        if not safe(lambda a=aov: cmds.referenceQuery(a, isNodeReferenced=True), False):
            safe(lambda a=aov: cmds.delete(a))

    for plug_attr in ("aovList", "aovShaders"):
        conns = cmds.listConnections(opts + "." + plug_attr, source=True, destination=False, plugs=True, connections=True) or []
        for i in range(0, len(conns), 2):
            safe(lambda src=conns[i + 1], dst=conns[i]: cmds.disconnectAttr(src, dst))

    for c_old in cmds.ls(type="cryptomatte", long=True) or []:
        if not safe(lambda n=c_old: cmds.referenceQuery(n, isNodeReferenced=True), False):
            safe(lambda n=c_old: cmds.delete(n))

    for d in cmds.ls(type=("aiImagerDenoiserOidn", "aiImagerDenoiserOptix"), long=True) or []:
        if not safe(lambda n=d: cmds.referenceQuery(n, isNodeReferenced=True), False):
            safe(lambda n=d: cmds.delete(n))

    existing_im = cmds.listConnections(opts + ".imagers", source=True, destination=False, plugs=True) or []
    for idx, src in enumerate(existing_im):
        safe(lambda p=src, i=idx: cmds.disconnectAttr(p, f"{opts}.imagers[{i}]"))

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

    # Denoise beauty RGBA ONLY via OIDN imager
    den = cmds.createNode("aiImagerDenoiserOidn", name="film304_denoiser_oidn")
    cmds.setAttr(den + ".layerSelection", "RGBA", type="string")
    cmds.connectAttr(den + ".message", opts + ".imagers[0]", force=True)

    # Beauty contour filter
    cmds.setAttr("defaultArnoldFilter.aiTranslator", "contour", type="string")
    cmds.setAttr("defaultArnoldFilter.width", 1.65)

    # Merged EXR driver (zips, halfPrecision=1 -> RGBA/N/Z half, crypto_object00/01/02 float, ACEScg)
    cmds.setAttr("defaultArnoldDriver.aiTranslator", "exr", type="string")
    cmds.setAttr("defaultArnoldDriver.mergeAOVs", 1)
    cmds.setAttr("defaultArnoldDriver.halfPrecision", 1)
    cmds.setAttr("defaultArnoldDriver.exrCompression", 2)  # zips
    cmds.setAttr("defaultArnoldDriver.preserveLayerName", 0)
    if cmds.objExists("defaultArnoldDriver.colorManagement"):
        safe(lambda: cmds.setAttr("defaultArnoldDriver.colorManagement", 0))
    if cmds.objExists("defaultArnoldDriver.outputMode"):
        safe(lambda: cmds.setAttr("defaultArnoldDriver.outputMode", 2))

    # Add whitelisted AOVs: Z, N, crypto_object (NO denoise)
    ai = aovs.AOVInterface()
    z_aov = ai.addAOV("Z", aovType="float")
    if cmds.objExists(z_aov.node + ".denoise"):
        cmds.setAttr(z_aov.node + ".denoise", 0)

    n_aov = ai.addAOV("N", aovType="vector")
    if cmds.objExists(n_aov.node + ".denoise"):
        cmds.setAttr(n_aov.node + ".denoise", 0)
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
        if safe(lambda n=cnode: cmds.referenceQuery(n, isNodeReferenced=True), False):
            continue
        cmds.setAttr(cnode + ".cryptomatteDepth", 6)
        cmds.setAttr(cnode + ".sidecarManifests", 0)
        cmds.setAttr(cnode + ".previewInExr", 0)
        cmds.setAttr(cnode + ".aovCryptoObject", "crypto_object", type="string")
        cmds.setAttr(cnode + ".aovCryptoAsset", "", type="string")
        cmds.setAttr(cnode + ".aovCryptoMaterial", "", type="string")

    # Common resolution & frame controls
    cmds.setAttr("defaultResolution.width", 1920)
    cmds.setAttr("defaultResolution.height", 1080)
    cmds.setAttr("defaultResolution.deviceAspectRatio", 1920.0 / 1080.0)
    cmds.setAttr("defaultRenderGlobals.animation", 1)
    cmds.setAttr("defaultRenderGlobals.putFrameBeforeExt", 1)
    cmds.setAttr("defaultRenderGlobals.periodInExt", 1)
    cmds.setAttr("defaultRenderGlobals.extensionPadding", 4)
    cmds.setAttr("defaultRenderGlobals.byFrameStep", 2)
    cmds.setAttr("defaultRenderGlobals.startFrame", start_f)
    cmds.setAttr("defaultRenderGlobals.endFrame", end_f)

    if is_locked_cam:
        # Branch A: Locked Camera -> 2-layer Hybrid Split (BG_Set 1f w/ AOVs + CHR_Beauty 2s RGBA+Alpha+ShadowMatte)
        cmds.setAttr("defaultRenderGlobals.imageFilePrefix", "<Scene>/<RenderLayer>/<Scene>_<RenderLayer>", type="string")
        safe(lambda: rs.getDefaultRenderLayer().setRenderable(False))

        if not cmds.objExists("film304_aiShadowMatte"):
            sm = cmds.shadingNode("aiShadowMatte", asShader=True, name="film304_aiShadowMatte")
        else:
            sm = "film304_aiShadowMatte"
        if cmds.objExists(sm + ".background"):
            safe(lambda: cmds.setAttr(sm + ".background", 0))
        if cmds.objExists(sm + ".shadowOpacity"):
            safe(lambda: cmds.setAttr(sm + ".shadowOpacity", 1.0))
        if not cmds.objExists("film304_aiShadowMatteSG"):
            sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name="film304_aiShadowMatteSG")
            cmds.connectAttr(sm + ".outColor", sg + ".surfaceShader", force=True)
        else:
            sg = "film304_aiShadowMatteSG"

        set_pattern = "SET_*:* S_*:* *Breakroom* *BreakRoom* *Office* *Set* *set*"
        chr_pattern = "CHR_*:* C_*:* *Dana*:* *Albert*:* *Sam_Rig*:* *David_Rig*:* *FlySwatter*:* *P_RigMop*:* *P_Swatter*:* *Spider*:* *spider*:*"
        contact_pattern = "*Floor* *floor* *Ground* *ground* *Desk* *Table* *Counter* *pPlane*"

        bg = rs.createRenderLayer("BG_Set")
        bg.setRenderable(True)
        bg_col = bg.createCollection("set_geo")
        bg_col.getSelector().setPattern(set_pattern)
        bg.setNotes("STATIC_BG_1FRAME_MULTICHANNEL_AOV")

        chr_l = rs.createRenderLayer("CHR_Beauty")
        chr_l.setRenderable(True)
        chr_col = chr_l.createCollection("chr_geo")
        chr_col.getSelector().setPattern(chr_pattern)

        tmp_tr = cmds.polyCube(name="__tmp_rs_pv_proxy")[0]
        tmp_sh = cmds.listRelatives(tmp_tr, shapes=True, fullPath=True)[0]
        try:
            set_holdout = chr_l.createCollection("set_holdout")
            set_holdout.getSelector().setFilterType(2)  # Shapes
            set_holdout.getSelector().setPattern(set_pattern)
            pv_ov = set_holdout.createAbsoluteOverride(tmp_sh, "primaryVisibility")
            pv_ov.setAttrValue(0)

            matte_col = chr_l.createCollection("contact_shadow_matte")
            matte_col.getSelector().setPattern(contact_pattern)
            mat_ov = matte_col.createOverride("contact_aiShadowMatte", "materialOverride")
            mat_ov.setMaterial(sg)

            contact_pv = chr_l.createCollection("contact_shadow_pv")
            contact_pv.getSelector().setFilterType(2)  # Shapes
            contact_pv.getSelector().setPattern(contact_pattern)
            contact_pv_ov = contact_pv.createAbsoluteOverride(tmp_sh, "primaryVisibility")
            contact_pv_ov.setAttrValue(1)

            # Fast 4-channel RGBA + Alpha ONLY on CHR_Beauty (disable Z/N/crypto AOVs via aovMode=0 override)
            rs_col = chr_l.renderSettingsCollectionInstance()
            aov_ov = rs_col.createAbsoluteOverride(opts, "aovMode")
            aov_ov.setAttrValue(0)
        finally:
            if cmds.objExists(tmp_tr):
                cmds.delete(tmp_tr)

        if export_locked_template:
            with open(LOCKED_TEMPLATE_OUT, "w", encoding="utf-8") as f:
                json.dump(rs.encode(), f, indent=2)

        return "hybrid_split", ["BG_Set", "CHR_Beauty"], True
    else:
        # Branch B: Moving Camera -> Single Combined Multichannel Pass (on 2s)
        cmds.setAttr("defaultRenderGlobals.imageFilePrefix", "<Scene>/<Scene>", type="string")
        safe(lambda: rs.getDefaultRenderLayer().setRenderable(True))
        return "single_pass", ["defaultRenderLayer"], False


def normalize_ref_key(path):
    """Normalised lookup key: lowercase basename, trailing {N} stripped, then an
    incremental-save suffix .\\d{3,5} immediately before the extension stripped, then a
    copy suffix ' (N)' immediately before the extension stripped.
    'S_OfficeScene01_OSC (1).00010.mb' -> 's_officescene01_osc.mb'"""
    base = os.path.basename(norm(path)).lower()
    base = re.sub(r"\{\d+\}$", "", base)
    stem, ext = os.path.splitext(base)
    stem = re.sub(r"\.\d{3,5}$", "", stem)
    stem = re.sub(r"\s\(\d+\)$", "", stem)
    return stem + ext


TYP_FOR_EXT = {".mb": "mayaBinary", ".ma": "mayaAscii", ".fbx": "FBX"}


def scan_ma_references(ma_path):
    """Text scan of a .ma: every reference statement's namespace, path and disk existence."""
    ref_stmt_re = re.compile(r'(?:^|\n)file\s+-r(?:di)?\b(?:[^;"]|"(?:[^"\\]|\\.)*")*;', re.MULTILINE)
    path_re = re.compile(r'"([^"\r\n]+\.(?:ma|mb|fbx)(?:\{\d+\})?)"', re.IGNORECASE)
    ns_re = re.compile(r'-ns\s+"([^"]*)"')
    with open(ma_path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    out = []
    for m in ref_stmt_re.finditer(text):
        stmt = m.group(0)
        pm = path_re.search(stmt)
        if not pm:
            continue
        nsm = ns_re.search(stmt)
        p = norm(re.sub(r"\{\d+\}$", "", pm.group(1)))
        if re.match(r"^[A-Za-z]:(/|$)", p):
            exists = os.path.isfile(p)
        else:
            exists = os.path.isfile(os.path.join(PROJECT_ROOT, p.replace("/", os.sep)))
        out.append({"namespace": nsm.group(1) if nsm else "", "path": p, "exists": exists})
    return out


def rewrite_ma_reference_paths(ma_path):
    """Quote-aware multiline pass: strips -dr 1 deferral and remaps approved refs inside converged/."""
    remapped = []
    zmj1_flagged = []
    other_unresolved = []

    ref_stmt_re = re.compile(r'(?:^|\n)file\s+-r(?:di)?\b(?:[^;"]|"(?:[^"\\]|\\.)*")*;', re.MULTILINE)
    path_re = re.compile(r'(")([^"\r\n]+\.(?:ma|mb|fbx)(?:\{\d+\})?)(")', re.IGNORECASE)

    with open(ma_path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()

    def repl_stmt(m):
        stmt = re.sub(r"\s+-dr\s+1\b", "", m.group(0))
        state = {}

        def repl_path(pm):
            raw = pm.group(2)
            low_raw = norm(raw)
            tail_m = re.search(r"\{\d+\}$", low_raw)
            tail = tail_m.group(0) if tail_m else ""
            clean_path = re.sub(r"\{\d+\}$", "", low_raw)
            key = normalize_ref_key(clean_path)
            if key in REF_BASENAME_MAP:
                target_rel = REF_BASENAME_MAP[key]
                state["ext"] = os.path.splitext(target_rel)[1].lower()
                if clean_path != target_rel:
                    pair = {"from": clean_path, "to": target_rel}
                    if pair not in remapped:
                        remapped.append(pair)
                return pm.group(1) + target_rel + tail + pm.group(3)
            if re.match(r"^[A-Za-z]:(/|$)", clean_path):
                if clean_path not in other_unresolved:
                    other_unresolved.append(clean_path)
            return pm.group(0)

        stmt = path_re.sub(repl_path, stmt)
        ext = state.get("ext")
        if ext in TYP_FOR_EXT and re.search(r'-typ\s+"[^"]*"', stmt):
            stmt = re.sub(r'(-typ\s+")[^"]*(")', r"\g<1>" + TYP_FOR_EXT[ext] + r"\g<2>", stmt)
        return stmt

    text = ref_stmt_re.sub(repl_stmt, text)
    with open(ma_path, "w", encoding="utf-8", errors="replace") as f:
        f.write(text)

    return remapped, zmj1_flagged, other_unresolved


def refs_only_main():
    """Text-only pass: run rewrite_ma_reference_paths over every existing scenes/lighting/*.ma
    and write a per-shot reference resolution report. No Maya required."""
    report = {}
    total_remapped = 0
    for fn in sorted(os.listdir(LIGHTING_DIR)):
        if not fn.lower().endswith(".ma"):
            continue
        ma_path = os.path.join(LIGHTING_DIR, fn)
        shot_id = os.path.splitext(fn)[0]
        remapped, _zmj1, other_unres = rewrite_ma_reference_paths(ma_path)
        total_remapped += len(remapped)
        refs = scan_ma_references(ma_path)
        report[shot_id] = {
            "remapped": remapped,
            "other_unresolved": other_unres,
            "references": refs,
            "all_exist": all(r["exists"] for r in refs) if refs else True,
        }
    logs_dir = os.path.join(os.path.dirname(PROJECT_ROOT), "logs")
    os.makedirs(logs_dir, exist_ok=True)
    out_path = os.path.join(logs_dir, "ref_fix_report.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    ok_count = sum(1 for v in report.values() if v["all_exist"])
    print("REFS_ONLY_DONE " + json.dumps({
        "shots": len(report),
        "all_refs_exist": ok_count,
        "total_remapped": total_remapped,
        "report": norm(out_path),
    }), flush=True)
    return 0


def stamp_main(only_ids=None):
    init_maya()
    os.makedirs(LIGHTING_DIR, exist_ok=True)
    if os.path.isfile(OLD_TEMPLATE):
        try:
            os.remove(OLD_TEMPLATE)
        except Exception:
            pass

    si_idx = build_sourceimages_index()
    ensure_mtoa()

    candidates = []
    skipped = []
    for fn in sorted(f for f in os.listdir(SPLINE_DIR) if f.lower().endswith((".ma", ".mb"))):
        if fn in SKIP_SCENES:
            skipped.append({"source": fn, "reason": SKIP_SCENES[fn]})
            print(f"  [SKIP] {fn} -> {SKIP_SCENES[fn]}", flush=True)
            continue
        candidates.append({
            "source_path": os.path.join(SPLINE_DIR, fn),
            "source_name": fn,
            "force_start": None,
            "force_end": None,
        })
    candidates.extend(EXTRA_SOURCES)

    if only_ids:
        candidates = [c for c in candidates if sanitize_shot_id(c["source_name"]) in only_ids]
        missing_ids = sorted(set(only_ids) - {sanitize_shot_id(c["source_name"]) for c in candidates})
        if missing_ids:
            print("STAMP_MISSING_SOURCES " + json.dumps(missing_ids), flush=True)

    stamped = []
    zmj1_scenes = []
    seen_ids = set()
    exported_locked_template = False

    print(f"STAMP_HYBRID_START candidates={len(candidates)} skipped={len(skipped)}", flush=True)
    for item in candidates:
        fn = item["source_name"]
        src_path = item["source_path"]
        shot_id = sanitize_shot_id(fn)
        if shot_id in seen_ids:
            raise RuntimeError(f"Duplicate sanitized shot_id {shot_id} for {fn}")
        seen_ids.add(shot_id)

        dst_path = os.path.join(LIGHTING_DIR, shot_id + ".ma")

        cmds.file(new=True, force=True)
        ensure_mtoa()
        cmds.workspace(norm(PROJECT_ROOT), openWorkspace=True)
        cmds.file(norm(src_path), open=True, force=True, ignoreVersion=True, loadReferenceDepth="none")

        clean_unknown_data()
        hidden_planes = hide_image_planes()
        tex_repathed = repath_local_textures(si_idx)

        if item["force_start"] is not None and item["force_end"] is not None:
            start_f, end_f = int(item["force_start"]), int(item["force_end"])
        else:
            pmin = safe(lambda: cmds.playbackOptions(query=True, minTime=True))
            pmax = safe(lambda: cmds.playbackOptions(query=True, maxTime=True))
            if pmin is not None and pmax is not None and pmax > pmin:
                start_f = int(round(pmin))
                end_f = int(round(pmax))
            else:
                rmin = safe(lambda: cmds.getAttr("defaultRenderGlobals.startFrame"), 1)
                rmax = safe(lambda: cmds.getAttr("defaultRenderGlobals.endFrame"), 1)
                start_f = int(round(rmin or 1))
                end_f = int(round(rmax or start_f))

        cam_shape = pick_best_camera(shot_id)
        is_locked = detect_locked_camera(cam_shape, start_f, end_f)
        render_mode, layers, did_export = configure_arnold_core(
            start_f, end_f, is_locked, export_locked_template=(is_locked and not exported_locked_template)
        )
        if did_export:
            exported_locked_template = True

        cmds.file(rename=norm(dst_path))
        cmds.file(save=True, type="mayaAscii", force=True)

        remapped, zmj1_flagged, other_unres = rewrite_ma_reference_paths(dst_path)
        if zmj1_flagged:
            zmj1_scenes.append({"shot_id": shot_id, "source": fn, "zmj1_refs": zmj1_flagged})

        shot_num = extract_shot_num(shot_id)
        is_glass_shot = shot_num in GLASS_SHOT_NUMS
        bg_aovs = ["RGBA", "Z", "N", "crypto_object"]
        chr_aovs = ["RGBA"] if is_locked else ["RGBA", "Z", "N", "crypto_object"]
        rec = {
            "shot_id": shot_id,
            "source_file": fn,
            "source_location": "scenes/Spline animation/" + fn if SPLINE_DIR in src_path else norm(src_path),
            "lighting_file": f"scenes/lighting/{shot_id}.ma",
            "camera": cam_shape or "NONE",
            "start_frame": start_f,
            "end_frame": end_f,
            "step": 2,
            "is_locked_cam": is_locked,
            "render_mode": render_mode,
            "layers_enabled": layers,
            "bg_aovs": bg_aovs,
            "chr_aovs": chr_aovs,
            "is_glass_shot": is_glass_shot,
            "is_glass_split": False,
            "hidden_image_planes": len(hidden_planes),
            "local_textures_repathed": tex_repathed,
            "refs_remapped": remapped,
            "zmj1_flagged": zmj1_flagged,
            "other_unresolved_refs": other_unres,
            "ma_size_mb": round(os.path.getsize(dst_path) / 1048576.0, 2),
        }
        stamped.append(rec)
        print(
            f"  [{len(stamped)}] {shot_id}.ma | {render_mode} | cam={cam_shape} | {start_f}..{end_f} b2 | "
            f"remapped={len(remapped)} | zmj1={len(zmj1_flagged)} | {rec['ma_size_mb']}MB",
            flush=True,
        )

    if only_ids and os.path.isfile(SUMMARY_OUT):
        # merge mode: replace/insert the stamped shots, keep all others
        with open(SUMMARY_OUT, "r", encoding="utf-8") as f:
            old_summary = json.load(f)
        merged = {s["shot_id"]: s for s in old_summary.get("shots", [])}
        for rec in stamped:
            merged[rec["shot_id"]] = rec
        stamped_all = [merged[k] for k in sorted(merged)]
        old_skipped = old_summary.get("skipped", [])
        skip_srcs = {s.get("source") for s in skipped}
        merged_skipped = [s for s in old_skipped if s.get("source") not in skip_srcs] + \
            [s for s in skipped if s.get("source") not in {x.get("source") for x in old_skipped}]
        skipped = merged_skipped
        stamped = stamped_all

    summary = {
        "stamped_count": len(stamped),
        "skipped_count": len(skipped),
        "locked_cam_count": sum(1 for r in stamped if r["is_locked_cam"]),
        "moving_cam_count": sum(1 for r in stamped if not r["is_locked_cam"]),
        "glass_shot_count": sum(1 for r in stamped if r["is_glass_shot"]),
        "zmj1_flagged_count": len(zmj1_scenes),
        "zmj1_flagged_scenes": zmj1_scenes,
        "skipped": skipped,
        "shots": stamped,
    }
    with open(SUMMARY_OUT, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    logs_copy = os.path.join(os.path.dirname(PROJECT_ROOT), "logs", "stamped_shots_summary.json")
    if os.path.isdir(os.path.dirname(logs_copy)):
        with open(logs_copy, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
    print(
        "STAMP_ALL_COMPLETE",
        json.dumps({
            "stamped": len(stamped),
            "skipped": len(skipped),
            "locked": summary["locked_cam_count"],
            "moving": summary["moving_cam_count"],
            "zmj1": len(zmj1_scenes),
            "total_refs_remapped": sum(len(r["refs_remapped"]) for r in stamped),
        }),
        flush=True,
    )


def parse_cli(argv):
    args = {"refs_only": False, "shots": None}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--refs-only":
            args["refs_only"] = True
        elif a == "--shots":
            i += 1
            args["shots"] = [s.strip() for s in argv[i].split(",") if s.strip()]
        i += 1
    return args


def main():
    args = parse_cli(sys.argv[1:])
    if args["refs_only"]:
        refs_only_main()
        return
    stamp_main(only_ids=args["shots"])


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
        if cmds is not None:
            os._exit(1)
        sys.exit(1)
    sys.stdout.flush()
    sys.stderr.flush()
    if cmds is not None:
        os._exit(0)
    sys.exit(0)
