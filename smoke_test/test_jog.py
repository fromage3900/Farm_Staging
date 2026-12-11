import json, runpy
import maya.standalone
maya.standalone.initialize(name="python")
import maya.cmds as cmds
cmds.loadPlugin("mtoa", quiet=True)
P = "X:/Farm_Staging/converged"
cmds.workspace(P, openWorkspace=True)
cmds.file(P + "/scenes/lighting/S_Scene63_CRP_Revised.ma", open=True, force=True, ignoreVersion=True, prompt=False)
nodes = ["S_Breakroom_ZMJ1:O_Table_ZMJ", "S_Breakroom_ZMJ1:O_BreakRoomFloor_ZMJ", "S_Breakroom_ZMJ1:O_Counter_KS", "S_Breakroom_ZMJ1:areaLight1"]
def snap():
    return {n: [round(x, 2) for x in cmds.xform(n, q=True, ws=True, matrix=True)] for n in nodes}
a = snap()
msg = runpy.run_path("X:/Farm_Staging/smoke_test/f304_repath_candidate.py")["run"]()
b = snap()
cmds.currentTime(2); cmds.currentTime(0); c = snap()
print("JOGTEST msg=%s | time=%s | changed_by_run=%s | run_state_equals_settled=%s" % (msg, cmds.currentTime(q=True), [n.split(":")[-1] for n in nodes if a[n] != b[n]], b == c))
