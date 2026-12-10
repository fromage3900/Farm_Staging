import os, sys
os.environ["ARNOLD_DEFAULT_DENOISER"] = "0"
import maya.standalone; maya.standalone.initialize(name="python")
import maya.cmds as cmds
CONVERGED = r"X:/Farm_Staging/converged"
for sid, rng in (
    ("S_Scene1_JCF", (0, 180)),
    ("S_Scene2_JCF", (0, 180)),
    ("SC012_Breakroom_AiToon_ShotReady", (1, 87)),
    ("C_Scene38_PMB_003", (169, 204)),
):
    p = f"{CONVERGED}/scenes/lighting/{sid}.ma"
    if not os.path.isfile(p): continue
    cmds.file(new=True, force=True)
    cmds.workspace(CONVERGED, openWorkspace=True)
    cmds.file(p, open=True, force=True, ignoreVersion=True)
    # Find frame pairs with largest transform delta across sampled frames
    a, b = rng
    step = max(1, (b - a) // 8)
    frames = list(range(a, b + 1, step))
    crvs = cmds.ls(type=("animCurveTL","animCurveTA")) or []
    best_win = None
    best_d = 0.0
    for f0 in range(a, max(a+1, b - 10), max(1, (b-a)//12)):
        f1 = min(b, f0 + 10)
        dmax = 0.0
        for c in crvs[:120]:
            try:
                v0 = cmds.keyframe(c, t=(f0, f0), q=True, eval=True)
                v1 = cmds.keyframe(c, t=(f1, f1), q=True, eval=True)
                if v0 and v1:
                    dmax = max(dmax, abs(v1[0] - v0[0]))
            except Exception: pass
        if dmax > best_d:
            best_d = dmax
            best_win = (f0, f1)
    print(f"MOTION {sid} | animCurves={len(crvs)} | best_10f_window={best_win} | max_key_delta={best_d:.2f}")
sys.stdout.flush(); os._exit(0)