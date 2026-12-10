"""Generalized Per-Shot Portability & Overnight Production Gate (+ --autofix Repather).

Usage:
  mayapy.exe verify_shot_portable.py --scene <shot.mb|.ma> --project <project_root> [--report <out.json>] [--autofix --out <repaired.mb|.ma>]
"""
import argparse
import glob
import json
import os
import re
import sys
import traceback

os.environ.setdefault("ARNOLD_DEFAULT_DENOISER", "0")

import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds

DEFAULT_CAMS = {"perspShape", "frontShape", "sideShape", "topShape", "bottomShape"}
UDIM_TOKEN_RE = re.compile(r"(<UDIM>|<udim>|%\(UDIM\)d)", re.IGNORECASE)
UDIM_DIGIT_RE = re.compile(r"([._])(1[0-9]{3})([._])")


def norm(p):
    return (p or "").replace("\\", "/").strip()


def is_abs(p):
    p = norm(p)
    return bool(re.match(r"^[A-Za-z]:(/|$)", p)) or p.startswith("//")


def safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default


def index_project_files(project_root):
    by_name = {}
    skip_dirs = {".git", ".mayaswatches", "autosave", "__pycache__", "tmp", "images", "renders"}
    for r, ds, fs in os.walk(project_root):
        ds[:] = [d for d in ds if d.lower() not in skip_dirs]
        for fn in fs:
            if fn.lower().endswith((".swatch", ".tmp")):
                continue
            fp = os.path.join(r, fn)
            rel = norm(os.path.relpath(fp, project_root))
            by_name.setdefault(fn.lower(), []).append(rel)
    return by_name


def resolve_rel(project_root, raw_path):
    rp = norm(raw_path)
    if not rp or is_abs(rp):
        return None
    for cand in (
        os.path.join(project_root, rp.replace("/", os.sep)),
        os.path.join(project_root, "sourceimages", os.path.basename(rp)),
        os.path.join(project_root, "textures", os.path.basename(rp)),
    ):
        if UDIM_TOKEN_RE.search(cand):
            pat = UDIM_TOKEN_RE.sub("[0-9][0-9][0-9][0-9]", cand)
            hits = glob.glob(pat)
            if hits:
                return norm(hits[0])
        if os.path.isfile(cand):
            return norm(cand)
    return None


def pick_best_rel(cands, prefer_dirs):
    if not cands:
        return None
    if len(cands) == 1:
        return cands[0]
    for pref in prefer_dirs:
        matches = [c for c in cands if c.lower().startswith(pref)]
        if len(matches) == 1:
            return matches[0]
        if matches:
            return sorted(matches, key=len)[0]
    return sorted(cands, key=len)[0]


