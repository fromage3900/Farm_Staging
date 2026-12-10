#!/usr/bin/env python
"""setup_priority1_td.py -- apply Film304 Priority 1 config to the live TD project.

Run with SYSTEM python while TouchDesigner (grandmaster_melodia 7.15+) is running
with Envoy MCP on 127.0.0.1:9870:

    python tools/ecosystem/setup_priority1_td.py

Idempotent. Applies:
  * updated film304_control + parexec_film304 DAT contents (from tools/ecosystem templates)
  * fixed shd_chroma_comp (premultiplied-alpha unpremultiply in rgba_layer_over mode)
  * Film304 page: shot swap / EV / export-video control group at the top (order 0-15)
  * 24 fps lock (project.cookRate + /local/time rate), interp off on plate readers
  * TD toon overlay OFF by default, studio_ui opens on Film304 tab
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tools.ecosystem.td_client import execute_python, get_op_errors  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def _read(path):
    with open(path, 'r', encoding='utf-8') as fh:
        return fh.read()


def td(code, timeout=45, label=''):
    r = execute_python(code, timeout=timeout, retries=1)
    if isinstance(r, dict) and r.get('success'):
        return r.get('result')
    print('FAIL [{}]: {}'.format(label, str(r)[:400]))
    return None


def main():
    control_src = _read(os.path.join(HERE, 'film304_control_template.py'))
    parexec_src = _read(os.path.join(HERE, 'parexec_film304_template.py'))

    # ---- 1. upload control + parexec DAT text --------------------------------
    import json
    out = td('''
ctl = op("/project1/film304_suite/film304_control")
pe = op("/project1/film304_suite/parexec_film304")
ctl.text = {control}
pe.text = {parexec}
result = {{"control_len": len(ctl.text), "parexec_len": len(pe.text)}}
'''.format(control=json.dumps(control_src), parexec=json.dumps(parexec_src)), label='dat upload')
    print('1 dat upload:', out)

    # ---- 2. chroma comp shader (contour-alpha aware) + Chromacontour param ---
    shader_src = _read(os.path.join(HERE, 'shd_chroma_comp.glsl'))
    out = td("""
si = op("/project1/source_ingest")
shd = si.op("shd_chroma_comp")
shd.text = {shader}
log = []
if not hasattr(si.par, "Chromacontour"):
    page = None
    for pg in si.customPages:
        if pg.name == "SourceScene":
            page = pg
    if page is None:
        page = si.appendCustomPage("SourceScene")
    try:
        page.appendToggle("Chromacontour", label="Arnold Contour-Alpha CHR Mode")
        log.append("created Chromacontour")
    except Exception as exc:
        log.append("create err " + str(exc)[:100])
try:
    si.par.Chromacontour.val = 1
    si.par.Chromacontour.default = 1
except Exception:
    pass
g = si.op("pass_chroma_comp")
try:
    g.par.vec2valuew.expr = "1.0 if int(parent().par.Chromacontour.eval()) else 0.0"
    log.append("uChroma2.w bound")
except Exception as exc:
    log.append("bind err " + str(exc)[:100])
