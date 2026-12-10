import argparse
import glob
import json
import os
import re
import sys
import time
import traceback

os.environ.setdefault("ARNOLD_DEFAULT_DENOISER", "0")

import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds

STAGE_ROOT = os.path.dirname(os.path.abspath(__file__))
CONVERGED_ROOT = os.path.join(STAGE_ROOT, "converged")
SCENES_ROOT = os.path.join(CONVERGED_ROOT, "scenes")
LOGS_DIR = os.path.join(STAGE_ROOT, "logs")
REPORT_JSON = os.path.join(LOGS_DIR, "convergence_report.json")
SUMMARY_MD = os.path.join(LOGS_DIR, "convergence_summary.md")

SEARCH_ROOTS = [
    r"F:\Render_Farm_Proyect_TakeHome_20261209\Render_Farm_Proyect",
    r"F:\Film304_CONVERGED_RENDER_SAFE",
    r"F:\Film304_SPIDER_RENDER_SAFE",
    r"F:\Film304_RENDER_SAFE",
    r"F:\film-304-toon-spine",
    r"F:\film-304-canon-onedrive",
    r"F:\Office_AiToonShaded",
    r"C:\Users\froma\Downloads\Film304_Office_TrimSheet_PBR_Submission_2026-11-18",
    r"G:\My Drive\Film304_BrutalistSkyline_BSS",
    r"G:\My Drive\Film304_BrutalistSkyline_ModularKit",
]

TEXTURE_EXTS = {".png", ".exr", ".tif", ".tiff", ".jpg", ".jpeg", ".tga"}
JUNK_DIRS = {".git", "autosave", ".mayaswatches", "__pycache__", "tmp", ".venv", ".venv_broken_school"}
DEFAULT_CAM_SHAPES = {"perspShape", "frontShape", "sideShape", "topShape", "bottomShape"}

UDIM_TOKEN_RE = re.compile(r"(<UDIM>|<udim>|%\(UDIM\)d)", re.IGNORECASE)
UDIM_DIGIT_RE = re.compile(r"([._])(1[0-9]{3})([._])")
SEQ_TOKEN_RE = re.compile(r"(####|\$F\d*|<f>|<frame>)", re.IGNORECASE)


def norm(p):
    return (p or "").replace("\\", "/").strip()


def is_abs_path(p):
    p = norm(p)
    if not p:
        return False
    return bool(re.match(r"^[A-Za-z]:(/|$)", p)) or p.startswith("//")


def is_under_converged(p):
    n = norm(p).lower()
    root_n = norm(CONVERGED_ROOT).lower().rstrip("/") + "/"
    return n.startswith(root_n)


def safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default


def build_search_index():
    by_name = {}
    by_udim = {}
    scanned_roots = []
    for sroot in SEARCH_ROOTS:
        if not os.path.isdir(sroot):
            continue
        scanned_roots.append(norm(sroot))
        for dirpath, dirnames, filenames in os.walk(sroot):
            dirnames[:] = [d for d in dirnames if d.lower() not in JUNK_DIRS]
            for fn in filenames:
                low = fn.lower()
                if low.endswith((".swatch", ".tmp")):
                    continue
                fp = os.path.join(dirpath, fn)
                try:
                    st = os.stat(fp)
                except OSError:
                    continue
                rec = {
                    "path": norm(fp),
                    "size_bytes": st.st_size,
                    "mtime_iso": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(st.st_mtime)),
                    "root": norm(sroot),
                }
                by_name.setdefault(low, []).append(rec)
                udim_key = UDIM_DIGIT_RE.sub(r"\1<udim>\3", low)
                if udim_key != low:
                    by_udim.setdefault(udim_key, []).append(rec)
    return by_name, by_udim, scanned_roots


def load_plugins():
    for plug in ("mtoa", "AbcImport"):
        try:
            if not cmds.pluginInfo(plug, query=True, loaded=True):
                cmds.loadPlugin(plug, quiet=True)
        except Exception:
            pass


def resolve_in_converged(raw_path):
    """Return (resolved_path, inside_converged, escaped_root, unresolved_abs_inside)."""
    rp = norm(raw_path)
    if not rp:
        return "", False, False, False

    if is_abs_path(rp):
        if is_under_converged(rp):
            return rp, True, False, True
        return rp, False, True, False

    # Relative path: check workspace expandName and direct join
    candidates = []
    try:
        exp = norm(cmds.workspace(expandName=rp))
        if exp:
            candidates.append(exp)
    except Exception:
        pass

    joined_root = norm(os.path.join(CONVERGED_ROOT, rp.lstrip("/")))
    if joined_root not in candidates:
        candidates.append(joined_root)

    # Also check workspace fallback dirs if filename/subpath is bare
    for sub in ("sourceimages", "scenes", "data", "cache"):
        p_sub = norm(os.path.join(CONVERGED_ROOT, sub, rp.lstrip("/")))
        if p_sub not in candidates:
            candidates.append(p_sub)

    for c in candidates:
        if os.path.exists(c):
            return c, is_under_converged(c), not is_under_converged(c), False

    # Return primary converged target even if not on disk yet
    primary = candidates[0] if candidates else joined_root
    return primary, is_under_converged(primary), not is_under_converged(primary), False


