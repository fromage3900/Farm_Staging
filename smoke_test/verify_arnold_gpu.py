import argparse
import json
import os
import subprocess
import sys
import time
import traceback

os.environ.setdefault("ARNOLD_DEFAULT_DENOISER", "0")

import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds

STAGE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONVERGED_ROOT = os.path.join(STAGE_ROOT, "converged")
SMOKE_ROOT = os.path.join(STAGE_ROOT, "smoke_test")
RENDERS_GPU_LIGHT_DIR = os.path.join(SMOKE_ROOT, "renders_gpu_light")
RENDERS_GPU_SHOT_DIR = os.path.join(SMOKE_ROOT, "renders_gpu_shot")
RENDERS_CPU_SHOT_DIR = os.path.join(SMOKE_ROOT, "renders_cpu_shot")
CPU_PRESET_PATH = os.path.join(SMOKE_ROOT, "arnold_cpu_fallback.json")
LICENSE_SCENE_PATH = os.path.join(SMOKE_ROOT, "license_test_scene.ma")
PREP_INFO_PATH = os.path.join(SMOKE_ROOT, "prep_info.json")
GPU_LIGHT_JSON = os.path.join(SMOKE_ROOT, "gpu_light_result.json")
GPU_SHOT_JSON = os.path.join(SMOKE_ROOT, "gpu_shot_result.json")
CPU_SHOT_JSON = os.path.join(SMOKE_ROOT, "cpu_shot_result.json")
OIIOTOOL = r"C:\Program Files\Autodesk\Arnold\Maya2027\bin\oiiotool.exe"
PROBE_REPORT = os.path.join(STAGE_ROOT, "logs", "convergence_report.json")

CAMERA_AA = 3
DEFAULT_CAM_SHAPES = {"perspShape", "frontShape", "sideShape", "topShape", "bottomShape"}


def norm(p):
    return (p or "").replace("\\", "/")


def safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default


def choose_representative_scene():
    preferred = [
        "scenes/Spline animation/S_Scene1_JCF.mb",
        "scenes/Spline animation/S_Scene13_ENR.mb",
        "scenes/Refrences/S_OfficeScene01_AiToonShaded.mb",
        "scenes/Refrences/S_Breakroom_AiToonShaded_v002_20261203.mb",
    ]
    if os.path.isfile(PROBE_REPORT):
        with open(PROBE_REPORT, "r", encoding="utf-8") as f:
            rep = json.load(f)
        by_rel = {s["scene"]: s for s in rep.get("scenes", [])}
        for rel in preferred:
            if rel in by_rel:
                info = by_rel[rel]
                reason = (
                    f"Selected {rel}: missing={info['missing_count']}, "
                    f"total_refs={info['total_refs']}, "
                    f"aiToon_in_base={info['metadata'].get('aiToon_count', 0)}, "
                    f"cameras={len(info['metadata'].get('non_default_cameras', []))}"
                )
                return rel, reason
    return preferred[0], "Default preferred shot scene"


def ensure_arnold_nodes():
    cmds.loadPlugin("mtoa", quiet=True)
    import mtoa.core as core
    core.createOptions()
    return cmds.pluginInfo("mtoa", query=True, version=True)


def get_arnold_core_version():
    try:
        import arnold
        return arnold.AiGetVersionString()
    except Exception as exc:
        return f"unknown ({exc})"


def resolve_zips_enum_index():
    drv = "defaultArnoldDriver"
    if not cmds.objExists(drv + ".exrCompression"):
        return None, ""
    try:
        enum_list = cmds.attributeQuery("exrCompression", node=drv, listEnum=True) or []
        raw_enum = enum_list[0] if enum_list else ""
        parts = [p.strip() for p in raw_enum.split(":") if p.strip()]
        # Enum may look like "none:rle:zips:zip:piz:..." or "none=0:rle=1:..."
        for idx, part in enumerate(parts):
            label = part.split("=")[0].strip().lower()
            val = int(part.split("=")[1]) if "=" in part else idx
            if label == "zips":
                return val, raw_enum
        return 2, raw_enum
    except Exception:
        return 2, ""


