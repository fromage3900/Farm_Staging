import json, os, sys
import maya.standalone; maya.standalone.initialize(name="python")
import maya.cmds as cmds
cmds.loadPlugin("mtoa", quiet=True)
cmds.workspace("X:/Farm_Staging/converged", openWorkspace=True)
out = {}
for tag, scene in (("spider", "X:/Farm_Staging/converged/scenes/Refrences/C_Spider.ma"),
                   ("superslow", "X:/Farm_Staging/converged/scenes/Refrences/C_SpiderWalk_SuperSlow_PMB_003.mb"),
                   ("fast", "X:/Farm_Staging/converged/scenes/Refrences/C_SpiderWalk_Fast_PMB_001.mb")):
    try:
        cmds.file(scene, open=True, force=True, ignoreVersion=True, prompt=False, loadReferenceDepth="all")
    except Exception as e:
        print("OPEN_WARN", str(e)[:120])
    def vis(shape):
        p = shape
        while p:
            try:
                if not cmds.getAttr(p + ".visibility"): return False
                if cmds.getAttr(p + ".overrideEnabled") and not cmds.getAttr(p + ".overrideVisibility"): return False
            except Exception: pass
            par = cmds.listRelatives(p, parent=True, fullPath=True)
            p = par[0] if par else None
        return True
    res = []
    for sg in cmds.ls(type="shadingEngine"):
        mem = sorted({m.split(".")[0] for m in (cmds.sets(sg, q=True) or [])})
        if not mem: continue
        sh = (cmds.listConnections(sg + ".surfaceShader", s=True, d=False) or [None])[0]
        res.append({"sg": sg, "shader": sh, "type": cmds.nodeType(sh) if sh else None,
                    "shapes": [{"n": m.split("|")[-1].split(":")[-1], "visible": vis(m), "io": bool(cmds.getAttr(m + ".intermediateObject")),
                                "tris": (cmds.polyEvaluate(m, triangle=True) if cmds.nodeType(m) == "mesh" else None)} for m in mem]})
    files = [{"node": f, "path": cmds.getAttr(f + ".fileTextureName"), "exists": os.path.isfile(cmds.getAttr(f + ".fileTextureName") or ""), "cs": cmds.getAttr(f + ".colorSpace")} for f in cmds.ls(type="file")]
    refs = []
    for r in cmds.ls(type="reference"):
        try: refs.append([r, cmds.referenceQuery(r, filename=True), cmds.referenceQuery(r, isLoaded=True)])
        except Exception: pass
    out[tag] = {"sgs": res, "files": files, "refs": refs}
json.dump(out, open("X:/Farm_Staging/logs/set_audit/spider_detail.json", "w"), indent=1)
print("SPIDER_DONE"); sys.stdout.flush(); os._exit(0)
