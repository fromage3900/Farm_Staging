import maya.cmds as cmds
m = "S_Breakroom_ZMJ1:AIT_F304_M_BR_C_window"
cmds.setAttr(m + ".base", 0.05)
cmds.setAttr(m + ".transmission", 0.78)
cmds.setAttr(m + ".IOR", 1.0)
for s in ("S_Breakroom_ZMJ1:O_Window_ZMJShape", "S_Breakroom_ZMJ1:O_Window_ZMJ1Shape"):
    cmds.setAttr(s + ".aiOpaque", 0)