def configure_exr_driver(out_prefix, width=960, height=540):
    drv = "defaultArnoldDriver"
    cmds.setAttr(drv + ".aiTranslator", "exr", type="string")
    if cmds.objExists(drv + ".halfPrecision"):
        cmds.setAttr(drv + ".halfPrecision", 1)
    if cmds.objExists(drv + ".preserveLayerName"):
        cmds.setAttr(drv + ".preserveLayerName", 0)
    zips_idx, raw_enum = resolve_zips_enum_index()
    if zips_idx is not None and cmds.objExists(drv + ".exrCompression"):
        cmds.setAttr(drv + ".exrCompression", zips_idx)
    if cmds.objExists(drv + ".outputMode"):
        safe(lambda: cmds.setAttr(drv + ".outputMode", 2))

    cmds.setAttr("defaultRenderGlobals.imageFilePrefix", out_prefix, type="string")
    cmds.setAttr("defaultRenderGlobals.animation", 1)
    cmds.setAttr("defaultRenderGlobals.putFrameBeforeExt", 1)
    cmds.setAttr("defaultRenderGlobals.periodInExt", 1)
    cmds.setAttr("defaultRenderGlobals.extensionPadding", 4)
    cmds.setAttr("defaultResolution.width", width)
    cmds.setAttr("defaultResolution.height", height)
    cmds.setAttr("defaultResolution.deviceAspectRatio", float(width) / float(height))
    return {"zips_enum_index": zips_idx, "exrCompression_enum": raw_enum}


def configure_render_options(mode="gpu"):
    opts = "defaultArnoldRenderOptions"
    for d in cmds.ls(type="aiImagerDenoiserOidn") or []:
        if "defaultArnoldDenoiser" in d and not safe(lambda n=d: cmds.referenceQuery(n, isNodeReferenced=True), False):
            safe(lambda n=d: cmds.delete(n))

    cmds.setAttr(opts + ".AASamples", CAMERA_AA)
    cmds.setAttr(opts + ".enableAdaptiveSampling", 1)
    cmds.setAttr(opts + ".AASamplesMax", 12)
    cmds.setAttr(opts + ".AAAdaptiveThreshold", 0.02)

    existing_imagers = cmds.listConnections(opts + ".imagers", source=True, destination=False, plugs=True) or []
    for idx, src_plug in enumerate(existing_imagers):
        safe(lambda p=src_plug, i=idx: cmds.disconnectAttr(p, f"{opts}.imagers[{i}]"))

    if mode == "gpu":
        cmds.setAttr(opts + ".renderDevice", 1)
        if cmds.objExists(opts + ".gpuDeviceSelection"):
            safe(lambda: cmds.setAttr(opts + ".gpuDeviceSelection", 0))
        denoiser = cmds.createNode("aiImagerDenoiserOptix", name="smoke_denoiser_optix")
        cmds.connectAttr(denoiser + ".message", opts + ".imagers[0]", force=True)
        return denoiser
    else:
        cmds.setAttr(opts + ".renderDevice", 0)
        for attr_name in ("GIDiffuseSamples", "GISpecularSamples", "GITransmissionSamples", "GISssSamples", "GIVolumeSamples"):
            if cmds.objExists(opts + "." + attr_name):
                cmds.setAttr(opts + "." + attr_name, 0)
        denoiser = cmds.createNode("aiImagerDenoiserOidn", name="smoke_denoiser_oidn")
        cmds.connectAttr(denoiser + ".message", opts + ".imagers[0]", force=True)
        return denoiser


