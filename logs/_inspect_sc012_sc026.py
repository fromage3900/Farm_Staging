import os, sys, json
os.environ["ARNOLD_DEFAULT_DENOISER"] = "0"
import maya.standalone; maya.standalone.initialize(name="python")
import maya.cmds as cmds
cmds.loadPlugin("mtoa", quiet=True)

TARGETS = [
    ("SC012_Breakroom_AiToon_ShotReady", r"F:/Film304_SPIDER_RENDER_SAFE/scenes/SC012_Breakroom_AiToon_ShotReady.mb"),
    ("C_Scene26_AC", r"F:/film-304-toon-spine/Humber_FinalYear_Prep/Film304_SceneLibrary_2026-11-19/SC026/C_Scene26_AC.mb"),
]
DEFAULT_CAMS = {"perspShape", "frontShape", "sideShape", "topShape", "bottomShape"}

for name, path in TARGETS:
    print(f"=== {name} ({path}) ===")
    if not os.path.isfile(path):
        print("  MISSING_ON_DISK!")
        continue
    cmds.file(new=True, force=True)
    cmds.file(path, open=True, force=True, ignoreVersion=True, loadReferenceDepth="none")
    print("  playback:", cmds.playbackOptions(q=True, minTime=True), "..", cmds.playbackOptions(q=True, maxTime=True))
    for rf in cmds.ls(type="reference") or []:
        try: fn = cmds.referenceQuery(rf, filename=True, withoutCopyNumber=True)
        except Exception: fn = "?"
        print("  ref:", rf, "->", fn)
    for cs in cmds.ls(type="camera", long=True) or []:
        short = cs.split("|")[-1].split(":")[-1]
        if short in DEFAULT_CAMS: continue
        par = (cmds.listRelatives(cs, parent=True, fullPath=True) or [cs])[0]
        rnd = cmds.getAttr(cs + ".renderable")
        m1 = cmds.xform(par, q=True, ws=True, m=True)
        cmds.currentTime(cmds.playbackOptions(q=True, minTime=True), e=True)
        m0 = cmds.xform(par, q=True, ws=True, m=True)
        cmds.currentTime(cmds.playbackOptions(q=True, maxTime=True), e=True)
        m2 = cmds.xform(par, q=True, ws=True, m=True)
        delta = max(abs(a - b) for a, b in zip(m0, m2)) if m0 and m2 else -1
        print(f"  cam: {cs} | rnd={rnd} | move_delta={delta:.4f}")
    # Inspect top-level transform groups & file textures if unreferenced geometry is present
    tops = [t for t in (cmds.ls(assemblies=True, long=True) or []) if not cmds.listRelatives(t, shapes=True, type="camera")]
    print("  top_assemblies:", tops[:25])
    files = cmds.ls(type="file") or []
    print("  file_nodes_count:", len(files))
    for fn in files[:15]:
        print("    tex:", fn, "->", cmds.getAttr(fn + ".fileTextureName"))
sys.stdout.flush(); os._exit(0)