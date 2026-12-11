"""Convert an asset's remaining non-aiToon materials to aiToon, following the recipe the asset already uses.

  mayapy toonify_asset.py --src <scene> --dst <scene> --kind set|character [--report out.json]

Sets (Office/Breakroom): every existing toon is  texture -> aiColorCorrect -> aiToon.baseColor  with one shared
ramp on baseTonemap and shared edge settings. New toons are duplicates of the most-used existing toon, with a
duplicate of its aiColorCorrect and the same shared ramp.
Characters/props: existing toons are  texture/colour -> aiToon.baseColor  with a 3-step ramp (interpolation none)
on baseTonemap + specularTonemap (team ToonShader_Setup.pdf: grey ramp for objects, grey-purple for skin).

Carried over from the old material: colour source, normal/bump, float roughness map, emission.
Left untouched and reported: see-through materials (window glass, lenses, eye corneas; aiToon has no opacity),
volume shaders, hidden rig helper shapes on the default lambert (characters only), referenced materials.
Never overwrites --src.
"""
import argparse
import collections
import json
import os
import sys

ap = argparse.ArgumentParser()
ap.add_argument("--src", required=True)
ap.add_argument("--dst", required=True)
ap.add_argument("--kind", required=True, choices=["set", "character"])
ap.add_argument("--report")
ap.add_argument("--project", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
a = ap.parse_args()
if os.path.abspath(a.src).lower() == os.path.abspath(a.dst).lower():
    raise SystemExit("--dst must differ from --src")

import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds
cmds.loadPlugin("mtoa", quiet=True)
cmds.workspace(a.project.replace("\\", "/"), openWorkspace=True)
try:
    if a.src.lower().endswith(".fbx"):
        cmds.loadPlugin("fbxmaya", quiet=True)
        cmds.file(new=True, force=True)
        cmds.file(a.src.replace("\\", "/"), i=True, type="FBX", ignoreVersion=True, prompt=False)
    else:
        cmds.file(a.src.replace("\\", "/"), open=True, force=True, ignoreVersion=True, prompt=False, loadReferenceDepth="all")
except Exception as e:
    print("OPEN_WARN", str(e)[:200])

GREY_RAMP = [(0.0, (0.39, 0.39, 0.39)), (0.25, (0.56, 0.56, 0.56)), (0.5, (1.0, 1.0, 1.0))]
SKIN_RAMP = [(0.0, (0.73759, 0.40641, 0.64791)), (0.18576, (0.90071, 0.56503, 0.80981)), (0.45201, (1.0, 1.0, 1.0))]
COLOR_ATTR = {"lambert": "color", "blinn": "color", "phong": "color", "phongE": "color", "surfaceShader": "outColor"}
LAMBERT_FAMILY = ("lambert", "blinn", "phong", "phongE")


def has(node, attr):
    return cmds.attributeQuery(attr, node=node, exists=True)


def get(node, attr, default=None):
    if not has(node, attr):
        return default
    v = cmds.getAttr(node + "." + attr)
    if isinstance(v, list) and v and isinstance(v[0], tuple):
        return tuple(v[0])
    return v


def src_plug(node, attr):
    if not has(node, attr):
        return None
    c = cmds.listConnections(node + "." + attr, s=True, d=False, p=True) or []
    return c[0] if c else None


def is_float_plug(plug):
    try:
        return cmds.getAttr(plug, type=True) in ("float", "double")
    except Exception:
        return False


def is_color_plug(plug):
    try:
        return cmds.getAttr(plug, type=True) in ("float3", "double3")
    except Exception:
        return False


def visible(shape):
    p = shape
    while p:
        try:
            if not cmds.getAttr(p + ".visibility"):
                return False
            if cmds.getAttr(p + ".overrideEnabled") and not cmds.getAttr(p + ".overrideVisibility"):
                return False
        except Exception:
            pass
        par = cmds.listRelatives(p, parent=True, fullPath=True)
        p = par[0] if par else None
    return True


def members(sg):
    return cmds.sets(sg, q=True) or []


def shapes_of(sg):
    return sorted({m.split(".")[0] for m in members(sg)})


def eff_shader(sg):
    for attr in ("aiSurfaceShader", "surfaceShader"):
        c = cmds.listConnections(sg + "." + attr, s=True, d=False) or []
        if c:
            return c[0]
    return None


def set_color(node, attr, rgb):
    cmds.setAttr(node + "." + attr, rgb[0], rgb[1], rgb[2], type="double3")


def make_ramp(name, entries):
    r = cmds.shadingNode("ramp", asTexture=True, name=name)
    cmds.setAttr(r + ".interpolation", 0)
    for i, (pos, col) in enumerate(entries):
        cmds.setAttr("%s.colorEntryList[%d].position" % (r, i), pos)
        set_color(r, "colorEntryList[%d].color" % i, col)
    return r


def unique(name):
    name = "".join(ch if (ch.isalnum() or ch == "_") else "_" for ch in name)
    base, i = name, 1
    while cmds.objExists(name):
        name = "%s_%d" % (base, i)
        i += 1
    return name


# ---- template discovery -------------------------------------------------------------------------------------------
toon_use = []
for sg in cmds.ls(type="shadingEngine") or []:
    sh = eff_shader(sg)
    if sh and cmds.nodeType(sh) == "aiToon" and members(sg):
        toon_use.append((len(shapes_of(sg)), sh))
toon_use.sort(reverse=True)
template, template_cc, shared_ramp = None, None, None
if a.kind == "set":
    for _, sh in toon_use:
        cc = src_plug(sh, "baseColor")
        rp = src_plug(sh, "baseTonemap")
        if cc and rp and cmds.nodeType(cc.split(".")[0]) == "aiColorCorrect" and cmds.nodeType(rp.split(".")[0]) == "ramp":
            template, template_cc, shared_ramp = sh, cc.split(".")[0], rp
            break
    if not template:
        raise SystemExit("no set toon template (aiColorCorrect -> aiToon + ramp) found in " + a.src)
else:
    for _, sh in toon_use:
        rp = src_plug(sh, "baseTonemap")
        if rp and cmds.nodeType(rp.split(".")[0]) == "ramp" and not src_plug(sh, "baseColor"):
            template = sh
            break
    if not template and toon_use:
        template = toon_use[0][1]
ramps = {}


def character_ramp(role):
    if role not in ramps:
        ramps[role] = make_ramp(unique("RAMP_F304_%s" % role), SKIN_RAMP if role == "skin" else GREY_RAMP)
    return ramps[role] + ".outColor"


def new_toon(name):
    if template:
        t = cmds.duplicate(template, name=unique(name))[0]
        for attr in ("baseColor", "specularColor", "emissionColor", "transmissionColor"):
            if has(t, attr) and attr != "specularColor":
                set_color(t, attr, (1.0, 1.0, 1.0) if attr != "baseColor" else (0.5, 0.5, 0.5))
        for attr, v in (("emission", 0.0), ("transmission", 0.0)):
            if has(t, attr):
                cmds.setAttr(t + "." + attr, v)
        if a.kind == "set" and has(t, "specularRoughness"):
            cmds.setAttr(t + ".specularRoughness", 1.0)
        return t
    return cmds.shadingNode("aiToon", asShader=True, name=unique(name))


# ---- conversion ---------------------------------------------------------------------------------------------------
report = {"src": a.src, "dst": a.dst, "kind": a.kind, "template": template, "converted": [], "skipped": [],
          "before": collections.Counter(), "after": collections.Counter()}
for sg in cmds.ls(type="shadingEngine") or []:
    shp = shapes_of(sg)
    if not shp:
        continue
    sh = eff_shader(sg)
    t = cmds.nodeType(sh) if sh else "NONE"
    report["before"][t] += len(shp)
    if t == "aiToon":
        continue
    entry = {"sg": sg, "shader": sh, "type": t, "n_shapes": len(shp), "shapes": [s.split("|")[-1] for s in shp[:3]]}
    if cmds.referenceQuery(sg, isNodeReferenced=True):
        entry["reason"] = "referenced"
        report["skipped"].append(entry)
        continue
    default_sg = sg in ("initialShadingGroup", "initialParticleSE")
    vis_shapes = [s for s in shp if visible(s) and not cmds.getAttr(s + ".intermediateObject")]
    if a.kind == "character" and default_sg and not vis_shapes:
        entry["reason"] = "hidden rig helper shapes on default lambert"
        report["skipped"].append(entry)
        continue

    # transparency / opacity of the old material
    transp = 0.0        # how see-through the old material is (0 opaque .. 1 clear)
    invisible = 0.0     # the part of that which comes from opacity/transparency rather than glass transmission
    transp_plug = None
    if sh:
        if t in LAMBERT_FAMILY:
            tr = get(sh, "transparency", (0, 0, 0))
            transp = invisible = sum(tr) / 3.0
            transp_plug = src_plug(sh, "transparency")
        elif t in ("standardSurface", "aiStandardSurface"):
            op = get(sh, "opacity", (1, 1, 1))
            invisible = 1.0 - sum(op) / 3.0
            transp = max(invisible, get(sh, "transmission", 0.0) or 0.0)
            transp_plug = src_plug(sh, "transmission")
        elif t == "openPBRSurface":
            invisible = 1.0 - (get(sh, "geometryOpacity", 1.0) or 0.0)
            transp = max(invisible, get(sh, "transmissionWeight", 0.0) or 0.0)
    if transp_plug and is_color_plug(transp_plug):
        kids = cmds.attributeQuery(transp_plug.split(".", 1)[1], node=transp_plug.split(".")[0], listChildren=True) or []
        transp_plug = (transp_plug.split(".")[0] + "." + kids[0]) if kids else None
    if invisible >= 0.98 and not transp_plug:
        entry["reason"] = "fully transparent (left as is)"
        report["skipped"].append(entry)
        continue
    if transp > 0.05 or transp_plug:
        entry["reason"] = "see-through %.2f (left as is: aiToon has no opacity and its transmission goes dark at ray depth 3)" % transp
        report["skipped"].append(entry)
        continue

    cattr = COLOR_ATTR.get(t, "baseColor")
    cplug = src_plug(sh, cattr) if sh else None
    cval = get(sh, cattr, (0.5, 0.5, 0.5)) if sh else (0.5, 0.5, 0.5)
    toon = new_toon("AIT_F304_%s" % (sh or sg).split(":")[-1])
    rules = []

    if t == "surfaceShader":
        # flat unlit colour stays flat: emission only
        cmds.setAttr(toon + ".base", 0.0)
        set_color(toon, "baseColor", (0, 0, 0))
        cmds.setAttr(toon + ".emission", 1.0)
        if cplug and is_color_plug(cplug):
            cmds.connectAttr(cplug, toon + ".emissionColor", force=True)
        else:
            set_color(toon, "emissionColor", cval)
        rules.append("flat->emission")
    elif a.kind == "set":
        cc = cmds.duplicate(template_cc, name=unique("CC_F304_%s" % (sh or sg).split(":")[-1]))[0]
        if cplug and is_color_plug(cplug):
            cmds.connectAttr(cplug, cc + ".input", force=True)
            rules.append("colour map")
        else:
            set_color(cc, "input", cval)
            rules.append("constant colour")
        cmds.connectAttr(cc + ".outColor", toon + ".baseColor", force=True)
        cmds.connectAttr(shared_ramp, toon + ".baseTonemap", force=True)
    else:
        if cplug and is_color_plug(cplug):
            cmds.connectAttr(cplug, toon + ".baseColor", force=True)
            rules.append("colour map")
        else:
            set_color(toon, "baseColor", cval)
            rules.append("constant colour")
        low = (sh or "").lower()
        role = "skin" if ("skin" in low or "body" in low) else "grey"
        rp = character_ramp(role)
        cmds.connectAttr(rp, toon + ".baseTonemap", force=True)
        if has(toon, "specularTonemap"):
            cmds.connectAttr(rp, toon + ".specularTonemap", force=True)
        rules.append("ramp:" + role)

    if sh and t != "surfaceShader":
        n = src_plug(sh, "normalCamera")
        if n and has(toon, "normalCamera"):
            cmds.connectAttr(n, toon + ".normalCamera", force=True)
            rules.append("normal")
        r = src_plug(sh, "specularRoughness")
        if r and is_float_plug(r) and has(toon, "specularRoughness"):
            cmds.connectAttr(r, toon + ".specularRoughness", force=True)
            rules.append("roughness map")
        # emission
        if t in ("standardSurface", "aiStandardSurface"):
            ew = get(sh, "emission", 0.0) or 0.0
            ecp, ecv = src_plug(sh, "emissionColor"), get(sh, "emissionColor", (0, 0, 0))
            if ew > 0 and (ecp or max(ecv) > 0):
                cmds.setAttr(toon + ".emission", ew)
                if ecp and is_color_plug(ecp):
                    cmds.connectAttr(ecp, toon + ".emissionColor", force=True)
                else:
                    set_color(toon, "emissionColor", ecv)
                rules.append("emission")
        elif t in LAMBERT_FAMILY:
            icp, icv = src_plug(sh, "incandescence"), get(sh, "incandescence", (0, 0, 0))
            if icp or max(icv) > 0:
                cmds.setAttr(toon + ".emission", 1.0)
                if icp and is_color_plug(icp):
                    cmds.connectAttr(icp, toon + ".emissionColor", force=True)
                else:
                    set_color(toon, "emissionColor", icv)
                rules.append("emission")
        # partial transparency -> transmission
        if (transp > 0.02 or transp_plug) and has(toon, "transmission"):
            if transp_plug and is_float_plug(transp_plug):
                cmds.connectAttr(transp_plug, toon + ".transmission", force=True)
            else:
                cmds.setAttr(toon + ".transmission", min(1.0, transp if transp > 0.02 else 1.0))
            if has(toon, "transmissionColor"):
                if a.kind != "set" and cplug and is_color_plug(cplug):
                    cmds.connectAttr(cplug, toon + ".transmissionColor", force=True)
                else:
                    set_color(toon, "transmissionColor", cval if max(cval) > 0 else (1.0, 1.0, 1.0))
            rules.append("transmission %.2f" % transp)

    if default_sg:
        new_sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=unique("AIT_F304_defaultSG"))
        cmds.connectAttr(toon + ".outColor", new_sg + ".surfaceShader", force=True)
        mem = [m for m in members(sg) if (a.kind == "set" or m.split(".")[0] in vis_shapes)]
        cmds.sets(mem, e=True, forceElement=new_sg)
        rules.append("moved off default lambert")
    else:
        cmds.connectAttr(toon + ".outColor", sg + ".surfaceShader", force=True)
        if has(sg, "aiSurfaceShader"):
            old = cmds.listConnections(sg + ".aiSurfaceShader", s=True, d=False, p=True) or []
            for o in old:
                cmds.disconnectAttr(o, sg + ".aiSurfaceShader")
    entry.update({"toon": toon, "rules": rules})
    report["converted"].append(entry)

