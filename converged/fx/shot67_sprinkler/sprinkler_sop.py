import math
import random
import hou

G = 9.81

def scene_drop(index, seed, origin, speed, cone):
    r = random.Random(seed * 1000003 + index)
    phi = r.uniform(0.0, math.tau)
    theta = cone * (0.24 + 0.76 * math.sqrt(r.random()))
    power = speed * r.uniform(0.62, 1.13)
    velocity = (power * math.sin(theta) * math.cos(phi), -power * math.cos(theta),
                power * math.sin(theta) * math.sin(phi))
    return origin, velocity, r

def at(origin, vel, t):
    return (origin[0] + vel[0]*t, origin[1] + vel[1]*t - 0.5*G*t*t, origin[2] + vel[2]*t)

def build(node, stream):
    geo = node.geometry()
    ctrl = node.parent().parent()
    now = (hou.frame() - ctrl.evalParm('startframe')) / hou.fps()
    rate = ctrl.evalParm('rate')
    speed = ctrl.evalParm('speed')
    shutter = ctrl.evalParm('shutter')
    wetlife = max(0.001, ctrl.evalParm('wetlife'))
    origin = tuple(ctrl.evalParm(p) for p in ('headx', 'heady', 'headz'))
    floor = ctrl.evalParm('floory')
    cone = math.radians(min(85.0, max(0.0, ctrl.evalParm('spread'))))
    seed = ctrl.evalParm('seed')
    a_id = geo.addAttrib(hou.attribType.Point, 'id', 0)
    a_width = geo.addAttrib(hou.attribType.Point, 'width', 0.0)
    a_alpha = geo.addAttrib(hou.attribType.Point, 'Alpha', 0.0)
    a_cd = geo.addAttrib(hou.attribType.Point, 'Cd', (0.0, 0.0, 0.0))
    a_age = geo.addAttrib(hou.attribType.Point, 'age', 0.0)
    a_pscale = geo.addAttrib(hou.attribType.Point, 'pscale', 0.0)
    def point(pos, i, width, alpha, age, pscale):
        pt = geo.createPoint()
        pt.setPosition(pos)
        for attrib, value in ((a_id, i), (a_width, width), (a_alpha, alpha),
                              (a_cd, (0.61, 0.81, 0.97)), (a_age, age), (a_pscale, pscale)):
            pt.setAttribValue(attrib, value)
        return pt
    def curve(positions, i, width, alpha, age):
        line = geo.createPolygon(is_closed=False)
        for j, pos in enumerate(positions):
            taper = 0.20 + 0.80 * j / (len(positions) - 1)
            line.addVertex(point(pos, i, width * taper, alpha * taper, age, width))
    if now <= 0 or rate <= 0 or speed <= 0 or origin[1] <= floor:
        return
    max_air = math.sqrt(2.0 * (origin[1] - floor) / G)
    earliest = max(0, int((now - max_air - max(wetlife, 0.2)) * rate))
    for i in range(earliest, int(now * rate) + 1):
        o, v, r = scene_drop(i, seed, origin, speed, cone)
        age = now - (i + r.uniform(0.15, 0.85)) / rate
        if age <= 0:
            continue
        hit = (v[1] + math.sqrt(v[1]*v[1] + 2.0*G*(o[1] - floor))) / G
        width = r.uniform(0.0013, 0.0035)
        if stream == 'water' and age <= hit and shutter > 0:
            t0 = max(0.0, age - shutter)
            curve((at(o, v, t0), at(o, v, age)), i, width, r.uniform(0.38, 0.88), age)
        elif stream != 'water' and age >= hit:
            elapsed = age - hit
            x, _, z = at(o, v, hit)
            if stream == 'wet' and elapsed < wetlife:
                phase = elapsed / wetlife
                point((x, floor+0.001, z), i, width, 0.50 * (1.0-phase)**1.6,
                      elapsed, 0.025 + 0.085*math.sqrt(phase))
            elif stream == 'splash' and elapsed < 0.20 and i % 3 == 0:
                phi = r.uniform(0, math.tau)
                vel = (0.75 * math.cos(phi), r.uniform(0.60, 0.95), 0.75 * math.sin(phi))
                ball = 2.0 * vel[1] / G
                if elapsed < ball:
                    p0 = at((x, floor+0.001, z), vel, max(0.0, elapsed-0.022))
                    p1 = at((x, floor+0.001, z), vel, elapsed)
                    curve((p0, p1), i, width*0.70, 0.62*(1.0-elapsed/ball), elapsed)
