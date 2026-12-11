"""Render-time texture repath for Film 304 batch renders.

Many file-texture nodes in the shot scenes hold absolute paths from other people's
machines. At render time (inside the -preRender pass) we repath any file node whose
texture does not exist on disk to a file found under <workspace>/sourceimages,
matched by basename. Referenced/locked nodes are wrapped in try/except so they
cannot abort the run.
"""
import os
import re

SKIP_EXT = (".tx", ".swatch")
TOKEN_RE = re.compile(r"<udim>|<f>", re.IGNORECASE)


def _norm(p):
    return (p or "").replace("\\", "/")


def build_index():
    import maya.cmds as cmds
    root = _norm(cmds.workspace(query=True, rootDirectory=True))
    si_root = os.path.join(root, "sourceimages")
    idx = {}
    for r, ds, fs in os.walk(si_root):
        if ".mayaswatches" in r.lower():
            continue
        for fn in fs:
            if fn.lower().endswith(SKIP_EXT):
                continue
            idx.setdefault(fn.lower(), []).append(_norm(os.path.join(r, fn)))
    return idx


def _tail_score(found, original):
    """Number of trailing folder names shared between the found path and the original."""
    f_parts = [p.lower() for p in _norm(found).split("/") if p]
    o_parts = [p.lower() for p in _norm(original).split("/") if p]
    score = 0
    for a, b in zip(reversed(f_parts[:-1]), reversed(o_parts[:-1])):
        if a != b:
            break
        score += 1
    return score


def apply_shot_overrides():
    import json
    import maya.cmds as cmds
    scene = os.path.splitext(os.path.basename(cmds.file(query=True, sceneName=True) or ""))[0]
    hide = [h for h in os.environ.get("F304_HIDE", "").split(",") if h]
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "shot_overrides.json")
    if os.path.isfile(path):
        hide += json.load(open(path)).get(scene, {}).get("hide", [])
    hidden = 0
    for pat in hide:
        for node in cmds.ls(pat, long=True) or []:
            try:
                cmds.setAttr(node + ".visibility", 0)
                hidden += 1
            except Exception:
                pass
    return hidden


def run():
    import maya.cmds as cmds
    try:
        t = cmds.currentTime(query=True)
        cmds.currentTime(t + 1)
        cmds.currentTime(t)
    except Exception:
        pass
    idx = build_index()
    ws_root = _norm(cmds.workspace(query=True, rootDirectory=True))
    fixed = 0
    tokenised = 0
    missing = []
    for fnode in cmds.ls(type="file", long=True) or []:
        try:
            raw = cmds.getAttr(fnode + ".fileTextureName") or ""
            if not raw:
                continue
            npath = _norm(raw)
            if os.path.isfile(npath) or os.path.isfile(os.path.join(ws_root, npath)):
                continue
            bn = os.path.basename(npath).lower()
            if TOKEN_RE.search(npath):
                tokenised += 1
                continue
            cands = idx.get(bn)
            if not cands:
                if bn not in missing:
                    missing.append(bn)
                continue
            best = sorted(cands, key=lambda c: (-_tail_score(c, npath), len(c)))[0]
            cs_before = None
            try:
                cs_before = cmds.getAttr(fnode + ".colorSpace")
            except Exception:
                pass
            cmds.setAttr(fnode + ".fileTextureName", best, type="string")
            if cs_before:
                try:
                    if cmds.getAttr(fnode + ".colorSpace") != cs_before:
                        cmds.setAttr(fnode + ".colorSpace", cs_before, type="string")
                except Exception:
                    pass
            fixed += 1
        except Exception:
            continue
    for bn in missing[:20]:
        print("F304_REPATH_MISSING " + bn)
    return "F304_REPATH fixed=%d missing=%d tokenised=%d hidden=%d" % (fixed, len(missing), tokenised, apply_shot_overrides())
