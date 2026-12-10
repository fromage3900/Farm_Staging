import json
import os
import sys
import traceback

os.environ.setdefault("ARNOLD_DEFAULT_DENOISER", "0")

import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds

TARGETS = [
    ("SC012", r"F:\Film304_SPIDER_RENDER_SAFE\scenes\SC012_Breakroom_AiToon_ShotReady.mb", r"F:\Film304_SPIDER_RENDER_SAFE"),
    ("SC026", r"F:\film-304-toon-spine\Humber_FinalYear_Prep\Film304_SceneLibrary_2026-11-19\SC026\C_Scene26_AC.mb", r"F:\film-304-toon-spine"),
]
STAGE_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT_JSON = os.path.join(STAGE_ROOT, "overnight_readiness", "logs", "sc012_sc026_probe.json")
DEFAULT_CAMS = {"perspShape", "frontShape", "sideShape", "topShape", "bottomShape"}


def safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default


def main():
    out = []
    for tag, scene_path, proj_root in TARGETS:
        rec = {"tag": tag, "scene": scene_path.replace("\\", "/"), "exists": os.path.isfile(scene_path)}
        if not rec["exists"]:
            out.append(rec)
            continue
        cmds.file(new=True, force=True)
        cmds.workspace(proj_root.replace("\\", "/"), openWorkspace=True)
        cmds.file(scene_path.replace("\\", "/"), open=True, force=True, ignoreVersion=True, loadReferenceDepth="none")
        refs = []
        for ref in cmds.ls(references=True, long=True) or []:
            if ref.endswith("sharedReferenceNode") or "_UNKNOWN_REF_NODE_" in ref:
                continue
            fn = safe(lambda r=ref: cmds.referenceQuery(r, filename=True, unresolvedName=True, withoutCopyNumber=True), "")
            if fn:
                refs.append(fn.replace("\\", "/"))
        cams = []
        for cs in cmds.ls(type="camera", long=True) or []:
            short = cs.split("|")[-1].split(":")[-1]
            if short in DEFAULT_CAMS:
                continue
            cams.append({
                "shape": cs,
                "short": short,
                "referenced": bool(safe(lambda c=cs: cmds.referenceQuery(c, isNodeReferenced=True), False)),
                "renderable": bool(safe(lambda c=cs: cmds.getAttr(c + ".renderable"), False)),
            })
        rec.update({
            "size_bytes": os.path.getsize(scene_path),
            "playback_min": safe(lambda: cmds.playbackOptions(query=True, minTime=True)),
            "playback_max": safe(lambda: cmds.playbackOptions(query=True, maxTime=True)),
            "render_start": safe(lambda: cmds.getAttr("defaultRenderGlobals.startFrame")),
            "render_end": safe(lambda: cmds.getAttr("defaultRenderGlobals.endFrame")),
            "cameras": cams,
            "refs": refs,
            "namespaces": sorted(safe(lambda: cmds.namespaceInfo(listOnlyNamespaces=True, recurse=True) or [], [])),
        })
        out.append(rec)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print("SC012_SC026_PROBE_DONE", json.dumps(out), flush=True)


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