def check_udim_or_seq(resolved_path, uv_tiling_mode=0, use_frame_ext=False):
    """Expand UDIM or frame sequence tokens and check disk inside converged."""
    rp = norm(resolved_path)
    has_udim_tok = bool(UDIM_TOKEN_RE.search(rp))
    has_seq_tok = bool(SEQ_TOKEN_RE.search(rp))
    is_udim_mode = (uv_tiling_mode == 3) and bool(UDIM_DIGIT_RE.search(os.path.basename(rp)))

    if not (has_udim_tok or has_seq_tok or is_udim_mode):
        return False, [], os.path.isfile(rp)

    pattern = rp
    if has_udim_tok:
        pattern = UDIM_TOKEN_RE.sub("[0-9][0-9][0-9][0-9]", pattern)
    elif is_udim_mode:
        # Turn .1001. into .[0-9][0-9][0-9][0-9]. while keeping literal filename valid
        base = os.path.basename(pattern)
        parent = os.path.dirname(pattern)
        base_glob = UDIM_DIGIT_RE.sub(r"\1[0-9][0-9][0-9][0-9]\3", base)
        pattern = parent + "/" + base_glob

    if has_seq_tok:
        pattern = SEQ_TOKEN_RE.sub("*", pattern)

    matches = sorted(glob.glob(pattern))
    matches = [norm(m) for m in matches if os.path.isfile(m) and is_under_converged(m)]
    if not matches and os.path.isfile(rp) and is_under_converged(rp):
        matches = [rp]
    return True, matches, len(matches) > 0


def has_sibling_tx(tex_path):
    """Check if tex_path has a matching .tx file in its directory."""
    tp = norm(tex_path)
    if not tp or not os.path.isfile(tp):
        return False
    ext = os.path.splitext(tp)[1].lower()
    if ext not in TEXTURE_EXTS:
        return True  # Not an image requiring .tx check
    dirpath = os.path.dirname(tp)
    fname = os.path.basename(tp)
    stem = os.path.splitext(fname)[0]
    if os.path.isfile(os.path.join(dirpath, fname + ".tx")):
        return True
    if os.path.isfile(os.path.join(dirpath, stem + ".tx")):
        return True
    # Maya/Arnold colorspace-tagged .tx pattern: <stem>_*<ext>.tx or <stem>_*.tx
    prefix = (stem + "_").lower()
    try:
        for cand in os.listdir(dirpath):
            clow = cand.lower()
            if clow.endswith(".tx") and clow.startswith(prefix):
                return True
    except OSError:
        pass
    return False


def lookup_candidates(raw_path, resolved_path, by_name, by_udim):
    name = os.path.basename(norm(raw_path) or norm(resolved_path)).lower()
    if not name:
        return [], False, False
    hits = []
    if UDIM_TOKEN_RE.search(name):
        ukey = UDIM_TOKEN_RE.sub("<udim>", name)
        hits = by_udim.get(ukey, [])
    else:
        hits = by_name.get(name, [])
        if not hits and UDIM_DIGIT_RE.search(name):
            ukey = UDIM_DIGIT_RE.sub(r"\1<udim>\3", name)
            hits = by_udim.get(ukey, [])

    # Deduplicate by normalized path
    seen = set()
    dedup = []
    for h in hits:
        p = h["path"]
        if p not in seen:
            seen.add(p)
            dedup.append(h)
    ambiguous = len(dedup) > 1
    same_size = len({h["size_bytes"] for h in dedup}) == 1 if len(dedup) > 1 else False
    return dedup[:25], ambiguous, same_size


