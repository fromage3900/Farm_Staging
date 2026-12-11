import argparse
import os
import hou

ROOT = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
CORE = os.path.join(ROOT, "sprinkler_sop.py")
START = 131
END = 171
SAVE_FRAME = 151
OBJ_PATH = "/obj/SC067_SPRINKLER"

PARAMETERS = [
    ("startframe", "Start Frame", "int", 131, 0, 1000,
     "First frame of the Scene 67 source cut. Solver time is zero at this frame."),
    ("rate", "Drop Rate", "float", 135.0, 0.0, 2000.0,
     "Nominal sprinkler drops per second before per-drop phase offsets."),
    ("seed", "Random Seed", "int", 67, 0, 999999,
     "Deterministic seed for drop directions, velocities, widths, and alpha."),
    ("headx", "Head X", "float", 0.0, -20.0, 20.0,
     "Local sprinkler head X position in metres."),
    ("heady", "Head Y", "float", 2.7, 0.0, 20.0,
     "Local sprinkler head height in metres."),
    ("headz", "Head Z", "float", 0.0, -20.0, 20.0,
     "Local sprinkler head Z position in metres."),
    ("floory", "Floor Y", "float", 0.0, -20.0, 20.0,
     "Local wet-floor contact plane height in metres."),
    ("speed", "Exit Speed", "float", 4.1, 0.0, 50.0,
     "Mean water exit speed in metres per second."),
    ("spread", "Max Spread", "float", 57.0, 0.0, 85.0,
     "Maximum cone angle in degrees measured downward from vertical."),
    ("shutter", "Trail Shutter", "float", 0.013, 0.0, 0.2,
     "Water streak duration in seconds."),
    ("wetlife", "Wet Contact Life", "float", 0.8, 0.0, 5.0,
     "Seconds that wet-contact point signals remain visible."),
]

STREAMS = [
    ("water_solver", "OUT_WATER_STREAKS", "water"),
    ("contact_solver", "OUT_SPLASH_ARCS", "splash"),
    ("wet_solver", "OUT_WET_CONTACTS", "wet"),
]


def parm_template(name, label, kind, default, minimum, maximum, help_text):
    if kind == "int":
        return hou.IntParmTemplate(name, label, 1, default_value=(default,), min=minimum, max=maximum,
                                   help=help_text)
    return hou.FloatParmTemplate(name, label, 1, default_value=(default,), min=minimum, max=maximum,
                                 help=help_text)


def add_control_parameters(ctrl):
    group = ctrl.parmTemplateGroup()
    for spec in PARAMETERS:
        if ctrl.parm(spec[0]) is None:
            group.append(parm_template(*spec))
    ctrl.setParmTemplateGroup(group)
    for name, label, kind, default, minimum, maximum, help_text in PARAMETERS:
        ctrl.parm(name).set(default)


def build_network(core_source):
    obj = hou.node("/obj")
    if hou.node(OBJ_PATH) is not None:
        raise RuntimeError('Build in a new Houdini session; SC067_SPRINKLER already exists')
    ctrl = obj.createNode("subnet", "SC067_SPRINKLER")
    ctrl.setComment("Scene 67 sprinkler local lookdev: water streaks, splash arcs, and wet contact signals")
    ctrl.move((0, 0))
    add_control_parameters(ctrl)

    for index, (solver_name, output_name, stream) in enumerate(STREAMS):
        solver = ctrl.createNode("geo", solver_name)
        solver.move((index * 4, -2))
        for child in list(solver.children()):
            child.destroy()
        python = solver.createNode("python", "python")
        python.move((0, 0))
        python.parm("python").set(core_source + "\nbuild(hou.pwd(), '" + stream + "')\n")
        out = solver.createNode("null", output_name)
        out.move((0, -1))
        out.setInput(0, python)
        if stream == "water":
            out.setDisplayFlag(True)
            out.setRenderFlag(True)
        else:
            out.setDisplayFlag(False)
            out.setRenderFlag(True)
    return ctrl


def hip_extension():
    category = str(hou.licenseCategory())
    return ".hiplc" if "Indie" in category else ".hip"


def main():
    parser = argparse.ArgumentParser(description='Build the Shot 67 sprinkler lookdev scene.')
    parser.add_argument('--replace', action='store_true', help='Replace the existing generated v001 HIP on disk.')
    args = parser.parse_args()
    hip_path = os.path.join(ROOT, 'Film304_SC067_Sprinkler_v001' + hip_extension())
    if os.path.exists(hip_path) and not args.replace:
        parser.exit(2, f'Refusing to overwrite existing HIP: {hip_path}\n')
    with open(CORE, "r", encoding="utf-8") as handle:
        core_source = handle.read()
    hou.setFps(24)
    hou.playbar.setFrameRange(START, END)
    hou.playbar.setPlaybackRange(START, END)
    hou.playbar.setRestrictRange(True)
    ctrl = build_network(core_source)
    hou.setFrame(SAVE_FRAME)
    for solver_name, output_name, stream in STREAMS:
        node = hou.node(OBJ_PATH + "/" + solver_name + "/" + output_name)
        node.cook(force=True)
    hou.hipFile.save(hip_path)
    print("SC067_SPRINKLER_HIP " + hip_path.replace("\\", "/"))
    print("SC067_SPRINKLER_LICENSE " + str(hou.licenseCategory()))
    print("SC067_SPRINKLER_FRAME_RANGE %d %d fps=%g saved_frame=%g" % (START, END, hou.fps(), hou.frame()))
    for name, label, kind, default, minimum, maximum, help_text in PARAMETERS:
        print("SC067_PARM %s=%s" % (name, ctrl.evalParm(name)))


if __name__ == "__main__":
    main()
