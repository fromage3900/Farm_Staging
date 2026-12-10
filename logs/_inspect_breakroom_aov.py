import os, sys
os.environ["ARNOLD_DEFAULT_DENOISER"] = "0"
import maya.standalone; maya.standalone.initialize(name="python")
import maya.cmds as cmds
cmds.loadPlugin("mtoa", quiet=True)
import mtoa.core as core; core.createOptions()
import mtoa.aovs as aovs

cmds.file(r"X:/Farm_Staging/converged/scenes/Refrences/S_Breakroom_AiToonShaded_v002_20261203.mb", open=True, force=True, ignoreVersion=True, loadReferenceDepth="none")
for n in ("aiAOV_RGBA", "aiAOV_Z", "aiAOV_crypto_object"):
    if cmds.objExists(n):
        print("Breakroom node:", n, "type=", cmds.getAttr(n + ".type"), "conns=", cmds.listConnections(n, plugs=True, connections=True))
for f in cmds.ls(type="aiAOVFilter") or []:
    print("Breakroom filter:", f, "aiTranslator=", cmds.getAttr(f + ".aiTranslator"))
sys.stdout.flush(); os._exit(0)