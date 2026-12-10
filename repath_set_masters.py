import json
import os
import re
import sys
import traceback

os.environ.setdefault("ARNOLD_DEFAULT_DENOISER", "0")

import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds

STAGE_ROOT = os.path.dirname(os.path.abspath(__file__))
CONVERGED_ROOT = os.path.join(STAGE_ROOT, "converged")
COPIES_JSON = os.path.join(STAGE_ROOT, "logs", "remediation_copies.json")
OUT_JSON = os.path.join(STAGE_ROOT, "logs", "remediation_actions.json")

SET_MASTERS = [
    r"scenes/Refrences/S_Breakroom_AiToonShaded_v002_20261203.mb",
    r"scenes/Refrences/S_OfficeScene01_AiToonShaded.mb",
]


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


def build_converged_index():
    si_idx = {}
    si_root = os.path.join(CONVERGED_ROOT, "sourceimages")
    for r, ds, fs in os.walk(si_root):
        if ".mayaswatches" in r.lower():
            continue
        for fn in fs:
            if fn.lower().endswith(".swatch"):
                continue
            fp = os.path.join(r, fn)
            rel = norm(os.path.relpath(fp, CONVERGED_ROOT))
            si_idx.setdefault(fn.lower(), []).append(rel)

    ref_idx = {}
    for sub in ("references", os.path.join("scenes", "Refrences")):
        sr = os.path.join(CONVERGED_ROOT, sub)
        if not os.path.isdir(sr):
            continue
        for r, ds, fs in os.walk(sr):
            if ".mayaswatches" in r.lower():
                continue
            for fn in fs:
                if fn.lower().endswith((".ma", ".mb", ".fbx")):
                    fp = os.path.join(r, fn)
                    rel = norm(os.path.relpath(fp, CONVERGED_ROOT))
                    ref_idx.setdefault(fn.lower(), []).append(rel)
    return si_idx, ref_idx


def pick_best(cands, prefer_prefixes):
    if not cands:
        return None
    if len(cands) == 1:
        return cands[0]
    for pref in prefer_prefixes:
        hits = [c for c in cands if c.lower().startswith(pref)]
        if hits:
            return sorted(hits, key=len)[0]
    return sorted(cands, key=len)[0]


def repath_master(rel_scene, si_idx, ref_idx):
    abs_scene = os.path.join(CONVERGED_ROOT, rel_scene.replace("/", os.sep))
    cmds.file(new=True, force=True)
    cmds.workspace(norm(CONVERGED_ROOT), openWorkspace=True)
    cmds.loadPlugin("mtoa", quiet=True)
    cmds.file(norm(abs_scene), open=True, force=True, ignoreVersion=True)

    prefer_tex = (
        ("sourceimages/office/", "sourceimages/textures/", "sourceimages/")
        if "OfficeScene01" in rel_scene
        else ("sourceimages/textures/", "sourceimages/breakroom/", "sourceimages/")
    )

    repathed_files = 0
    already_ok = 0
    unfound_files = []
    skipped_locked_or_ref = []

    for node in cmds.ls(type="file", long=True) or []:
        raw = safe(lambda n=node: cmds.getAttr(n + ".fileTextureName"), "") or ""
        if not raw:
            continue
        # Check if already relative and resolves directly inside converged
        if not is_abs(raw) and os.path.isfile(os.path.join(CONVERGED_ROOT, norm(raw).replace("/", os.sep))):
            already_ok += 1
            continue
        bn = os.path.basename(norm(raw)).lower()
        cands = si_idx.get(bn, [])
        best = pick_best(cands, prefer_tex)
        if best:
            try:
                cmds.setAttr(node + ".fileTextureName", best, type="string")
                repathed_files += 1
            except Exception as exc:
                skipped_locked_or_ref.append({"node": node, "raw": raw, "error": str(exc)})
        else:
            unfound_files.append({"node": node, "raw": raw})

    repathed_refs = []
    unfound_refs = []
    for ref in cmds.ls(references=True, long=True) or []:
        if ref.endswith("sharedReferenceNode") or "_UNKNOWN_REF_NODE_" in ref:
            continue
        raw = safe(lambda r=ref: cmds.referenceQuery(r, filename=True, unresolvedName=True, withoutCopyNumber=True), "") or ""
        if raw and not is_abs(raw) and os.path.isfile(os.path.join(CONVERGED_ROOT, norm(raw).replace("/", os.sep))):
            continue
        bn = os.path.basename(norm(raw)).lower()
        cands = ref_idx.get(bn, [])
        best = pick_best(cands, ("references/", "scenes/refrences/"))
        if best:
            abs_best = norm(os.path.join(CONVERGED_ROOT, best.replace("/", os.sep)))
            try:
                cmds.file(abs_best, loadReference=ref)
                repathed_refs.append({"ref": ref, "from": raw, "to": best})
            except Exception as exc:
                repathed_refs.append({"ref": ref, "from": raw, "to": best, "error": str(exc)})
        else:
            unfound_refs.append({"ref": ref, "raw": raw})

    # Also enforce fast-toon safe flags & Bifrost mute + remove duplicate defaultArnoldDenoiser
    if cmds.objExists("defaultArnoldRenderOptions"):
        for a, v in (("ignoreDisplacement", 1), ("autoTx", 0)):
            if cmds.objExists("defaultArnoldRenderOptions." + a):
                safe(lambda an=a, val=v: cmds.setAttr("defaultArnoldRenderOptions." + an, val))

    for d in cmds.ls(type="aiImagerDenoiserOidn", long=True) or []:
        short = d.split("|")[-1].split(":")[-1]
        if "defaultArnoldDenoiser" in short and not safe(lambda n=d: cmds.referenceQuery(n, isNodeReferenced=True), False):
            safe(lambda n=d: cmds.delete(n))

    muted_bifrost = []
    for bnode in ("|GRP_Bifrost_FX", "|GRP_Bifrost_FX|BIF_DustMotes", "|GRP_Bifrost_FX|BIF_DustMotes|BIF_DustMotesShape", "|GRP_Bifrost_FX|BIF_DustSource_Geo"):
        if cmds.objExists(bnode):
            for attr in ("visibility", "lodVisibility", "primaryVisibility"):
                plug = f"{bnode}.{attr}"
                if cmds.objExists(plug):
                    safe(lambda p=plug: cmds.setAttr(p, 0))
            muted_bifrost.append(bnode)

    cmds.file(save=True, force=True)
    return {
        "scene": rel_scene,
        "repathed_files": repathed_files,
        "already_ok_files": already_ok,
        "unfound_files_count": len(unfound_files),
        "unfound_files_sample": unfound_files[:15],
        "skipped_locked_or_ref_count": len(skipped_locked_or_ref),
        "repathed_refs": repathed_refs,
        "unfound_refs": unfound_refs,
        "muted_bifrost": muted_bifrost,
        "saved_size_bytes": os.path.getsize(abs_scene),
    }


def main():
    si_idx, ref_idx = build_converged_index()
    copies = {}
    if os.path.isfile(COPIES_JSON):
        with open(COPIES_JSON, "r", encoding="utf-8") as f:
            copies = json.load(f)

    master_reports = []
    for rel in SET_MASTERS:
        print("REPATHING_MASTER:", rel, flush=True)
        master_reports.append(repath_master(rel, si_idx, ref_idx))

    out = {"copies": copies, "set_masters": master_reports}
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print("REPATH_SET_MASTERS_DONE", json.dumps(master_reports), flush=True)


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
