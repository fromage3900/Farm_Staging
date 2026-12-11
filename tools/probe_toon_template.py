"""Probe how a scene's existing aiToon materials are built and what the remaining non-toon materials look like.
mayapy probe_toon_template.py <scene> <out.json>   (read-only; never saves)"""
import collections
import json
import os
import sys

scene, out = sys.argv[1], sys.argv[2]
import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds
cmds.loadPlugin("mtoa", quiet=True)
proj = os.environ.get("F304_PROJ")
if proj:
    cmds.workspace(proj, openWorkspace=True)
try:
    cmds.file(scene, open=True, force=True, ignoreVersion=True, prompt=False, loadReferenceDepth="all")
except Exception as e:
    print("OPEN_WARN", str(e)[:200])


def val(node, attr):
    try:
        v = cmds.getAttr(node + "." + attr)
        if isinstance(v, list) and v and isinstance(v[0], tuple):
            v = [round(x, 5) for x in v[0]]
        elif isinstance(v, float):
            v = round(v, 5)
        return v
    except Exception:
        return None


def src(node, attr):
    try:
        c = cmds.listConnections(node + "." + attr, s=True, d=False, p=True) or []
    except Exception:
        return None
    if not c:
        return None
    n = c[0].split(".")[0]
    d = {"plug": c[0], "type": cmds.nodeType(n)}
    if d["type"] == "file":
        d["file"] = val(n, "fileTextureName")
        d["cs"] = val(n, "colorSpace")
    return d


def assigned_shapes(sg):
    return sorted({m.split(".")[0] for m in (cmds.sets(sg, q=True) or [])})


def eff(sg):
    for a in ("aiSurfaceShader", "surfaceShader"):
        c = cmds.listConnections(sg + "." + a, s=True, d=False) or []
        if c:
            return c[0], a
    return None, None


default_toon = cmds.createNode("aiToon", name="__f304_default_toon")
toon_attrs = sorted({a for a in (cmds.listAttr(default_toon, settable=True) or [])
                     if "." not in a and a not in ("caching", "frozen", "nodeState", "isHistoricallyInteresting", "binMembership")
                     and not cmds.attributeQuery(a, node=default_toon, listParent=True)})
conn_attrs = sorted(set((cmds.listAttr(default_toon, connectable=True) or [])))

toons, non_toon = [], []
edge_stats = collections.Counter()
tonemap_stats = collections.Counter()
for sg in cmds.ls(type="shadingEngine") or []:
    shapes = assigned_shapes(sg)
    if not shapes:
        continue
    sh, via = eff(sg)
    t = cmds.nodeType(sh) if sh else "NONE"
    if t == "aiToon":
        diff = {a: val(sh, a) for a in toon_attrs if val(sh, a) != val(default_toon, a)}
        conns = {}
        for a in conn_attrs:
            if "." in a:
                continue
            s = src(sh, a)
            if s:
                conns[a] = s
        ramp = None
        bt = conns.get("baseTonemap")
        if bt and bt["type"] == "ramp":
            rn = bt["plug"].split(".")[0]
            idx = cmds.getAttr(rn + ".colorEntryList", multiIndices=True) or []
            ramp = {"node": rn, "interp": val(rn, "interpolation"), "type": val(rn, "type"),
                    "entries": [[val(rn, "colorEntryList[%d].position" % i), val(rn, "colorEntryList[%d].color" % i)] for i in idx],
                    "uv_src": src(rn, "uvCoord"), "shared_by": len(cmds.listConnections(rn + ".outColor", s=False, d=True) or [])}
        edge_stats[json.dumps({k: diff.get(k, val(default_toon, k)) for k in ("edge", "edgeColor", "edgeWidthScale", "edgeOpacity", "angleThreshold", "normalType", "idDifference", "shaderDifference", "silhouette", "priority")}, sort_keys=True)] += len(shapes)
        tonemap_stats[json.dumps({"base": (bt or {}).get("type"), "spec": (conns.get("specularTonemap") or {}).get("type"),
                                  "baseColor": (conns.get("baseColor") or {}).get("type")})] += len(shapes)
        toons.append({"sg": sg, "shader": sh, "n_shapes": len(shapes), "diff": diff, "conns": conns, "ramp": ramp})
    else:
        info = {"sg": sg, "shader": sh, "type": t, "via": via, "n_shapes": len(shapes), "shapes": shapes[:3]}
        if sh:
            for a in ("baseColor", "color", "outColor", "base", "diffuse", "metalness", "specular", "specularColor",
                      "specularRoughness", "transmission", "transmissionColor", "opacity", "transparency", "emission",
                      "emissionColor", "emissionLuminance", "incandescence", "normalCamera", "geometryOpacity",
                      "geometryNormal", "baseWeight", "emissionWeight", "transmissionWeight"):
                if cmds.attributeQuery(a, node=sh, exists=True):
                    info[a] = {"v": val(sh, a), "src": src(sh, a)}
        info["sg_other"] = {a: src(sg, a) for a in ("surfaceShader", "aiSurfaceShader", "volumeShader", "displacementShader")}
        info["shape_flags"] = {s: {a: val(s, a) for a in ("aiOpaque", "primaryVisibility", "castsShadows", "aiStepSize")} for s in shapes[:2]}
        non_toon.append(info)

toons.sort(key=lambda x: -x["n_shapes"])
non_toon.sort(key=lambda x: -x["n_shapes"])
res = {"scene": scene, "default_toon": {a: val(default_toon, a) for a in ("edge", "edgeColor", "edgeWidthScale", "angleThreshold", "base", "specular", "normalType")},
       "toon_count": len(toons), "non_toon_count": len(non_toon),
       "edge_stats": edge_stats.most_common(8), "tonemap_stats": tonemap_stats.most_common(8),
       "toon_samples": toons[:6], "toon_names": [t["shader"] for t in toons][:80], "non_toon": non_toon}
json.dump(res, open(out, "w"), indent=1, default=str)
print("PROBE_DONE", out, len(toons), len(non_toon))
sys.stdout.flush()
os._exit(0)
