import sys, json
import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds
import maya.api.OpenMaya as om
cmds.loadPlugin("mtoa", quiet=True)
P = "X:/Farm_Staging/converged"
cmds.workspace(P, openWorkspace=True)
shot = sys.argv[1]
s = next(x for x in json.load(open(P + "/pipeline/stamped_shots_summary.json"))["shots"] if x["shot_id"] == shot)
cmds.file(P + "/" + s["lighting_file"], open=True, force=True, ignoreVersion=True, prompt=False)
cam = s["camera"]
out = {"camera": cam, "exists": cmds.objExists(cam), "all_cameras": [[c, cmds.getAttr(c + ".renderable")] for c in cmds.ls(type="camera", long=True)]}
if out["exists"]:
    tr = cmds.listRelatives(cam, parent=True, fullPath=True)[0]
    out["hier"] = cmds.listRelatives(tr, allDescendents=True, fullPath=True)
    out["imagePlanes"] = [[ip, cmds.getAttr(ip + ".imageName"), cmds.getAttr(ip + ".depth"), cmds.getAttr(ip + ".displayMode"), cmds.getAttr(ip + ".type"), cmds.getAttr(ip + ".visibility"), cmds.getAttr(ip + ".alphaGain")] for ip in cmds.ls(type="imagePlane")]
    out["near/far/focal"] = [cmds.getAttr(cam + "." + a) for a in ("nearClipPlane", "farClipPlane", "focalLength")]
    meshes = cmds.ls(type="mesh", long=True, noIntermediate=True)
    frames = list(range(s["start_frame"], s["end_frame"] + 1, s["step"]))
    out["frames"] = {}
    for f in (frames[0], frames[len(frames) // 2], frames[-1]):
        cmds.currentTime(f)
        m = om.MMatrix(cmds.xform(tr, q=True, ws=True, matrix=True))
        pos = om.MPoint(m[12], m[13], m[14])
        d = om.MVector(-m[8], -m[9], -m[10]).normal()
        hits = []
        for me in meshes:
            bb = cmds.exactWorldBoundingBox(me)
            if not (bb[0] - 500 < pos.x < bb[3] + 500 and bb[1] - 500 < pos.y < bb[4] + 500 and bb[2] - 500 < pos.z < bb[5] + 500):
                continue
            try:
                sel = om.MSelectionList(); sel.add(me)
                fn = om.MFnMesh(sel.getDagPath(0))
                h = fn.closestIntersection(om.MFloatPoint(pos), om.MFloatVector(d), om.MSpace.kWorld, 100000, False)
                if h and h[2] >= 0 and h[1] > 0:
                    hits.append([round(h[1], 3), me.split("|")[-1], cmds.getAttr(me + ".visibility"), cmds.getAttr(me + ".primaryVisibility")])
            except Exception:
                pass
        hits.sort()
        out["frames"][f] = {"pos": [round(pos.x, 2), round(pos.y, 2), round(pos.z, 2)], "dir": [round(d.x, 3), round(d.y, 3), round(d.z, 3)], "nearest_hits": hits[:5]}
json.dump(out, open("X:/Farm_Staging/smoke_test/inspect_%s.json" % shot, "w"), indent=1)
print("INSPECTDONE")
