import os, sys
os.environ["ARNOLD_DEFAULT_DENOISER"] = "0"
import maya.standalone; maya.standalone.initialize(name="python")
import maya.cmds as cmds
for p in (r"F:/Film304_SPIDER_RENDER_SAFE/scenes/S_Breakroom_AiToonShaded_GoldenFlat.mb", r"F:/Film304_SPIDER_RENDER_SAFE/references/C_Spider.mb"):
    if not os.path.isfile(p): continue
    cmds.file(new=True, force=True)
    cmds.file(p, open=True, force=True, ignoreVersion=True, loadReferenceDepth="none")
    aovs = [(a, cmds.getAttr(a + ".enabled")) for a in (cmds.ls(type="aiAOV") or [])]
    missing_tex = []
    for fn in cmds.ls(type="file") or []:
        t = cmds.getAttr(fn + ".fileTextureName") or ""
        bn = os.path.basename(t.replace("\\", "/"))
        # check if in converged sourceimages
        found = False
        for r, _, fs in os.walk(r"X:\Farm_Staging\converged\sourceimages"):
            if bn in fs: found = True; break
        if t and not found:
            missing_tex.append(t)
    print(os.path.basename(p), "| files=", len(cmds.ls(type="file") or []), "| missing_in_converged=", len(missing_tex), "| aovs=", aovs)
    for m in missing_tex[:10]: print("  MISSING_TEX:", m)
sys.stdout.flush(); os._exit(0)