def check_aitoon_and_contour():
    all_types = set(cmds.allNodeTypes() or [])
    has_aitoon = "aiToon" in all_types
    aitoon_nodes = cmds.ls(type="aiToon") or []
    flt = "defaultArnoldFilter"
    contour_supported = False
    if cmds.objExists(flt + ".aiTranslator"):
        try:
            cmds.setAttr(flt + ".aiTranslator", "contour", type="string")
            contour_supported = (cmds.getAttr(flt + ".aiTranslator") == "contour")
            if cmds.objExists(flt + ".width"):
                cmds.setAttr(flt + ".width", 1.65)
        except Exception:
            contour_supported = False
    return {
        "aiToon_node_type_present": has_aitoon,
        "aiToon_scene_count": len(aitoon_nodes),
        "contour_filter_present": contour_supported,
        "defaultArnoldFilter_translator_after": safe(lambda: cmds.getAttr(flt + ".aiTranslator"), ""),
        "gpu_toon_note": "GPU toon is direct lighting only - no GI bounce/reflections.",
    }


def inspect_exr(path):
    info = {
        "path": norm(path),
        "exists": os.path.isfile(path),
        "size_bytes": os.path.getsize(path) if os.path.isfile(path) else 0,
        "magic_ok": False,
        "oiiotool_exit": None,
        "oiiotool_info": "",
    }
    if not info["exists"] or info["size_bytes"] < 8:
        return info
    with open(path, "rb") as f:
        magic = f.read(4)
    info["magic_ok"] = (magic == b"\x76\x2f\x31\x01")
    if os.path.isfile(OIIOTOOL):
        proc = subprocess.run([OIIOTOOL, "--info", "-v", path], capture_output=True, text=True)
        info["oiiotool_exit"] = proc.returncode
        info["oiiotool_info"] = ((proc.stdout or "") + (proc.stderr or "")).strip()[:1200]
    return info


def pick_shot_camera():
    local_cams = []
    ref_cams = []
    for cshape in cmds.ls(type="camera", long=True) or []:
        short = cshape.split("|")[-1].split(":")[-1]
        if short in DEFAULT_CAM_SHAPES:
            continue
        is_ref = bool(safe(lambda c=cshape: cmds.referenceQuery(c, isNodeReferenced=True), False))
        rend = bool(safe(lambda c=cshape: cmds.getAttr(c + ".renderable"), False))
        (ref_cams if is_ref else local_cams).append((not rend, cshape, short))

    local_cams.sort()
    ref_cams.sort()
    chosen = local_cams[0][1] if local_cams else (ref_cams[0][1] if ref_cams else "|persp|perspShape")

    for cshape in cmds.ls(type="camera", long=True) or []:
        safe(lambda c=cshape: cmds.setAttr(c + ".renderable", 1 if c == chosen else 0))
    return chosen


def resolve_missing_refs_in_memory():
    repathed = []
    ref_dir = os.path.join(CONVERGED_ROOT, "scenes", "Refrences")
    for ref in cmds.ls(references=True, long=True) or []:
        if ref.endswith("sharedReferenceNode") or "_UNKNOWN_REF_NODE_" in ref:
            continue
        loaded = safe(lambda r=ref: cmds.referenceQuery(r, isLoaded=True), True)
        fn = safe(lambda r=ref: cmds.referenceQuery(r, filename=True, withoutCopyNumber=True), "")
        if not loaded or (fn and not os.path.isfile(fn)):
            bname = os.path.basename(fn or "")
            cand = os.path.join(ref_dir, bname) if bname else ""
            if cand and os.path.isfile(cand):
                try:
                    cmds.file(cand, loadReference=ref)
                    repathed.append({"ref": ref, "from": fn, "to": norm(cand)})
                except Exception as exc:
                    repathed.append({"ref": ref, "from": fn, "error": str(exc)})
    return repathed


