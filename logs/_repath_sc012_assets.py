import os, sys, json, time
os.environ["ARNOLD_DEFAULT_DENOISER"] = "0"
import maya.standalone; maya.standalone.initialize(name="python")
import maya.cmds as cmds
cmds.loadPlugin("mtoa", quiet=True)
import mtoa.core as core; core.createOptions()

CONVERGED = r"X:\Farm_Staging\converged"
si_idx = {}
for r, ds, fs in os.walk(os.path.join(CONVERGED, "sourceimages")):
    if ".mayaswatches" in r.lower(): continue
    for fn in fs:
        if fn.lower().endswith(".swatch"): continue
        si_idx.setdefault(fn.lower(), []).append(os.path.relpath(os.path.join(r, fn), CONVERGED).replace("\\", "/"))

results = []
for rel_mb in ("scenes/Refrences/S_Breakroom_AiToonShaded_GoldenFlat.mb", "scenes/Refrences/C_Spider.mb"):
    p = os.path.join(CONVERGED, rel_mb.replace("/", os.sep))
    cmds.file(new=True, force=True)
    cmds.workspace(CONVERGED.replace("\\", "/"), openWorkspace=True)
    cmds.file(p.replace("\\", "/"), open=True, force=True, ignoreVersion=True, loadReferenceDepth="none")
    repathed = 0
    for fn in cmds.ls(type="file") or []:
        raw = cmds.getAttr(fn + ".fileTextureName") or ""
        bn = os.path.basename(raw.replace("\\", "/")).lower()
        cands = si_idx.get(bn, [])
        if cands:
            best = sorted(cands, key=len)[0]
            try:
                cmds.setAttr(fn + ".fileTextureName", best, type="string")
                repathed += 1
            except Exception:
                pass
    opts = "defaultArnoldRenderOptions"
    for aname, val in (("ignoreDisplacement", 1), ("autoTx", 0), ("aovMode", 1)):
        if cmds.objExists(opts + "." + aname):
            try: cmds.setAttr(opts + "." + aname, val)
            except Exception: pass
    cmds.file(save=True, force=True)
    results.append({"file": rel_mb, "repathed": repathed, "size_mb": round(os.path.getsize(p)/1048576.0, 2)})
    print("REPATHED_CONVERGED_ASSET", json.dumps(results[-1]), flush=True)

log_p = r"X:\Farm_Staging\logs\remediation_copies.json"
existing = json.load(open(log_p)) if os.path.isfile(log_p) else {}
if isinstance(existing, dict):
    existing["sc012_assets_added"] = results
    with open(log_p, "w", encoding="utf-8") as f:
        json.dump(existing, f, indent=2)
sys.stdout.flush(); os._exit(0)