def autofix_scene(project_root, out_scene, report):
    idx = index_project_files(project_root)
    fixes = {"repathed_files": [], "repathed_refs": [], "muted_bifrost": [], "removed_default_denoiser": [], "aovs_added": [], "render_range_updated": False}

    # 1. Repath file nodes cleanly using relative paths under project_root
    for node in cmds.ls(type="file", long=True) or []:
        if safe(lambda n=node: cmds.referenceQuery(n, isNodeReferenced=True), False):
            continue
        raw = safe(lambda n=node: cmds.getAttr(n + ".fileTextureName"), "")
        if not raw:
            continue
        if not is_abs(raw) and resolve_rel(project_root, raw):
            continue
        bn = os.path.basename(norm(raw)).lower()
        cands = idx.get(bn, [])
        best = pick_best_rel(cands, ("textures/", "sourceimages/", "sourceimages/office/", "sourceimages/textures/"))
        if best:
            cmds.setAttr(node + ".fileTextureName", best, type="string")
            fixes["repathed_files"].append({"node": node, "from": raw, "to": best})

    # 2. Repath escaped/missing references
    for ref in cmds.ls(references=True, long=True) or []:
        if ref.endswith("sharedReferenceNode") or "_UNKNOWN_REF_NODE_" in ref:
            continue
        raw = safe(lambda r=ref: cmds.referenceQuery(r, filename=True, unresolvedName=True, withoutCopyNumber=True), "")
        if raw and not is_abs(raw) and os.path.isfile(os.path.join(project_root, raw.replace("/", os.sep))):
            continue
        bn = os.path.basename(norm(raw)).lower()
        cands = idx.get(bn, [])
        best = pick_best_rel(cands, ("scenes/refrences/canonical/", "scenes/refrences/", "references/", "scenes/"))
        if best:
            abs_best = norm(os.path.join(project_root, best.replace("/", os.sep)))
            try:
                cmds.file(abs_best, loadReference=ref)
                fixes["repathed_refs"].append({"ref": ref, "from": raw, "to": best})
            except Exception as exc:
                fixes["repathed_refs"].append({"ref": ref, "from": raw, "error": str(exc)})

    # 3. Mute Bifrost dust motes
    for node in ("|GRP_Bifrost_FX", "|GRP_Bifrost_FX|BIF_DustMotes", "|GRP_Bifrost_FX|BIF_DustMotes|BIF_DustMotesShape", "|GRP_Bifrost_FX|BIF_DustSource_Geo"):
        if cmds.objExists(node):
            for attr in ("visibility", "lodVisibility", "primaryVisibility"):
                plug = f"{node}.{attr}"
                if cmds.objExists(plug):
                    safe(lambda p=plug: cmds.setAttr(p, 0))
            fixes["muted_bifrost"].append(node)

    # 4. Remove duplicate local defaultArnoldDenoiser
    for d in cmds.ls(type="aiImagerDenoiserOidn", long=True) or []:
        short = d.split("|")[-1].split(":")[-1]
        if "defaultArnoldDenoiser" in short and not safe(lambda n=d: cmds.referenceQuery(n, isNodeReferenced=True), False):
            safe(lambda n=d: cmds.delete(n))
            fixes["removed_default_denoiser"].append(d)

    # 5. Fast-toon safety flags
    if cmds.objExists("defaultArnoldRenderOptions"):
        for a, v in (("ignoreDisplacement", 1), ("ignoreSss", 1), ("autoTx", 0)):
            if cmds.objExists("defaultArnoldRenderOptions." + a):
                safe(lambda an=a, val=v: cmds.setAttr("defaultArnoldRenderOptions." + an, val))

    # 6. Align stale 1..10 render range to playback range
    pmin = safe(lambda: cmds.playbackOptions(query=True, minTime=True))
    pmax = safe(lambda: cmds.playbackOptions(query=True, maxTime=True))
    rmin = safe(lambda: cmds.getAttr("defaultRenderGlobals.startFrame"))
    rmax = safe(lambda: cmds.getAttr("defaultRenderGlobals.endFrame"))
    if pmin is not None and pmax is not None and pmax > pmin and (rmin == 1.0 and rmax == 10.0 and (pmax - pmin) > 9.0):
        cmds.setAttr("defaultRenderGlobals.startFrame", round(pmin))
        cmds.setAttr("defaultRenderGlobals.endFrame", round(pmax))
        fixes["render_range_updated"] = [round(pmin), round(pmax)]

    # 7. Ensure local Cryptomatte & RGBA/Z AOVs
    try:
        import mtoa.aovs as aovs
        iface = aovs.AOVInterface()
        for name in ("RGBA", "Z", "crypto_material", "crypto_object"):
            found_local = False
            for ex in iface.getAOVs(include=[name]):
                if not safe(lambda n=ex.node: cmds.referenceQuery(n, isNodeReferenced=True), False):
                    found_local = True
                    break
            if not found_local:
                sh = "cryptomatte" if name.startswith("crypto_") else None
                iface.addAOV(name, aovShader=sh)
                fixes["aovs_added"].append(name)
    except Exception as exc:
        fixes["aov_error"] = str(exc)

    os.makedirs(os.path.dirname(os.path.abspath(out_scene)), exist_ok=True)
    ext = os.path.splitext(out_scene)[1].lower()
    ftype = "mayaAscii" if ext == ".ma" else "mayaBinary"
    cmds.file(rename=norm(out_scene))
    cmds.file(save=True, type=ftype, force=True)
    report["autofix"] = fixes