result = log
""".format(shader=json.dumps(shader_src)), label='shader fix')
    print('2 chroma shader:', out)

    # ---- 3. Film304 page control group ---------------------------------------
    out = td('''
p1 = op("/project1")
page = None
for pg in p1.customPages:
    if pg.name == "Film304":
        page = pg
if page is None:
    page = p1.appendCustomPage("Film304")
existing = {t.name: t for t in page.pars}
made = []
errors = []

def ensure(name, style, order, label=None, default=None, menu_names=None, menu_labels=None):
    if name in existing:
        par = p1.par[name]
    else:
        try:
            fn = getattr(page, "append" + style)
            kw = {"label": label} if label else {}
            tup = fn(name, **kw)
            par = p1.par[name]
            made.append(name)
        except Exception as exc:
            errors.append(name + ": " + str(exc)[:120])
            return None
    try:
        par.order = float(order)
    except Exception:
        pass
    if menu_names:
        try:
            par.menuNames = list(menu_names)
            par.menuLabels = list(menu_labels or menu_names)
        except Exception as exc:
            errors.append(name + " menu: " + str(exc)[:100])
    if default is not None:
        try:
            if par.mode == td.ParMode.CONSTANT or str(par.mode) == "constant":
                par.val = default
        except Exception:
            pass
    try:
        par.default = default if default is not None else par.default
    except Exception:
        pass
    return name

# Group 1 -- Shot Swap & Manifest
ensure("Film304manifest", "Str", 0, "EXR Manifest CSV", "X:/Farm_Staging/converged/pipeline/exr_manifest.csv")
ensure("Film304refreshmanifest", "Pulse", 1, "Reload Manifest")
ensure("Film304shot", "Menu", 2, "Shot Swap")
ensure("Film304loadshot", "Pulse", 3, "Load & Unpack Shot")
# Group 2 -- Playback, Scrub & EV
ensure("Film304evlock", "Toggle", 6, "Lock Shot EV", 1)
ensure("Film304recalcev", "Pulse", 8, "Auto-Calibrate EV")
# Group 3 -- Export Shot Video
ensure("Film304exportformat", "Menu", 9, "Video Format", "both",
       ["prores_422hq", "review_mp4", "both"],
       ["ProRes 422 HQ (.mov)", "Review H.264 (.mp4)", "Both (ProRes 422 HQ + Review MP4)"])
ensure("Film304holdon2s", "Toggle", 10, "Hold On-2s to 24fps", 1)
ensure("Film304exportvideo", "Pulse", 11, "Export Shot Video (Realtime Off)")
# reorder existing primaries
for nm, od in (("Film304play", 4), ("Film304frame", 5), ("Film304ev", 7), ("Film304status", 12),
               ("Film304plate", 20), ("Film304useaovs", 21), ("Film304load", 22),
               ("Film304preset", 23), ("Film304customexr", 24), ("Film304loadcustom", 25),
               ("Film304clearaovs", 26), ("Film304exportseq", 27), ("Film304savevariant", 28),
               ("Film304renderallvariants", 29), ("Film304chromaenable", 30),
               ("Film304chromasource", 31), ("Film304chromafile", 32),
               ("Film304viewmode", 33), ("Film304autoexr", 34), ("Film304contouralpha", 35)):
    if nm in existing:
        try:
            p1.par[nm].order = float(od)
        except Exception as exc:
            errors.append(nm + " order: " + str(exc)[:80])

# Film304shot menu initial population
try:
    par = p1.par.Film304shot
    names = ["local:smoke_S_Scene1_JCF", "local:sc035_motion_4f_seq", "local:sc035_aitoon_f080_raw", "local:sc012_final_f060", "local:breakroom_converged_seq"]
    labels = ["[LOCAL] smoke_S_Scene1_JCF (Locked BG+CHR)", "[LOCAL] sc035_motion_4f_seq (4f Moving)", "[LOCAL] sc035_aitoon_f080_raw (Multichannel Z+Crypto)", "[LOCAL] sc012_final_f060", "[LOCAL] breakroom_converged_seq"]
    par.menuNames = names
    par.menuLabels = labels
    if str(par.eval()) not in names:
        par.val = names[0]
except Exception as exc:
    errors.append("shotmenu: " + str(exc)[:100])

result = {"made": made, "errors": errors}
''', label='film304 params')
    print('3 film304 params:', out)

    # ---- 4. 24 fps lock + interp off + UI defaults ---------------------------
    out = td('''
log = []
try:
    project.cookRate = 24
    log.append("cookRate=" + str(project.cookRate))
except Exception as exc:
    log.append("cookRate ERR " + str(exc)[:100])
try:
    lt = op("/local/time")
    if lt:
        lt.rate = 24
        log.append("time.rate=" + str(lt.rate))
except Exception as exc:
    log.append("time rate ERR " + str(exc)[:100])
# interp off on all moviefilein in source_ingest
si = op("/project1/source_ingest")
count = 0
if si:
    for nm in ("in_plate_beauty", "in_chroma_fg", "in_plate_depth", "in_plate_normal", "in_plate_id", "in_plate_mist"):
        o = si.op(nm)
        if o and hasattr(o.par, "interp"):
            try:
                o.par.interp = 0
                count += 1
            except Exception:
                pass
log.append("interp_off=" + str(count))
# defaults
p1 = op("/project1")
for nm, v in (("Toonenable", 0), ("Waterenable", 0), ("Nikkimode", 0), ("Shotfxenable", 0), ("Gradeenable", 1)):
    if hasattr(p1.par, nm):
        try:
            p1.par[nm].val = v
            log.append(nm + "=" + str(v))
        except Exception as exc:
            log.append(nm + " ERR " + str(exc)[:60])
if hasattr(p1.par, "Outputrouter"):
    p1.par.Outputrouter.val = "portfolio_pipeline"
# studio ui tab
sui = op("/studio_ui")
if sui and hasattr(sui.par, "Activetab"):
    try:
        sui.par.Activetab = "Film304"
        log.append("activetab=Film304")
    except Exception as exc:
        log.append("activetab ERR " + str(exc)[:80])
rail = op("/studio_ui/rail")
if rail:
    for c in rail.children:
        if c.name.startswith("tab_") and hasattr(c.par, "value0"):
            try:
                c.par.value0 = 1 if c.name == "tab_Film304" else 0
            except Exception:
                pass
    log.append("rail tabs set")
result = log
''', label='config')
    print('4 config:', out)

    # ---- 5. sync menus + scan presets ----------------------------------------
    out = td('''
ctl = op("/project1/film304_suite/film304_control")
log = []
try:
    ctl.module.reload.__self__ if False else None
except Exception:
    pass
# force module reinit so new code is live
ctl.par.loadonstartpulse.pulse() if hasattr(ctl.par, "loadonstartpulse") else None
try:
    ctl.module.sync_shot_menu()
    log.append("shot menu synced")
except Exception as exc:
    log.append("menu ERR " + str(exc)[:150])
try:
    ctl.module.sync_plate_menu()
except Exception as exc:
    log.append("platemenu ERR " + str(exc)[:100])
pm = op("/project1/portfolio_delivery/preset_manager")
if pm is None:
    for c in op("/project1").findChildren(depth=3):
        if "preset_manager" in c.name:
            pm = c
            break
if pm:
    try:
        pm.module.scan_presets()
        log.append("presets scanned")
    except Exception as exc:
        log.append("scan ERR " + str(exc)[:100])
result = log
''', label='menus')
    print('5 menus:', out)

    # ---- errors --------------------------------------------------------------
    errs = get_op_errors('/project1', recurse=True)
    print('errors:', str(errs)[:800])


if __name__ == '__main__':
    main()
