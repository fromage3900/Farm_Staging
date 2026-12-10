import os, sys
os.environ["ARNOLD_DEFAULT_DENOISER"] = "0"
import maya.standalone; maya.standalone.initialize(name="python")
import maya.cmds as cmds
cmds.loadPlugin("mtoa", quiet=True)
cmds.file(r"X:/Farm_Staging/baseline/scenes/Refrences/S_Breakroom_AiToonShaded_v002_20261203.mb", open=True, force=True, ignoreVersion=True, loadReferenceDepth="none")
for f in cmds.ls(type="aiAOVFilter") or []:
    print("BASELINE FILTER:", f, cmds.getAttr(f + ".aiTranslator"))
for a in cmds.ls(type="aiAOV") or []:
    print("BASELINE AOV:", a, "name=", cmds.getAttr(a + ".name"), "enabled=", cmds.getAttr(a + ".enabled"), "conns=", cmds.listConnections(a, p=True, c=True))
sys.stdout.flush(); os._exit(0)