def audit_scene(scene_path, project_root, allow_unknown=False):
    ws_ok = os.path.isfile(os.path.join(project_root, "workspace.mel"))
    cmds.file(new=True, force=True)
    cmds.workspace(norm(project_root), openWorkspace=True)
    cmds.loadPlugin("mtoa", quiet=True)
    cmds.file(norm(scene_path), open=True, force=True, ignoreVersion=True)

    return _collect_audit(scene_path, project_root, ws_ok, allow_unknown)


def _collect_audit(scene_path, project_root, ws_ok, allow_unknown=False):
    try:
        cmds.filePathEditor(refresh=True)
        fpe_unresolved = cmds.filePathEditor(query=True, listFiles="", unresolved=True) or []
    except Exception as exc:
        fpe_unresolved = [str(exc)]

    abs_tex = []
    miss_tex = []
    rel_tex = 0
    for node in cmds.ls(type="file", long=True) or []:
        p = safe(lambda n=node: cmds.getAttr(n + ".fileTextureName"), "") or ""
        if not p:
            continue
        if is_abs(p):
            abs_tex.append({"node": node, "path": p})
        elif resolve_rel(project_root, p) is None:
            miss_tex.append({"node": node, "path": p})
        else:
            rel_tex += 1

    bad_refs = []
    total_refs = 0
    for ref in cmds.ls(references=True, long=True) or []:
        if ref.endswith("sharedReferenceNode") or "_UNKNOWN_REF_NODE_" in ref:
            continue
        total_refs += 1
        unres = safe(lambda r=ref: cmds.referenceQuery(r, filename=True, unresolvedName=True, withoutCopyNumber=True), "")
        loaded = bool(safe(lambda r=ref: cmds.referenceQuery(r, isLoaded=True), False))
        if not loaded or is_abs(unres):
            bad_refs.append({"ref": ref, "path": unres, "loaded": loaded, "absolute": is_abs(unres)})

    unknowns = cmds.ls(type="unknown", long=True) or []
    flt = safe(lambda: cmds.getAttr("defaultArnoldFilter.aiTranslator"), "")
    dup_denoisers = [d for d in (cmds.ls(type="aiImagerDenoiserOidn", long=True) or []) if "defaultArnoldDenoiser" in d and not safe(lambda n=d: cmds.referenceQuery(n, isNodeReferenced=True), False)]

    bifrost_nodes = []
    bifrost_unmuted = []
    for m in cmds.ls(type="bifrostGraphShape", long=True) or []:
        vis = safe(lambda n=m: bool(cmds.getAttr(n + ".visibility")), True)
        parents = cmds.listRelatives(m, parent=True, fullPath=True) or []
        pvis = safe(lambda: bool(cmds.getAttr(parents[0] + ".visibility")), True) if parents else True
        grp_vis = safe(lambda: bool(cmds.getAttr("|GRP_Bifrost_FX.visibility")), True) if cmds.objExists("|GRP_Bifrost_FX") else True
        effective_vis = vis and pvis and grp_vis
        bifrost_nodes.append({"shape": m, "effective_visible": effective_vis})
        if effective_vis:
            bifrost_unmuted.append(m)

    local_aovs = set()
    for aov in cmds.ls(type="aiAOV", long=True) or []:
        if safe(lambda n=aov: not cmds.referenceQuery(n, isNodeReferenced=True), True):
            nm = safe(lambda n=aov: cmds.getAttr(n + ".name"), "")
            en = safe(lambda n=aov: bool(cmds.getAttr(n + ".enabled")), True)
            if nm and en:
                local_aovs.add(nm)

    rend_cams = []
    for cs in cmds.ls(type="camera", long=True) or []:
        if safe(lambda c=cs: bool(cmds.getAttr(c + ".renderable")), False):
            rend_cams.append(cs.split("|")[-1].split(":")[-1])

    pmin = safe(lambda: cmds.playbackOptions(query=True, minTime=True))
    pmax = safe(lambda: cmds.playbackOptions(query=True, maxTime=True))
    rmin = safe(lambda: cmds.getAttr("defaultRenderGlobals.startFrame"))
    rmax = safe(lambda: cmds.getAttr("defaultRenderGlobals.endFrame"))
    p_span = int(round(pmax - pmin)) + 1 if (pmin is not None and pmax is not None and pmax >= pmin) else 0
    r_span = int(round(rmax - rmin)) + 1 if (rmin is not None and rmax is not None and rmax >= rmin) else 0
    range_stale = (rmin == 1.0 and rmax == 10.0 and p_span > 10)

    gates = {
        "workspace_mel": ws_ok,
        "zero_abs_textures": len(abs_tex) == 0,
        "zero_missing_textures": len(miss_tex) == 0,
        "zero_bad_refs": len(bad_refs) == 0,
        "zero_fpe_unresolved": len(fpe_unresolved) == 0,
        "zero_unknown_nodes": True if allow_unknown else (len(unknowns) == 0),
        "contour_filter_active": flt == "contour",
        "no_duplicate_default_denoiser": len(dup_denoisers) == 0,
        "bifrost_dust_muted": len(bifrost_unmuted) == 0,
        "local_crypto_aovs_present": {"crypto_object", "crypto_material", "RGBA"}.issubset(local_aovs),
        "single_nondefault_renderable_cam": len(rend_cams) == 1 and (rend_cams[0] not in DEFAULT_CAMS),
        "render_range_not_stale_1_10": not range_stale,
    }
    return {
        "scene": norm(scene_path),
        "project": norm(project_root),
        "all_pass": all(gates.values()),
        "gates": gates,
        "counts": {
            "relative_textures": rel_tex,
            "absolute_textures": len(abs_tex),
            "missing_textures": len(miss_tex),
            "total_refs": total_refs,
            "bad_refs": len(bad_refs),
            "file_path_editor_unresolved": len(fpe_unresolved),
            "unknown_nodes": len(unknowns),
            "duplicate_default_denoiser": len(dup_denoisers),
            "bifrost_unmuted": len(bifrost_unmuted),
            "playback_frames": p_span,
            "render_frames": r_span,
        },
        "local_aovs": sorted(local_aovs),
        "renderable_cameras": rend_cams,
        "abs_tex_sample": abs_tex[:10],
        "miss_tex_sample": miss_tex[:10],
        "bad_refs_sample": bad_refs[:10],
        "fpe_unresolved_sample": fpe_unresolved[:10],
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--scene", required=True)
    p.add_argument("--project", required=True)
    p.add_argument("--report", default="")
    p.add_argument("--autofix", action="store_true")
    p.add_argument("--out", default="")
    p.add_argument("--allow-unknown", action="store_true")
    args = p.parse_args()

    scene = os.path.abspath(args.scene)
    project = os.path.abspath(args.project)
    res = audit_scene(scene, project, allow_unknown=args.allow_unknown)

    if args.autofix:
        if not args.out or os.path.normcase(os.path.abspath(args.out)) == os.path.normcase(scene):
            raise RuntimeError("--autofix requires --out pointing to a different derivative path.")
        autofix_scene(project, os.path.abspath(args.out), res)
        res["post_autofix"] = audit_scene(os.path.abspath(args.out), project, allow_unknown=args.allow_unknown)

    if args.report:
        os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2)

    print("PORTABILITY_GATE", json.dumps({
        "scene": res["scene"],
        "all_pass": res["all_pass"],
        "failed_gates": [k for k, v in res["gates"].items() if not v],
        "counts": res["counts"],
    }), flush=True)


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
