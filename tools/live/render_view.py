import maya.cmds as cmds, os, time
OUT = os.environ.get("F304_LIVE_OUT", "X:/Farm_Staging/smoke_test/live/live.jpg")
W, H = [int(x) for x in os.environ.get("F304_LIVE_RES", "960x540").split("x")]
os.makedirs(os.path.dirname(OUT), exist_ok=True)
cam = [c for c in cmds.ls(type="camera", long=True) if cmds.getAttr(c + ".renderable")][0]
t = time.time()
cmds.arnoldRender(cam=cam, w=W, h=H)
fmt = cmds.getAttr("defaultRenderGlobals.imageFormat")
cmds.setAttr("defaultRenderGlobals.imageFormat", 8)
try:
    cmds.renderWindowEditor("renderView", e=True, colorManage=True, writeImage=OUT)
finally:
    cmds.setAttr("defaultRenderGlobals.imageFormat", fmt)
open(OUT + ".txt", "w").write("cam %s frame %s %dx%d %.1fs device %s filter %s" % (cam, cmds.currentTime(q=True), W, H, time.time() - t,
     cmds.getAttr("defaultArnoldRenderOptions.renderDevice"), cmds.getAttr("defaultArnoldFilter.aiTranslator")))