def probe_scene(scene_path, by_name, by_udim):
    rel_scene = norm(os.path.relpath(scene_path, CONVERGED_ROOT))
    res = {
        "scene": rel_scene,
        "status": "ok",
        "errors": [],
        "total_refs": 0,
        "missing_count": 0,
        "escaped_root_count": 0,
        "missing_tx_count": 0,
        "ambiguous_candidates_count": 0,
        "missing": [],
        "escaped_root": [],
        "missing_tx_samples": [],
        "all_refs_sample": [],
        "metadata": {},
    }

    try:
        cmds.file(new=True, force=True)
        cmds.workspace(norm(CONVERGED_ROOT), openWorkspace=True)
        cmds.file(norm(scene_path), open=True, force=True, ignoreVersion=True, loadReferenceDepth="none")
    except Exception as exc:
        res["status"] = "open_error"
        res["errors"].append(str(exc))
        return res

    entries = []
    seen_entry = set()

    def add_entry(source, node, node_type, raw_path, extra=None):
        rp = norm(raw_path)
        if not rp:
            return
        # Skip opened scene itself if cmds.file(q=True, list=True) includes it
        if os.path.normcase(os.path.abspath(rp)) == os.path.normcase(os.path.abspath(scene_path)):
            return
        key = (node_type, node or "", rp.lower())
        if key in seen_entry:
            return
        seen_entry.add(key)
        item = {"source": source, "node": node or "", "node_type": node_type, "raw_path": rp}
        if extra:
            item.update(extra)
        entries.append(item)

    # 1. Explicit node queries
    for fnode in cmds.ls(type="file", long=True) or []:
        raw = safe(lambda n=fnode: cmds.getAttr(n + ".fileTextureName"), "")
        uv_mode = safe(lambda n=fnode: cmds.getAttr(n + ".uvTilingMode"), 0)
        use_ext = safe(lambda n=fnode: bool(cmds.getAttr(n + ".useFrameExtension")), False)
        if raw:
            add_entry("node:file", fnode, "file", raw, {"uvTilingMode": uv_mode, "useFrameExtension": use_ext})

    if cmds.nodeType("aiImage", isTypeName=True) if safe(lambda: "aiImage" in (cmds.allNodeTypes() or [])) else False:
        for node in cmds.ls(type="aiImage", long=True) or []:
            raw = safe(lambda n=node: cmds.getAttr(n + ".filename"), "")
            if raw:
                add_entry("node:aiImage", node, "aiImage", raw)

    if safe(lambda: "aiStandIn" in (cmds.allNodeTypes() or [])):
        for node in cmds.ls(type="aiStandIn", long=True) or []:
            raw = safe(lambda n=node: cmds.getAttr(n + ".dso"), "")
            if raw:
                add_entry("node:aiStandIn", node, "aiStandIn", raw)

    if safe(lambda: "AlembicNode" in (cmds.allNodeTypes() or [])):
        for node in cmds.ls(type="AlembicNode", long=True) or []:
            raw = safe(lambda n=node: cmds.getAttr(n + ".abc_File"), "")
            if raw:
                add_entry("node:AlembicNode", node, "AlembicNode", raw)

    for ref in cmds.ls(references=True, long=True) or []:
        if ref.endswith("sharedReferenceNode") or "_UNKNOWN_REF_NODE_" in ref:
            continue
        unres = safe(lambda r=ref: cmds.referenceQuery(r, filename=True, unresolvedName=True, withoutCopyNumber=True), None)
        res_fn = safe(lambda r=ref: cmds.referenceQuery(r, filename=True, withoutCopyNumber=True), None)
        ns = safe(lambda r=ref: cmds.referenceQuery(r, namespace=True), "")
        if unres or res_fn:
            add_entry(
                "node:reference",
                ref,
                "reference",
                unres or res_fn,
                {"resolved_by_maya": norm(res_fn or ""), "namespace": ns},
            )

    # 2. cmds.file(q=True, list=True, unresolvedName=True) fallback catch-all
    known_raws = {e["raw_path"].lower() for e in entries}
    file_list = safe(lambda: cmds.file(query=True, list=True, unresolvedName=True) or [], [])
    for fl in file_list:
        nfl = norm(fl)
        if not nfl:
            continue
        if nfl.lower() not in known_raws:
            # Skip directory entries or current scene
            if os.path.normcase(os.path.abspath(nfl)) == os.path.normcase(os.path.abspath(scene_path)):
                continue
            add_entry("cmds.file_list", "", "file_list", nfl)

    # Evaluate each entry
    checked_tx_files = set()
    missing_tx_files = []
    ambig_items = 0

    for item in entries:
        rp = item["raw_path"]
        resolved, inside_conv, escaped_root, unres_abs_inside = resolve_in_converged(rp)
        # Special case: reference nodes may have Maya resolved_by_maya path too
        maya_res = item.get("resolved_by_maya", "")
        if item["node_type"] == "reference" and maya_res and os.path.isfile(maya_res) and is_under_converged(maya_res):
            resolved = maya_res
            inside_conv = True
            if not is_abs_path(rp) or is_under_converged(rp):
                escaped_root = False

        is_tok, tiles, exists_in_conv = check_udim_or_seq(
            resolved,
            uv_tiling_mode=item.get("uvTilingMode", 0),
            use_frame_ext=item.get("useFrameExtension", False),
        )
        if not inside_conv:
            exists_in_conv = False

        exists_at_escaped = escaped_root and os.path.exists(resolved)
        is_missing = not exists_in_conv

        item["resolved_path"] = resolved
        item["inside_converged"] = inside_conv
        item["escaped_root"] = escaped_root
        item["exists_at_escaped_path"] = exists_at_escaped
        item["is_tokenized"] = is_tok
        item["tile_count"] = len(tiles) if is_tok else (1 if exists_in_conv else 0)
        item["missing"] = is_missing

        # Check .tx siblings for resolved textures inside converged
        if exists_in_conv:
            tex_targets = tiles if (is_tok and tiles) else [resolved]
            for tt in tex_targets:
                ext = os.path.splitext(tt)[1].lower()
                if ext in TEXTURE_EXTS and tt.lower() not in checked_tx_files:
                    checked_tx_files.add(tt.lower())
                    if not has_sibling_tx(tt):
                        missing_tx_files.append(norm(os.path.relpath(tt, CONVERGED_ROOT)))

        if is_missing or escaped_root:
            cands, ambiguous, same_sz = lookup_candidates(rp, resolved, by_name, by_udim)
            item["candidates_count"] = len(cands)
            item["ambiguous"] = ambiguous
            item["same_size_across_matches"] = same_sz
            item["candidates"] = cands
            if ambiguous:
                ambig_items += 1
            if escaped_root:
                res["escaped_root"].append(item)
            if is_missing:
                res["missing"].append(item)

    res["total_refs"] = len(entries)
    res["missing_count"] = len(res["missing"])
    res["escaped_root_count"] = len(res["escaped_root"])
    res["missing_tx_count"] = len(missing_tx_files)
    res["missing_tx_samples"] = missing_tx_files[:20]
    res["ambiguous_candidates_count"] = ambig_items
    res["all_refs_sample"] = entries[:15]

    # Scene metadata useful for Phases 5 & 6
    cams = []
    for cshape in cmds.ls(type="camera", long=True) or []:
        short = cshape.split("|")[-1].split(":")[-1]
        if short in DEFAULT_CAM_SHAPES:
            continue
        is_ref = bool(safe(lambda c=cshape: cmds.referenceQuery(c, isNodeReferenced=True), False))
        rend = bool(safe(lambda c=cshape: cmds.getAttr(c + ".renderable"), False))
        cams.append({"shape": cshape, "short": short, "referenced": is_ref, "renderable": rend})

    res["metadata"] = {
        "namespaces": sorted(safe(lambda: cmds.namespaceInfo(listOnlyNamespaces=True, recurse=True) or [], [])),
        "non_default_cameras": cams,
        "render_start": safe(lambda: cmds.getAttr("defaultRenderGlobals.startFrame")),
        "render_end": safe(lambda: cmds.getAttr("defaultRenderGlobals.endFrame")),
        "playback_min": safe(lambda: cmds.playbackOptions(query=True, minTime=True)),
        "playback_max": safe(lambda: cmds.playbackOptions(query=True, maxTime=True)),
        "aiToon_count": len(safe(lambda: cmds.ls(type="aiToon") or [], [])),
        "file_nodes_count": len(safe(lambda: cmds.ls(type="file") or [], [])),
    }
    return res


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--subdirs", nargs="*", default=[])
    parser.add_argument("--out-json", default=REPORT_JSON)
    parser.add_argument("--out-md", default=SUMMARY_MD)
    args = parser.parse_args()

    load_plugins()
    by_name, by_udim, scanned_roots = build_search_index()

    scenes = []
    scan_bases = [os.path.join(SCENES_ROOT, s) for s in args.subdirs] if args.subdirs else [SCENES_ROOT]
    for base_d in scan_bases:
        if not os.path.isdir(base_d):
            continue
        for r, ds, fs in os.walk(base_d):
            ds[:] = [d for d in ds if d.lower() not in JUNK_DIRS]
            for fn in fs:
                if fn.lower().endswith((".ma", ".mb")):
                    scenes.append(os.path.join(r, fn))
    scenes.sort()

    print(f"PROBE_START total_scenes={len(scenes)} indexed_names={len(by_name)} roots={len(scanned_roots)}", flush=True)
    results = []
    for idx, sc in enumerate(scenes, 1):
        rel = norm(os.path.relpath(sc, CONVERGED_ROOT))
        print(f"[{idx}/{len(scenes)}] {rel}", flush=True)
        r = probe_scene(sc, by_name, by_udim)
        results.append(r)

    # Deduplicated gap table across all scenes
    unique_gaps = {}
    for sr in results:
        for item in sr["missing"] + sr["escaped_root"]:
            k = (item["node_type"], item["raw_path"].lower())
            if k not in unique_gaps:
                unique_gaps[k] = {
                    "node_type": item["node_type"],
                    "raw_path": item["raw_path"],
                    "escaped_root": item["escaped_root"],
                    "missing": item["missing"],
                    "exists_at_escaped_path": item["exists_at_escaped_path"],
                    "candidates_count": item.get("candidates_count", 0),
                    "ambiguous": item.get("ambiguous", False),
                    "same_size_across_matches": item.get("same_size_across_matches", False),
                    "candidates": item.get("candidates", []),
                    "scenes": [sr["scene"]],
                }
            else:
                if sr["scene"] not in unique_gaps[k]["scenes"]:
                    unique_gaps[k]["scenes"].append(sr["scene"])

    totals = {
        "scenes_probed": len(results),
        "open_errors": sum(1 for r in results if r["status"] != "ok"),
        "total_refs_across_scenes": sum(r["total_refs"] for r in results),
        "total_missing_entries": sum(r["missing_count"] for r in results),
        "total_escaped_root_entries": sum(r["escaped_root_count"] for r in results),
        "total_missing_tx_per_scene_sum": sum(r["missing_tx_count"] for r in results),
        "scenes_with_missing_or_escaped": sum(1 for r in results if r["missing_count"] > 0 or r["escaped_root_count"] > 0),
        "unique_missing_or_escaped_paths": len(unique_gaps),
        "unique_ambiguous": sum(1 for g in unique_gaps.values() if g["ambiguous"]),
        "unique_unambiguous_single": sum(1 for g in unique_gaps.values() if g["candidates_count"] == 1),
        "unique_no_candidate": sum(1 for g in unique_gaps.values() if g["candidates_count"] == 0),
    }

    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "converged_root": norm(CONVERGED_ROOT),
        "scanned_search_roots": scanned_roots,
        "totals": totals,
        "unique_gaps": list(unique_gaps.values()),
        "scenes": results,
    }
    with open(args.out_json, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    # Write Markdown summary
    md = []
    md.append("# Film 304 Farm Convergence — Dependency Probe Summary\n")
    md.append(f"- Generated: `{report['generated_at']}`")
    md.append(f"- Converged Root: `{report['converged_root']}`")
    md.append(f"- Scenes Probed: `{totals['scenes_probed']}` (Open errors: `{totals['open_errors']}`)")
    md.append(f"- Scenes with Missing or Escaped Refs: `{totals['scenes_with_missing_or_escaped']}`")
    md.append(f"- Unique Missing/Escaped Paths: `{totals['unique_missing_or_escaped_paths']}` (Single-match: `{totals['unique_unambiguous_single']}`, Ambiguous: `{totals['unique_ambiguous']}`, No candidate: `{totals['unique_no_candidate']}`)")
    md.append("")
    md.append("## Per-Scene Dependency Table\n")
    md.append("| Scene | Status | Total Refs | Missing | Escaped Root | Missing .tx | Ambiguous Cands |")
    md.append("|---|---|---:|---:|---:|---:|---:|")
    for r in results:
        md.append(
            f"| `{r['scene']}` | {r['status']} | {r['total_refs']} | {r['missing_count']} | {r['escaped_root_count']} | {r['missing_tx_count']} | {r['ambiguous_candidates_count']} |"
        )

    md.append("\n## Unique Missing / Escaped Assets & Remediation Candidates\n")
    md.append("| Type | Raw Path | Escaped? | Missing in Converged? | Cands | Ambiguous? | Scenes Count | Top Candidate / Note |")
    md.append("|---|---|---:|---:|---:|---:|---:|---|")
    for g in sorted(unique_gaps.values(), key=lambda x: (-len(x["scenes"]), x["raw_path"])):
        top_cand = g["candidates"][0]["path"] if g["candidates"] else "(none)"
        same_sz_note = " (same size)" if g["same_size_across_matches"] else ""
        md.append(
            f"| {g['node_type']} | `{g['raw_path']}` | {g['escaped_root']} | {g['missing']} | {g['candidates_count']} | {g['ambiguous']}{same_sz_note} | {len(g['scenes'])} | `{top_cand}` |"
        )

    with open(args.out_md, "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")

    print("PROBE_COMPLETE", json.dumps(totals), flush=True)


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