def setup_smoke_render_layers():
    import maya.app.renderSetup.model.renderSetup as renderSetup
    rs = renderSetup.instance()
    try:
        rs.clearAll()
    except Exception:
        pass

    all_meshes = cmds.ls(type="mesh", long=True) or []
    set_transforms = set()
    chr_transforms = set()
    floor_shapes = []
    for m in all_meshes:
        low = m.lower()
        parents = cmds.listRelatives(m, parent=True, fullPath=True) or []
        tr = parents[0] if parents else m
        if any(tok in low for tok in ("c_guy", "dana", "albert", "sam_rig", "c_spider")):
            chr_transforms.add(tr)
        else:
            set_transforms.add(tr)
            if any(f in low for f in ("floor", "ground", "pplane")):
                floor_shapes.append(m)

    proxy_created = False
    if not chr_transforms:
        sph = cmds.polySphere(name="CHR_SmokeProxy", radius=50)[0]
        cmds.move(0, 50, 0, sph)
        chr_transforms.add("|" + sph)
        proxy_created = True

    matte_sg = None
    if floor_shapes:
        sm = cmds.shadingNode("aiShadowMatte", asShader=True, name="smoke_aiShadowMatte")
        matte_sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name="smoke_aiShadowMatteSG")
        cmds.connectAttr(sm + ".outColor", matte_sg + ".surfaceShader", force=True)

    bg_layer = rs.createRenderLayer("BG_Set")
    bg_col = bg_layer.createCollection("set_geo")
    bg_col.getSelector().setPattern("S_*:*")
    if set_transforms:
        bg_col.getSelector().staticSelection.set(sorted(set_transforms))

    chr_layer = rs.createRenderLayer("CHR_Beauty")
    chr_col = chr_layer.createCollection("chr_geo")
    chr_col.getSelector().setPattern("C_*:*")
    if chr_transforms:
        chr_col.getSelector().staticSelection.set(sorted(chr_transforms))

    if set_transforms:
        set_col = chr_layer.createCollection("set_matte_holdout")
        set_col.getSelector().staticSelection.set(sorted(set_transforms))
        set_shapes = []
        for t in set_transforms:
            set_shapes.extend(cmds.listRelatives(t, shapes=True, fullPath=True, type="mesh") or [])
        if set_shapes:
            pv_col = chr_layer.createCollection("set_primary_vis_off")
            pv_col.getSelector().staticSelection.set(sorted(set(set_shapes)))
            pv_ov = pv_col.createAbsoluteOverride(sorted(set(set_shapes))[0], "primaryVisibility")
            pv_ov.setAttrValue(0)
        if matte_sg and floor_shapes:
            fl_col = chr_layer.createCollection("floor_shadow_matte")
            fl_col.getSelector().staticSelection.set(sorted(set(floor_shapes)))
            sh_ov = fl_col.createOverride("floor_matte_mat", "materialOverride")
            sh_ov.setMaterial(matte_sg)

    return {
        "set_transforms_count": len(set_transforms),
        "chr_transforms_count": len(chr_transforms),
        "floor_shapes_count": len(floor_shapes),
        "chr_proxy_created": proxy_created,
        "layers": ["BG_Set", "CHR_Beauty"],
    }


def render_layers_smoke(out_root, cam_shape, width=960, height=540, frame=1):
    import maya.app.renderSetup.model.renderSetup as renderSetup
    rs = renderSetup.instance()
    os.makedirs(out_root, exist_ok=True)
    cmds.workspace(fileRule=["images", norm(out_root)])
    outputs = {}
    for layer_name in ("BG_Set", "CHR_Beauty"):
        layer = rs.getRenderLayer(layer_name)
        rs.switchToLayer(layer)
        prefix = f"smoke_{layer_name}"
        cmds.setAttr("defaultRenderGlobals.imageFilePrefix", prefix, type="string")
        cmds.setAttr("defaultRenderGlobals.startFrame", frame)
        cmds.setAttr("defaultRenderGlobals.endFrame", frame)
        cmds.currentTime(frame, edit=True)
        for r, _, fs in os.walk(out_root):
            for fn in fs:
                if prefix in fn and fn.lower().endswith(".exr"):
                    safe(lambda p=os.path.join(r, fn): os.remove(p))
        t0 = time.time()
        cmds.arnoldRender(cam=cam_shape)
        dt = round(time.time() - t0, 3)

        found = None
        for root_d, _, files in os.walk(out_root):
            for fn in sorted(files):
                if prefix in fn and fn.lower().endswith(".exr"):
                    found = os.path.join(root_d, fn)
                    break
            if found:
                break
        exr_info = inspect_exr(found) if found else {"path": "", "exists": False, "size_bytes": 0, "magic_ok": False}
        exr_info["sec_per_frame"] = dt
        outputs[layer_name] = exr_info
    return outputs


