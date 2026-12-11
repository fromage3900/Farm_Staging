"""Audit effective Arnold shading of a Maya scene (references loaded).
mayapy audit_set_shading.py <scene> <out.json>"""
import json, os, sys, collections
scene, out = sys.argv[1], sys.argv[2]
import maya.standalone; maya.standalone.initialize(name="python")
import maya.cmds as cmds
for p in ("mtoa",):
    try: cmds.loadPlugin(p, quiet=True)
    except Exception as e: print("PLUGIN", p, e)
proj = os.environ.get("F304_PROJ")
if proj: cmds.workspace(proj, openWorkspace=True)
try:
    cmds.file(scene, open=True, force=True, ignoreVersion=True, prompt=False, loadReferenceDepth="all")
except Exception as e:
    print("OPEN_WARN", str(e)[:300])
def eff(sg):
    for attr in ("aiSurfaceShader", "surfaceShader"):
        c = cmds.listConnections(sg + "." + attr, s=True, d=False) or []
        if c: return c[0], attr
    return None, None
by_type = collections.defaultdict(lambda: {"sgs": 0, "shapes": 0})
non_toon = []
for sg in cmds.ls(type="shadingEngine") or []:
    members = cmds.sets(sg, q=True) or []
    shapes = sorted({m.split(".")[0] for m in members})
    if not shapes: continue
    sh, attr = eff(sg)
    t = cmds.nodeType(sh) if sh else "NONE"
    by_type[t]["sgs"] += 1; by_type[t]["shapes"] += len(shapes)
    vol = cmds.listConnections(sg + ".volumeShader", s=True, d=False) or []
    avol = cmds.listConnections(sg + ".aiVolumeShader", s=True, d=False) or [] if cmds.attributeQuery("aiVolumeShader", node=sg, exists=True) else []
    if t != "aiToon" or vol or avol:
        non_toon.append({"sg": sg, "shader": sh, "type": t, "via": attr, "n_shapes": len(shapes), "shapes": shapes[:6],
                         "volume": [(v, cmds.nodeType(v)) for v in vol + avol]})
opts = "defaultArnoldRenderOptions"
def ga(n, a):
    try: return cmds.getAttr(n + "." + a)
    except Exception: return None
res = {
    "scene": scene,
    "references": [(cmds.referenceQuery(r, filename=True), cmds.referenceQuery(r, isLoaded=True)) for r in (cmds.ls(type="reference") or []) if "sharedReferenceNode" not in r and not r.startswith("_UNKNOWN") and cmds.objExists(r) and (lambda r: True)(r)] if False else [],
    "effective_shader_types": dict(by_type),
    "non_toon": sorted(non_toon, key=lambda x: -x["n_shapes"]),
    "toon_nodes": len(cmds.ls(type="aiToon") or []),
    "aiStandardSurface_nodes": len(cmds.ls(type="aiStandardSurface") or []),
    "standardSurface_nodes": len(cmds.ls(type="standardSurface") or []),
    "volume_nodes": {t: cmds.ls(type=t) or [] for t in ("aiStandardVolume", "aiAtmosphereVolume", "aiFog", "aiVolume", "fluidShape") if t in (cmds.allNodeTypes() or [])},
    "atmosphere_conn": cmds.listConnections(opts + ".atmosphere", s=True, d=False) if cmds.objExists(opts) else None,
    "lights": collections.Counter(cmds.nodeType(l) for l in (cmds.ls(lights=True) or []) + (cmds.ls(type=("aiAreaLight", "aiSkyDomeLight", "aiMeshLight", "aiPhotometricLight")) or [])),
    "mesh_count": len(cmds.ls(type="mesh", noIntermediate=True) or []),
    "file_textures": len(cmds.ls(type="file") or []),
    "arnold_opts": {a: ga(opts, a) for a in ("renderDevice", "AASamples", "enableAdaptiveSampling", "AASamplesMax", "GIDiffuseSamples", "GISpecularSamples", "GITransmissionSamples", "GITotalDepth", "aovMode", "autotx", "use_existing_tiledtextures", "gpu_max_texture_resolution", "manualGpuDevices", "bucketSize")} if cmds.objExists(opts) else None,
    "filter": ga("defaultArnoldFilter", "aiTranslator"),
}
refs = []
for r in cmds.ls(type="reference") or []:
    try: refs.append([cmds.referenceQuery(r, filename=True), bool(cmds.referenceQuery(r, isLoaded=True))])
    except Exception: pass
res["references"] = refs
json.dump(res, open(out, "w"), indent=1, default=str)
print("AUDIT_DONE", out)
sys.stdout.flush(); os._exit(0)