for sg in cmds.ls(type="shadingEngine") or []:
    shp = shapes_of(sg)
    if shp:
        sh = eff_shader(sg)
        report["after"][cmds.nodeType(sh) if sh else "NONE"] += len(shp)

proj = a.project.replace("\\", "/").rstrip("/")
index = collections.defaultdict(list)
for r, ds, fs in os.walk(proj + "/sourceimages"):
    if ".mayaSwatches" in r:
        continue
    for f in fs:
        if not f.lower().endswith((".tx", ".swatch")):
            index[f.lower()].append(os.path.join(r, f).replace("\\", "/"))
report["textures"] = {"fixed": [], "missing": []}
for fn in cmds.ls(type="file") or []:
    path = (cmds.getAttr(fn + ".fileTextureName") or "").replace("\\", "/")
    if not path or "<" in path:
        continue
    absolute = path if (":" in path or path.startswith("/")) else proj + "/" + path
    if os.path.isfile(absolute):
        continue
    cands = index.get(os.path.basename(path).lower(), [])
    if not cands:
        report["textures"]["missing"].append(os.path.basename(path))
        continue
    want = [x.lower() for x in path.split("/")[:-1]][::-1]
    def score(c):
        got = [x.lower() for x in c.split("/")[:-1]][::-1]
        n = 0
        for x, y in zip(want, got):
            if x != y:
                break
            n += 1
        return n
    best = max(cands, key=score)
    try:
        cs = cmds.getAttr(fn + ".colorSpace")
        cmds.setAttr(fn + ".fileTextureName", best[len(proj) + 1:], type="string")
        if cmds.getAttr(fn + ".colorSpace") != cs:
            cmds.setAttr(fn + ".colorSpace", cs, type="string")
        report["textures"]["fixed"].append(os.path.basename(path))
    except Exception as e:
        report["textures"]["missing"].append(os.path.basename(path) + " (locked)")

dst = a.dst.replace("\\", "/")
os.makedirs(os.path.dirname(dst), exist_ok=True)
cmds.file(rename=dst)
cmds.file(save=True, force=True, type="mayaAscii" if dst.lower().endswith(".ma") else "mayaBinary")
report["before"], report["after"] = dict(report["before"]), dict(report["after"])
if a.report:
    json.dump(report, open(a.report, "w"), indent=1)
print("TOONIFY_DONE %s converted=%d skipped=%d tex_fixed=%d tex_missing=%s after=%s" % (
    os.path.basename(dst), len(report["converted"]), len(report["skipped"]), len(report["textures"]["fixed"]),
    sorted(set(report["textures"]["missing"])), report["after"]))
sys.stdout.flush()
os._exit(0)