def mode_prep():
    os.makedirs(SMOKE_ROOT, exist_ok=True)
    mtoa_ver = ensure_arnold_nodes()
    arnold_core_ver = get_arnold_core_version()
    zips_idx, raw_enum = resolve_zips_enum_index()

    preset = {
        "preset_name": "Film304_Arnold_CPU_Fallback",
        "arnold_render_options": {
            "renderDevice": 0,
            "AASamples": CAMERA_AA,
            "enableAdaptiveSampling": 1,
            "AASamplesMax": 12,
            "AAAdaptiveThreshold": 0.02,
            "GIDiffuseSamples": 0,
            "GISpecularSamples": 0,
            "GITransmissionSamples": 0,
            "GISssSamples": 0,
            "GIVolumeSamples": 0,
        },
        "denoiser": {
            "node_type": "aiImagerDenoiserOidn",
            "alias": "denoiser_oidn",
            "disable_default_arnold_denoiser": True,
        },
        "driver": {
            "aiTranslator": "exr",
            "halfPrecision": 1,
            "exrCompression_zips_index": zips_idx,
            "exrCompression_enum": raw_enum,
            "rgba": True,
            "preserveLayerName": 0,
        },
        "notes": "Direct lighting only (GI samples = 0) for fast CPU fallback on machines with driver < 591.28 or VRAM constraints.",
    }
    with open(CPU_PRESET_PATH, "w", encoding="utf-8") as f:
        json.dump(preset, f, indent=2)

    # Create lightweight aiToon license/GPU baseline scene
    cmds.file(new=True, force=True)
    ensure_arnold_nodes()
    cube = cmds.polyCube(name="LicenseTestGeo")[0]
    cmds.move(0, 1, 0, cube)
    plane = cmds.polyPlane(name="LicenseTestGround", width=8, height=8)[0]
    toon = cmds.shadingNode("aiToon", asShader=True, name="test_aiToon")
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name="test_aiToonSG")
    cmds.connectAttr(toon + ".outColor", sg + ".surfaceShader", force=True)
    cmds.sets(cube, edit=True, forceElement=sg)
    light = cmds.directionalLight(intensity=2.0)
    cmds.rotate(-45, 30, 0, light)
    cam_tr = cmds.camera(name="testCam")[0]
    cam_sh = cmds.listRelatives(cam_tr, shapes=True, fullPath=True)[0]
    cmds.move(4, 3, 5, cam_tr)
    cmds.viewPlace(cam_tr, lookAt=(0, 0.8, 0)) if hasattr(cmds, "viewPlace") else cmds.aimConstraint(cube, cam_tr)
    for c in cmds.ls(type="camera", long=True) or []:
        safe(lambda cs=c: cmds.setAttr(cs + ".renderable", 1 if cs == cam_sh else 0))

    configure_render_options(mode="cpu")
    configure_exr_driver("license_test", width=320, height=180)
    toon_info = check_aitoon_and_contour()
    cmds.setAttr("defaultRenderGlobals.startFrame", 1)
    cmds.setAttr("defaultRenderGlobals.endFrame", 1)
    cmds.file(rename=norm(LICENSE_SCENE_PATH))
    cmds.file(save=True, type="mayaAscii", force=True)

    prep_info = {
        "mtoa_version": mtoa_ver,
        "arnold_core_version": arnold_core_ver,
        "zips_enum_index": zips_idx,
        "exrCompression_enum": raw_enum,
        "toon_and_contour": toon_info,
        "cpu_preset_path": norm(CPU_PRESET_PATH),
        "license_scene_path": norm(LICENSE_SCENE_PATH),
    }
    with open(PREP_INFO_PATH, "w", encoding="utf-8") as f:
        json.dump(prep_info, f, indent=2)
    print("MODE_PREP_COMPLETE", json.dumps(prep_info), flush=True)


