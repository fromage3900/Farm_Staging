import hashlib
import json
import os
import sys
import hou

ROOT = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
OUT_JSON = os.path.join(ROOT, "sprinkler_validation.json")
STREAMS = {
    "water": "/obj/SC067_SPRINKLER/water_solver/OUT_WATER_STREAKS",
    "splash": "/obj/SC067_SPRINKLER/contact_solver/OUT_SPLASH_ARCS",
    "wet": "/obj/SC067_SPRINKLER/wet_solver/OUT_WET_CONTACTS",
}
FRAMES = [131, 151, 171, 151]


def attrib_or_none(point, name):
    try:
        return point.attribValue(name)
    except Exception:
        return None


def extract(node):
    geo = node.geometry()
    points = []
    for pt in geo.points():
        pos = pt.position()
        points.append({
            "p": [pos.x(), pos.y(), pos.z()],
            "id": attrib_or_none(pt, "id"),
            "width": attrib_or_none(pt, "width"),
            "Alpha": attrib_or_none(pt, "Alpha"),
            "age": attrib_or_none(pt, "age"),
            "pscale": attrib_or_none(pt, "pscale"),
        })
    prims = []
    for prim in geo.prims():
        prims.append([v.point().number() for v in prim.vertices()])
    signature_payload = json.dumps({"points": points, "prims": prims}, sort_keys=True, separators=(",", ":"))
    return {
        "point_count": len(points),
        "prim_count": len(prims),
        "min_y": min((p["p"][1] for p in points), default=None),
        "max_y": max((p["p"][1] for p in points), default=None),
        "signature": hashlib.sha256(signature_payload.encode("utf-8")).hexdigest(),
        "points": points,
        "prims": prims,
    }


def cook_stream(path):
    node = hou.node(path)
    if node is None:
        raise RuntimeError("missing node " + path)
    return node


def main(hip_path):
    hip_path = hip_path.replace("\\", "/")
    hou.hipFile.load(hip_path)
    ctrl = hou.node("/obj/SC067_SPRINKLER")
    if ctrl is None:
        raise RuntimeError("missing /obj/SC067_SPRINKLER")
    floor = ctrl.evalParm("floory")
    records = []
    samples = {}
    errors = []
    warnings = []
    for frame in FRAMES:
        hou.setFrame(frame)
        frame_key = str(frame)
        samples.setdefault(frame_key, {})
        for stream, path in STREAMS.items():
            node = cook_stream(path)
            data = extract(node)
            rec = {
                "frame": frame,
                "stream": stream,
                "point_count": data["point_count"],
                "prim_count": data["prim_count"],
                "min_y": data["min_y"],
                "max_y": data["max_y"],
                "signature": data["signature"],
            }
            records.append(rec)
            if stream not in samples[frame_key]:
                samples[frame_key][stream] = {"points": data["points"], "prims": data["prims"]}
            solver = node.parent()
            for candidate in solver.children():
                errors.extend({"frame": frame, "node": candidate.path(), "error": e} for e in candidate.errors())
                warnings.extend({"frame": frame, "node": candidate.path(), "warning": w} for w in candidate.warnings())

    checks = []
    def check(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    for stream in STREAMS:
        r131 = [r for r in records if r["stream"] == stream and r["frame"] == 131][0]
        r151 = [r for r in records if r["stream"] == stream and r["frame"] == 151]
        r171 = [r for r in records if r["stream"] == stream and r["frame"] == 171][0]
        check(stream + "_131_empty", r131["point_count"] == 0 and r131["prim_count"] == 0, r131)
        check(stream + "_151_nonempty", r151[0]["point_count"] > 0, r151[0])
        check(stream + "_171_nonempty", r171["point_count"] > 0, r171)
        check(stream + "_151_171_distinct", r151[0]["signature"] != r171["signature"],
              {"f151": r151[0]["signature"], "f171": r171["signature"]})
        check(stream + "_151_scrub_identical", len(r151) == 2 and r151[0]["signature"] == r151[1]["signature"],
              {"first": r151[0]["signature"], "after_scrub": r151[1]["signature"] if len(r151) > 1 else None})
        check(stream + '_time_dependent', hou.node(STREAMS[stream]).isTimeDependent(), STREAMS[stream])
    water = hou.node(STREAMS['water'])
    rate = ctrl.parm('rate')
    saved_rate = rate.eval()
    baseline = extract(water)['signature']
    rate.set(0)
    disabled = extract(water)['point_count']
    rate.set(saved_rate)
    check('normal_rate_parameter_recook', disabled == 0 and extract(water)['signature'] == baseline, {'disabled_points': disabled})
    lowest = [r for r in records if r["min_y"] is not None and r["min_y"] < floor - 1e-5]
    check("floor_clearance", not lowest, {"floor": floor, "violations": lowest})
    check("stream_node_errors", not errors, errors)
    result = {
        "hip": hip_path,
        "fps": hou.fps(),
        "saved_frame_range": list(hou.playbar.frameRange()),
        "floor": floor,
        "records": records,
        "checks": checks,
        "errors": errors,
        "warnings": warnings,
        "samples": samples,
        "passed": all(c["ok"] for c in checks),
    }
    with open(OUT_JSON, "w", encoding="utf-8") as handle:
        json.dump(result, handle, indent=1)
    print("SC067_VALIDATION_JSON " + OUT_JSON)
    print("SC067_VALIDATION_PASSED " + str(result["passed"]))
    for c in checks:
        print("SC067_CHECK %s %s" % ("PASS" if c["ok"] else "FAIL", c["name"]))
    for r in records:
        print("SC067_REC f%d %s pts=%d prims=%d miny=%s sig=%s" % (
            r["frame"], r["stream"], r["point_count"], r["prim_count"], r["min_y"], r["signature"][:12]))
    if errors:
        print("SC067_ERRORS " + json.dumps(errors))
    return 0 if result["passed"] else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