def mode_gpu_light():
    mtoa_ver = ensure_arnold_nodes()
    arnold_core_ver = get_arnold_core_version()
    cmds.file(norm(LICENSE_SCENE_PATH), open=True, force=True)
    cmds.workspace(fileRule=["images", norm(RENDERS_GPU_LIGHT_DIR)])
    os.makedirs(RENDERS_GPU_LIGHT_DIR, exist_ok=True)

    cam_sh = pick_shot_camera()
    drv_info = configure_exr_driver("smoke_gpu_light", width=320, height=180)
    configure_render_options(mode="gpu")
    toon_info = check_aitoon_and_contour()
    cmds.currentTime(1, edit=True)
    t0 = time.time()
    cmds.arnoldRender(cam=cam_sh)
    dt = round(time.time() - t0, 3)

    found = None
    for r, _, fs in os.walk(RENDERS_GPU_LIGHT_DIR):
        for fn in sorted(fs):
            if "smoke_gpu_light" in fn and fn.lower().endswith(".exr"):
                found = os.path.join(r, fn)
                break
        if found:
            break
    exr = inspect_exr(found) if found else {"path": "", "exists": False, "size_bytes": 0, "magic_ok": False}
    exr["sec_per_frame"] = dt
    res = {
        "mode": "gpu_light",
        "mtoa_version": mtoa_ver,
        "arnold_core_version": arnold_core_ver,
        "driver_config": drv_info,
        "toon_and_contour": toon_info,
        "ok": bool(exr.get("exists") and exr.get("size_bytes", 0) > 0 and exr.get("magic_ok")),
        "exr": exr,
    }
    with open(GPU_LIGHT_JSON, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)
    print("MODE_GPU_LIGHT_COMPLETE", json.dumps(res), flush=True)


def mode_shot(device_mode):
    mtoa_ver = ensure_arnold_nodes()
    arnold_core_ver = get_arnold_core_version()
    rel_scene, reason = choose_representative_scene()
    abs_scene = os.path.join(CONVERGED_ROOT, rel_scene.replace("/", os.sep))

    cmds.file(new=True, force=True)
    cmds.workspace(norm(CONVERGED_ROOT), openWorkspace=True)
    cmds.file(norm(abs_scene), open=True, force=True, ignoreVersion=True)

    in_mem_repath = resolve_missing_refs_in_memory()
    cam_shape = pick_shot_camera()
    toon_info = check_aitoon_and_contour()
    layer_info = setup_smoke_render_layers()

    drv_info = configure_exr_driver("smoke_<RenderLayer>", width=960, height=540)
    configure_render_options(mode=device_mode)

    out_dir = RENDERS_GPU_SHOT_DIR if device_mode == "gpu" else RENDERS_CPU_SHOT_DIR
    out_json = GPU_SHOT_JSON if device_mode == "gpu" else CPU_SHOT_JSON

    renders = render_layers_smoke(out_dir, cam_shape, width=960, height=540, frame=1)
    ok = all(v.get("exists") and v.get("size_bytes", 0) > 0 and v.get("magic_ok") for v in renders.values())
    res = {
        "mode": f"{device_mode}_shot",
        "mtoa_version": mtoa_ver,
        "arnold_core_version": arnold_core_ver,
        "selected_scene": rel_scene,
        "selection_reason": reason,
        "in_memory_ref_repaths_for_smoke": in_mem_repath,
        "camera_used": cam_shape,
        "driver_config": drv_info,
        "toon_and_contour": toon_info,
        "render_layers_setup": layer_info,
        "ok": ok,
        "renders": renders,
    }
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)
    print(f"MODE_{device_mode.upper()}_SHOT_COMPLETE", json.dumps(res), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", required=True, choices=["prep", "gpu_light", "gpu_shot", "cpu_shot"])
    args = parser.parse_args()
    if args.mode == "prep":
        mode_prep()
    elif args.mode == "gpu_light":
        mode_gpu_light()
    elif args.mode == "gpu_shot":
        mode_shot("gpu")
    elif args.mode == "cpu_shot":
        mode_shot("cpu")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(1)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)
