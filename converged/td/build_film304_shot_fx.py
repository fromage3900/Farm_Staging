"""Build the Film 304 Shot-Specific TouchDesigner VFX subsystem (stage 4.5).

Idempotent builder: creates/updates /project1/film304_shot_fx (3-pass GLSL shot FX:
spider hero/halo guard/eyes, buzz-lamp flicker/coffee steam, impact glints/floor chase/
frosted glass), Arnold contour-alpha ingest support in /project1/source_ingest,
8 shot presets (17..24), preset_manager + film304_control updates, and real-plate
multi-frame visual proof renders.

Usage:
    python tools/ecosystem/build_film304_shot_fx.py            # build only
    python tools/ecosystem/build_film304_shot_fx.py --verify   # build + verify + proofs
    python tools/ecosystem/build_film304_shot_fx.py --proofs   # proofs only (post-build)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tools.ecosystem.params_spec import PAGE_SPECS, TD_BUILD_PAGE_HELPER  # noqa: E402
from tools.ecosystem.shotfx_shaders import (  # noqa: E402
    SHD_ATMOSPHERE_FX,
    SHD_GRAPHIC_FX,
    SHD_PLATE_NORMALIZE_V2,
    SHD_SPIDER_FX,
)
from tools.ecosystem.td_client import execute_python  # noqa: E402

PRESETS_DIR = ROOT_DIR / "presets"
PROOFS_DIR = ROOT_DIR / "exports" / "portfolio" / "shot_fx_proofs"


def _f(name, label, default, mn, mx, help_text, section=False):
    return {
        "name": name, "kind": "Float", "label": label, "default": default,
        "min": mn, "max": mx, "help": help_text, "section": section,
    }


def _i(name, label, default, mn, mx, help_text, section=False):
    return {
        "name": name, "kind": "Int", "label": label, "default": default,
        "min": mn, "max": mx, "help": help_text, "section": section,
    }


def _t(name, label, default, help_text, section=False):
    return {"name": name, "kind": "Toggle", "label": label, "default": default, "help": help_text, "section": section}


def _m(name, label, default, names, labels, help_text, section=False):
    return {
        "name": name, "kind": "Menu", "label": label, "default": default,
        "menuNames": names, "menuLabels": labels, "help": help_text, "section": section,
    }


def _rgb(name, label, default, help_text, section=False):
    return {"name": name, "kind": "RGB", "label": label, "default": default, "help": help_text, "section": section}


SHOTFX_PAGE_SPEC = [
    # 1. Master
    _t("Shotfxenable", "Shot FX Enable", 0, "Master bypass for the entire shot-specific VFX subsystem. 0 = exact pass-through of the water/post pipeline.", section=True),
    _f("Shotfxmix", "Shot FX Mix", 1.0, 0.0, 1.0, "Crossfade between the unprocessed plate and the full shot FX chain."),
    _m("Fxtimesource", "FX Time Source", "auto",
       ["auto", "plate_frame", "realtime"],
       ["Auto (Frame Paused / Live Playing)", "Deterministic Plate Frame (24fps)", "Realtime Clock"],
       "Time base driving eye throb, buzz flicker, steam rise and impact bursts. plate_frame = deterministic render proofs; realtime = live clock."),
    # 2. Spider Hero & Halo Guard
    _f("Spiderrim", "Spider Rim Light", 0.0, 0.0, 1.5, "Dark-corner rim light on spider chitin legs/carapace; 0.85 gives a crisp graphic silhouette edge without blowing windows.", section=True),
    _f("Spiderlift", "Chitin Shadow Lift", 0.0, 0.0, 0.15, "Gentle cool shadow lift strictly on dark chitin pixels, gated off pure letterbox."),
    _f("Rimdarkgate", "Rim Dark Gate", 0.26, 0.05, 0.60, "Luminance gate controlling what counts as dark spider chitin for rim/lift."),
    _f("Haloguard", "Halo Guard", 0.0, 0.0, 1.0, "Suppresses rim/lift haloing when a dark silhouette sits on a bright ceiling; tightens dark edge contrast instead of glowing."),
    _rgb("Rimcolor", "Rim Color", (0.76, 0.86, 1.00), "Color of the spider rim light and gloss tint."),
    _f("Spidergloss", "Carapace Gloss", 0.0, 0.0, 1.5, "Tight specular crispness on dark-to-mid grazing carapace ridge pixels."),
    _f("Hatchamt", "Engraving Hatch Amount", 0.0, 0.0, 1.0, "Diagonal engraving hatch line strength, gated strictly to mid-shadow penumbra."),
    _f("Hatchangle", "Hatch Angle", 45.0, -90.0, 90.0, "Rotation angle of the diagonal engraving hatch lines in degrees."),
    _f("Hatchscale", "Hatch Scale", 14.0, 4.0, 40.0, "Spacing frequency of the engraving hatch lines in pixels."),
    # 3. Spider Eyes Throb & Flicker
    _m("Eyemode", "Eye Render Mode", "auto_luma_roi",
       ["auto_luma_roi", "macro_twin", "glint_only"],
       ["Auto Dark-Chitin Specular ROI", "Macro Compound Eyes Overlay", "Existing Specular Glint Boost"],
       "auto_luma_roi: subtle twin-eye glints anchored in dark chitin. macro_twin: crisp compound wet speculars for macro shots. glint_only: amplify existing hotspots.", section=True),
    _f("Eyethrob", "Eye Throb Amount", 0.0, 0.0, 2.0, "Master intensity of the spider eye emissive throb."),
    _f("Eyegain", "Eye Gain", 1.0, 0.2, 3.5, "Brightness gain multiplier on the eye speculars."),
    _f("Eyethrobrate", "Eye Throb Rate", 1.8, 0.2, 12.0, "Base frequency in Hz of the organic dual-harmonic eye pulse."),
    _f("Eyethrobdepth", "Eye Throb Depth", 0.45, 0.0, 1.0, "Modulation depth of the pulse; 0 = constant glow, 1 = full on/off throb."),
    _f("Eyeposx", "Eye Center X", 0.68, 0.0, 1.0, "Normalized horizontal anchor of the spider eye ROI."),
    _f("Eyeposy", "Eye Center Y", 0.09, 0.0, 1.0, "Normalized vertical anchor of the spider eye ROI."),
    _f("Eyeradius", "Eye ROI Radius", 0.18, 0.02, 0.60, "Normalized radius of the spider eye region of interest."),
    _rgb("Eyecolor", "Eye Color", (1.00, 0.62, 0.32), "Emissive iris/glint color of the spider eyes."),
    # 4. Buzz-Lamp Flicker & Coffee Steam
    _f("Buzzflicker", "Buzz-Lamp Flicker", 0.0, 0.0, 1.5, "Motivated fluorescent/espresso-ballast light flicker intensity.", section=True),
    _f("Buzzrate", "Buzz Rate", 11.0, 1.0, 24.0, "Ballast mains frequency in Hz (authentic ~11 Hz fluorescent buzz)."),
    _f("Buzzdepth", "Buzz Depth", 0.12, 0.0, 0.5, "Modulation depth of the flicker waveform."),
    _f("Buzzposx", "Buzz Lamp X", 0.72, 0.0, 1.0, "Normalized horizontal position of the buzzing lamp."),
    _f("Buzzposy", "Buzz Lamp Y", 0.68, 0.0, 1.0, "Normalized vertical position of the buzzing lamp."),
    _f("Buzzradius", "Buzz Radius", 0.55, 0.1, 1.5, "Radius of the motivated light pool around the lamp."),
    _rgb("Buzzcolor", "Buzz Color", (1.00, 0.76, 0.42), "Warm amber color of the buzzing lamp light."),
    _f("Steamamt", "Coffee Steam Amount", 0.0, 0.0, 1.5, "Master intensity of the stylized toon coffee steam ribbons."),
    _f("Steamposx", "Steam Origin X", 0.68, 0.0, 1.0, "Normalized horizontal anchor of the steam origin (coffee cup)."),
    _f("Steamposy", "Steam Origin Y", 0.48, 0.0, 1.0, "Normalized vertical anchor of the steam origin."),
    _f("Steamscale", "Steam Scale", 0.28, 0.05, 0.8, "Overall size scale of the steam ribbon column."),
    _f("Steamspeed", "Steam Rise Speed", 1.0, 0.0, 3.0, "Upward scroll speed of the steam ribbons."),
    _f("Steamcurl", "Steam Curl", 0.65, 0.0, 1.5, "Curl amplitude of the FBM domain-warped ribbon wobble."),
    _f("Steamink", "Steam Ink Contour", 0.35, 0.0, 1.0, "Thin darker warm-taupe contour silhouette rim on the toon steam bands."),
    # 5. Impact Glints, Floor Chase & Frosted Glass
    _f("Impactamt", "Impact Glint Amount", 0.0, 0.0, 2.0, "Master intensity of the crash/smash anime starburst impact glints.", section=True),
    _f("Impactposx", "Impact Center X", 0.52, 0.0, 1.0, "Normalized horizontal center of the impact burst."),
    _f("Impactposy", "Impact Center Y", 0.64, 0.0, 1.0, "Normalized vertical center of the impact burst."),
    _i("Impactframe", "Impact Frame", -1, -1, 5000, "Plate frame the impact burst triggers on; -1 = periodic burst every 0.85s."),
    _f("Impactdur", "Impact Duration", 6.0, 1.0, 24.0, "Duration of the impact burst envelope in frames."),
    _f("Impactshake", "Impact Cam Shake", 0.0, 0.0, 1.0, "Damped spring camera impulse shake amplitude on impact."),
    _f("Chaseboost", "Floor Chase Boost", 0.0, 0.0, 1.0, "Midtone unsharp/structure boost so floor grout/plank lines read crisply."),
    _f("Chasespeedlines", "Chase Speed Lines", 0.0, 0.0, 1.0, "Subtle comic radial speed streaks strictly in the outer 18% frame border."),
    _f("Frostamt", "Frosted Glass Amount", 0.0, 0.0, 1.0, "Master intensity of the stylized frosted glass post effect."),
    _t("Frostuseid", "Frost Use ID Matte", 0, "Use the ID matte blue channel as the frost mask instead of the rectangle."),
    _f("Frostx0", "Frost Rect X0", 0.08, 0.0, 1.0, "Left edge of the frosted glass rectangle."),
    _f("Frosty0", "Frost Rect Y0", 0.10, 0.0, 1.0, "Bottom edge of the frosted glass rectangle."),
    _f("Frostx1", "Frost Rect X1", 0.58, 0.0, 1.0, "Right edge of the frosted glass rectangle."),
    _f("Frosty1", "Frost Rect Y1", 0.92, 0.0, 1.0, "Top edge of the frosted glass rectangle."),
    _f("Frostblur", "Frost Diffusion Blur", 0.65, 0.0, 1.5, "Anisotropic frosted diffusion blur radius (x12 px)."),
    _f("Frostbands", "Frost Etch Bands", 0.70, 0.0, 1.5, "Crisp toon-stepped diagonal frost etch band intensity at 35 degrees."),
    _i("Slamframe", "Door Slam Frame", -1, -1, 5000, "Plate frame the door-slam shake triggers on; -1 = disabled."),
    _f("Slamshake", "Door Slam Shake", 0.0, 0.0, 1.0, "Damped spring camera impulse shake amplitude on door slam."),
]

# Film304 page quick controls: (name, label, target comp path, target par, kind, default, min, max)
FILM304_QUICK = [
    ("Film304contouralpha", "Arnold Contour Alpha Ink", "/project1/source_ingest", "Contouralpha", "Float", 0.0, 0.0, 1.0),
    ("Film304shotfxenable", "Shot FX Enable", "/project1/film304_shot_fx", "Shotfxenable", "Toggle", 0, None, None),
    ("Film304shotfxmix", "Shot FX Mix", "/project1/film304_shot_fx", "Shotfxmix", "Float", 1.0, 0.0, 1.0),
    ("Film304spiderrim", "Spider Rim", "/project1/film304_shot_fx", "Spiderrim", "Float", 0.0, 0.0, 1.5),
    ("Film304eyethrob", "Eye Throb", "/project1/film304_shot_fx", "Eyethrob", "Float", 0.0, 0.0, 2.0),
    ("Film304buzzflicker", "Buzz Flicker", "/project1/film304_shot_fx", "Buzzflicker", "Float", 0.0, 0.0, 1.5),
    ("Film304steamamt", "Coffee Steam", "/project1/film304_shot_fx", "Steamamt", "Float", 0.0, 0.0, 1.5),
    ("Film304impactamt", "Impact Glints", "/project1/film304_shot_fx", "Impactamt", "Float", 0.0, 0.0, 2.0),
    ("Film304frostamt", "Frosted Glass", "/project1/film304_shot_fx", "Frostamt", "Float", 0.0, 0.0, 1.0),
    ("Film304haloguard", "Halo Guard", "/project1/film304_shot_fx", "Haloguard", "Float", 0.0, 0.0, 1.0),
]

CONTOURALPHA_SPEC = {
    "name": "Contouralpha", "kind": "Float", "label": "Arnold Contour Alpha Ink",
    "default": 0.0, "min": 0.0, "max": 1.0,
    "help": "Multiplies linear EXR RGB by (1 - Contouralpha * A) before tone mapping. Set 0.90 for Arnold contour-filter EXRs; 0.0 for opaque-alpha EXRs.",
}

TIME_EXPR = (
    "(float(op('/project1').par.Plateframe.eval()) / 24.0) if "
    "(parent().par.Fxtimesource.eval() == 'plate_frame' or "
    "(parent().par.Fxtimesource.eval() == 'auto' and not int(op('/project1').par.Plateplay.eval()))) "
    "else absTime.seconds"
)
FRAME_EXPR = (
    "float(op('/project1').par.Plateframe.eval()) if "
    "(parent().par.Fxtimesource.eval() == 'plate_frame' or "
    "(parent().par.Fxtimesource.eval() == 'auto' and not int(op('/project1').par.Plateplay.eval()))) "
    "else (absTime.seconds * 24.0)"
)

PRESET_MANAGER_CODE = r"""# preset_manager -- JSON Preset Library (presets/*.json) with ShotFX-aware reset logic
import json
import os
import re

PRESETS_DIR = project.folder.replace('\\', '/') + '/presets'
SCHEMA_VERSION = 'melodia.ecosystem.preset.v2'


def _sanitize_id(raw):
    s = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(raw or 'custom_preset').strip()).strip('_')
    return s or 'custom_preset'


def scan_presets():
    os.makedirs(PRESETS_DIR, exist_ok=True)
    items = []
    for fn in sorted(os.listdir(PRESETS_DIR)):
        if not fn.lower().endswith('.json'):
            continue
        fp = f'{PRESETS_DIR}/{fn}'
        try:
            with open(fp, 'r', encoding='utf-8') as f:
                data = json.load(f)
            pid = data.get('id') or fn[:-5]
            label = data.get('name') or pid
            items.append((pid, label, fp, data))
        except Exception as exc:
            print('[PRESET] Skip invalid', fp, exc)
    names = [it[0] for it in items] or ['01_Clean_Plate_Neutral']
    labels = [it[1] for it in items] or ['01 Clean Plate Neutral']

    p1 = op('/project1')
    pd = op('/project1/portfolio_delivery')
    for target in (p1, pd):
        if target and hasattr(target.par, 'Preset'):
            cur = target.par.Preset.eval()
            target.par.Preset.menuNames = names
            target.par.Preset.menuLabels = labels
            if cur in names:
                target.par.Preset.val = cur
    return items


def _reset_shotfx_defaults(p1):
    for pg in p1.customPages:
        if pg.name == 'ShotFX':
            for par in pg.pars:
                if par.style in ('Pulse', 'Momentary', 'Header'):
                    continue
                try:
                    par.val = par.default
                except Exception:
                    pass


def apply_preset(preset_id):
    p1 = op('/project1')
    fp = f'{PRESETS_DIR}/{preset_id}.json'
    if not os.path.exists(fp):
        scan_presets()
        return f'preset missing: {preset_id}'
    with open(fp, 'r', encoding='utf-8') as f:
        data = json.load(f)
    params = data.get('params', {})
    # ShotFX hygiene: legacy presets (no Shotfxenable key) hard-disable shot FX;
    # shot presets first reset every ShotFX param to default so no previous
    # shot's steam/frost/impact/eyes leak into the new look.
    if hasattr(p1.par, 'Shotfxenable'):
        if 'Shotfxenable' not in params:
            try:
                p1.par.Shotfxenable.val = 0
            except Exception:
                pass
        else:
            _reset_shotfx_defaults(p1)
    applied = 0
    for k, v in params.items():
        if hasattr(p1.par, k):
            par = getattr(p1.par, k)
            try:
                if par.isMenu and str(v) not in par.menuNames:
                    continue
                par.val = v
                applied += 1
            except Exception as exc:
                print(f'[PRESET] Failed setting {k}={v}: {exc}')
    if hasattr(p1.par, 'Preset') and preset_id in p1.par.Preset.menuNames:
        p1.par.Preset.val = preset_id
    return f'applied {preset_id} ({applied} params)'


def save_preset(raw_name):
    p1 = op('/project1')
    pid = _sanitize_id(raw_name)
    pages_to_capture = ('WaterVFX', 'StylizeToon', 'NikkiCouture', 'FilmGrade', 'ShotFX')
    params = {}
    for pg in p1.customPages:
        if pg.name in pages_to_capture:
            for par in pg.pars:
                if par.style in ('Pulse', 'Momentary', 'Header'):
                    continue
                params[par.name] = par.eval()
    payload = {
        'schema': SCHEMA_VERSION,
        'id': pid,
        'name': str(raw_name or pid).strip(),
        'category': 'User Curated',
        'description': 'Saved from Melodia Studio UI',
        'include_source': False,
        'params': params,
    }
    os.makedirs(PRESETS_DIR, exist_ok=True)
    fp = f'{PRESETS_DIR}/{pid}.json'
    with open(fp, 'w', encoding='utf-8') as f:
        json.dump(payload, f, indent=2)
        f.write('\n')
    scan_presets()
    if hasattr(p1.par, 'Preset') and pid in p1.par.Preset.menuNames:
        p1.par.Preset.val = pid
    return f'saved {fp}'


def delete_preset(preset_id):
    if preset_id == '01_Clean_Plate_Neutral':
        return 'protected: 01_Clean_Plate_Neutral'
    fp = f'{PRESETS_DIR}/{preset_id}.json'
    if os.path.exists(fp):
        os.remove(fp)
    scan_presets()
    p1 = op('/project1')
    if hasattr(p1.par, 'Preset') and '01_Clean_Plate_Neutral' in p1.par.Preset.menuNames:
        p1.par.Preset.val = '01_Clean_Plate_Neutral'
        apply_preset('01_Clean_Plate_Neutral')
    return f'deleted {preset_id}'
"""

TD_TEMPLATE = r"""
import json

p1 = op('/project1')
SHOTFX_SPEC = __SHOTFX_SPEC_JSON__
SHD_SPIDER = __SHD_SPIDER_JSON__
SHD_ATMO = __SHD_ATMO_JSON__
SHD_GRAPHIC = __SHD_GRAPHIC_JSON__
SHD_PLATE_NORM = __SHD_PLATE_JSON__
PRESET_MANAGER_CODE = __PRESET_MANAGER_JSON__
FILM304_CONTROL_CODE = __FILM304_CONTROL_JSON__
CONTOUR_SPEC = __CONTOUR_JSON__
FILM304_QUICK = __FILM304_QUICK_JSON__
TIME_EXPR = __TIME_EXPR_JSON__
FRAME_EXPR = __FRAME_EXPR_JSON__
SRC_PAGE_SPECS = __SRC_PAGE_SPECS_JSON__

__BUILD_PAGE_HELPER__


def mk(parent_comp, cls, name, x, y, color=None, comment=''):
    old = parent_comp.op(name)
    if old is not None:
        old.destroy()
    o = parent_comp.create(cls, name)
    o.nodeX = int(round(x / 200.0) * 200)
    o.nodeY = int(round(y / 200.0) * 200)
    if color is not None:
        o.color = color
    if comment:
        o.comment = comment
    return o


def wire(src, dst, src_idx=0, dst_idx=0):
    if dst_idx < len(dst.inputConnectors):
        dst.inputConnectors[dst_idx].disconnect()
    src.outputConnectors[src_idx].connect(dst.inputConnectors[dst_idx])


def wire_comp(src_comp, out_name, dst_comp, in_name):
    sc = next(c for c in src_comp.outputConnectors if c.outOP and c.outOP.name == out_name)
    dc = next(c for c in dst_comp.inputConnectors if c.inOP and c.inOP.name == in_name)
    dc.disconnect()
    sc.connect(dc)


# ---------------------------------------------------------------------------
# 0. Capture current SourceScene values (user's live plate state) for restore
# ---------------------------------------------------------------------------
si = op('/project1/source_ingest')
fg = op('/project1/film_grade_stack')
wp = op('/project1/water_post_apply')
pd = op('/project1/portfolio_delivery')

def capture_page_vals(comp, page_name):
    vals = {}
    for pg in comp.customPages:
        if pg.name == page_name:
            for par in pg.pars:
                if par.style in ('Pulse', 'Momentary', 'Header'):
                    continue
                try:
                    vals[par.name] = par.eval()
                except Exception:
                    pass
    return vals

si_vals = capture_page_vals(si, 'SourceScene')

# ---------------------------------------------------------------------------
# 1. Rebuild SourceScene page on source_ingest with Contouralpha after Plateautoexr
# ---------------------------------------------------------------------------
new_src_specs = []
inserted = False
for sp in SRC_PAGE_SPECS:
    new_src_specs.append(sp)
    if sp['name'] == 'Plateautoexr' and not inserted:
        new_src_specs.append(CONTOUR_SPEC)
        inserted = True
if not inserted:
    new_src_specs.append(CONTOUR_SPEC)

build_page_on_comp(si, 'SourceScene', new_src_specs, clear_existing=True)
for nm, v in si_vals.items():
    par = getattr(si.par, nm, None)
    if par is not None:
        try:
            par.val = v
        except Exception:
            pass

# Rebuild /project1 SourceScene page identically, then two-way bind everything
p1_src_vals = capture_page_vals(p1, 'SourceScene')
build_page_on_comp(p1, 'SourceScene', new_src_specs, clear_existing=True)
for nm, v in p1_src_vals.items():
    par = getattr(p1.par, nm, None)
    if par is not None:
        try:
            par.val = v
        except Exception:
            pass

rebind_src = 0
for sp in new_src_specs:
    if sp.get('kind') == 'Pulse':
        continue
    pnm = sp['name']
    if sp.get('kind') == 'RGB':
        for suf in ('r', 'g', 'b'):
            par = getattr(p1.par, pnm + suf, None)
            if par is not None and hasattr(si.par, pnm + suf):
                par.bindExpr = "op('/project1/source_ingest').par." + pnm + suf
                par.mode = ParMode.BIND
                rebind_src += 1
    else:
        par = getattr(p1.par, pnm, None)
        if par is not None and hasattr(si.par, pnm):
            par.bindExpr = "op('/project1/source_ingest').par." + pnm
            par.mode = ParMode.BIND
            rebind_src += 1

# Restore si values once more through the now-bound p1 masters (bind push may have overwritten)
for nm, v in si_vals.items():
    par = getattr(si.par, nm, None)
    if par is not None:
        try:
            par.val = v
        except Exception:
            pass

# ---------------------------------------------------------------------------
# 2. Arnold contour-alpha shader + uPlate.z uniform on pass_plate_norm
# ---------------------------------------------------------------------------
pn = si.op('pass_plate_norm')
shd_pn = si.op('shd_plate_norm')
if shd_pn:
    shd_pn.text = SHD_PLATE_NORM
if pn:
    pn.par.vec0valuez.expr = 'float(parent().par.Contouralpha.eval())'

# ---------------------------------------------------------------------------
# 3. Build /project1/film304_shot_fx COMP + internal network
# ---------------------------------------------------------------------------
fx = p1.op('film304_shot_fx')
if fx is None:
    fx = p1.create(baseCOMP, 'film304_shot_fx')
fx.nodeX = 200
fx.nodeY = -600
fx.nodeWidth = 160
fx.nodeHeight = 130
fx.color = (0.72, 0.36, 0.58)
fx.comment = 'Stage 4.5: Shot-Specific VFX (Spider / Buzz-Lamp & Steam / Impact & Frosted Glass)'

# wipe internal network for clean idempotent rebuild
for ch in list(fx.children):
    ch.destroy()

build_page_on_comp(fx, 'ShotFX', SHOTFX_SPEC, clear_existing=True)

# out_master FIRST (display output-first rule)
fx_out = mk(fx, outTOP, 'out_master', 1800, 200, (0.48, 0.40, 0.14))
fx_out.display = True
fx_out.viewer = True

# inputs column X=-600
in_b = mk(fx, inTOP, 'in_beauty', -600, 200)
in_d = mk(fx, inTOP, 'in_depth', -600, 0)
in_n = mk(fx, inTOP, 'in_normal', -600, -200)
in_i = mk(fx, inTOP, 'in_id_matte', -600, -400)
in_r = mk(fx, inTOP, 'in_raw', -600, -600)


def make_fx_glsl(name, dat_name, shader, x, y, inputs):
    dat = mk(fx, textDAT, dat_name, x, y + 200, (0.20, 0.24, 0.36))
    dat.text = shader
    g = mk(fx, glslmultiTOP, name, x, y, (0.58, 0.30, 0.48))
    g.par.glslversion = 'glsl430'
    g.par.pixeldat = dat.path
    g.par.format = 'rgba16float'
    for idx, src in enumerate(inputs):
        wire(src, g, 0, idx)
    g.par.vec0name = 'uTime'
    g.par.vec0valuex.expr = TIME_EXPR
    g.par.vec0valuey.expr = FRAME_EXPR
    return g, dat


# Stage A: spider fx
gA, dA = make_fx_glsl('pass_spider_fx', 'shd_spider_fx', SHD_SPIDER, -200, 200, [in_b, in_d, in_n, in_i])
gA.par.vec1name = 'uRim'
gA.par.vec1valuex.expr = 'float(parent().par.Spiderrim.eval())'
gA.par.vec1valuey.expr = 'float(parent().par.Spiderlift.eval())'
gA.par.vec1valuez.expr = 'float(parent().par.Rimdarkgate.eval())'
gA.par.vec1valuew.expr = 'float(parent().par.Haloguard.eval())'
gA.par.vec2name = 'uRimColor'
gA.par.vec2valuex.expr = 'float(parent().par.Rimcolorr.eval())'
gA.par.vec2valuey.expr = 'float(parent().par.Rimcolorg.eval())'
gA.par.vec2valuez.expr = 'float(parent().par.Rimcolorb.eval())'
gA.par.vec2valuew.expr = 'float(parent().par.Spidergloss.eval())'
gA.par.vec3name = 'uHatch'
gA.par.vec3valuex.expr = 'float(parent().par.Hatchamt.eval())'
gA.par.vec3valuey.expr = 'float(parent().par.Hatchangle.eval())'
gA.par.vec3valuez.expr = 'float(parent().par.Hatchscale.eval())'
gA.par.vec3valuew.expr = 'parent().par.Eyemode.menuIndex'
gA.par.vec4name = 'uEye0'
gA.par.vec4valuex.expr = 'float(parent().par.Eyethrob.eval())'
gA.par.vec4valuey.expr = 'float(parent().par.Eyegain.eval())'
gA.par.vec4valuez.expr = 'float(parent().par.Eyethrobrate.eval())'
gA.par.vec4valuew.expr = 'float(parent().par.Eyethrobdepth.eval())'
gA.par.vec5name = 'uEye1'
gA.par.vec5valuex.expr = 'float(parent().par.Eyeposx.eval())'
gA.par.vec5valuey.expr = 'float(parent().par.Eyeposy.eval())'
gA.par.vec5valuez.expr = 'float(parent().par.Eyeradius.eval())'
gA.par.vec6name = 'uEyeColor'
gA.par.vec6valuex.expr = 'float(parent().par.Eyecolorr.eval())'
gA.par.vec6valuey.expr = 'float(parent().par.Eyecolorg.eval())'
gA.par.vec6valuez.expr = 'float(parent().par.Eyecolorb.eval())'

# Stage B: atmosphere fx
gB, dB = make_fx_glsl('pass_atmosphere_fx', 'shd_atmosphere_fx', SHD_ATMO, 200, 200, [gA, in_d, in_r])
gB.par.vec1name = 'uBuzz0'
gB.par.vec1valuex.expr = 'float(parent().par.Buzzflicker.eval())'
gB.par.vec1valuey.expr = 'float(parent().par.Buzzrate.eval())'
gB.par.vec1valuez.expr = 'float(parent().par.Buzzdepth.eval())'
gB.par.vec1valuew.expr = 'float(parent().par.Buzzradius.eval())'
gB.par.vec2name = 'uBuzz1'
gB.par.vec2valuex.expr = 'float(parent().par.Buzzposx.eval())'
gB.par.vec2valuey.expr = 'float(parent().par.Buzzposy.eval())'
gB.par.vec3name = 'uBuzzColor'
gB.par.vec3valuex.expr = 'float(parent().par.Buzzcolorr.eval())'
gB.par.vec3valuey.expr = 'float(parent().par.Buzzcolorg.eval())'
gB.par.vec3valuez.expr = 'float(parent().par.Buzzcolorb.eval())'
gB.par.vec4name = 'uSteam0'
gB.par.vec4valuex.expr = 'float(parent().par.Steamamt.eval())'
gB.par.vec4valuey.expr = 'float(parent().par.Steamposx.eval())'
gB.par.vec4valuez.expr = 'float(parent().par.Steamposy.eval())'
gB.par.vec4valuew.expr = 'float(parent().par.Steamscale.eval())'
gB.par.vec5name = 'uSteam1'
gB.par.vec5valuex.expr = 'float(parent().par.Steamspeed.eval())'
gB.par.vec5valuey.expr = 'float(parent().par.Steamcurl.eval())'
gB.par.vec5valuez.expr = 'float(parent().par.Steamink.eval())'

# Stage C: graphic fx
gC, dC = make_fx_glsl('pass_graphic_fx', 'shd_graphic_fx', SHD_GRAPHIC, 600, 200, [gB, in_i, in_d])
gC.par.vec1name = 'uImpact0'
gC.par.vec1valuex.expr = 'float(parent().par.Impactamt.eval())'
gC.par.vec1valuey.expr = 'float(parent().par.Impactposx.eval())'
gC.par.vec1valuez.expr = 'float(parent().par.Impactposy.eval())'
gC.par.vec1valuew.expr = 'float(parent().par.Impactframe.eval())'
gC.par.vec2name = 'uImpact1'
gC.par.vec2valuex.expr = 'float(parent().par.Impactdur.eval())'
gC.par.vec2valuey.expr = 'float(parent().par.Impactshake.eval())'
gC.par.vec2valuez.expr = 'float(parent().par.Slamframe.eval())'
gC.par.vec2valuew.expr = 'float(parent().par.Slamshake.eval())'
gC.par.vec3name = 'uChase'
gC.par.vec3valuex.expr = 'float(parent().par.Chaseboost.eval())'
gC.par.vec3valuey.expr = 'float(parent().par.Chasespeedlines.eval())'
gC.par.vec4name = 'uFrost0'
gC.par.vec4valuex.expr = 'float(parent().par.Frostamt.eval())'
gC.par.vec4valuey.expr = '1.0 if int(parent().par.Frostuseid.eval()) else 0.0'
gC.par.vec4valuez.expr = 'float(parent().par.Frostblur.eval())'
gC.par.vec4valuew.expr = 'float(parent().par.Frostbands.eval())'
gC.par.vec5name = 'uFrost1'
gC.par.vec5valuex.expr = 'float(parent().par.Frostx0.eval())'
gC.par.vec5valuey.expr = 'float(parent().par.Frosty0.eval())'
gC.par.vec5valuez.expr = 'float(parent().par.Frostx1.eval())'
gC.par.vec5valuew.expr = 'float(parent().par.Frosty1.eval())'

# Mix & bypass
cr = mk(fx, crossTOP, 'cross_shotfx_mix', 1000, 200)
cr.par.cross.expr = 'float(parent().par.Shotfxmix.eval())'
wire(in_b, cr, 0, 0)
wire(gC, cr, 0, 1)

sw = mk(fx, switchTOP, 'sw_shotfx_bypass', 1400, 200)
wire(in_b, sw, 0, 0)
wire(cr, sw, 0, 1)
sw.par.index.expr = '1 if int(parent().par.Shotfxenable.eval()) else 0'
wire(sw, fx_out, 0, 0)

# hug docked companions cleanly below their hosts (spread 0/140/280)
docked = [c for c in fx.children if c.dock is not None]
by_host = {}
for c in docked:
    by_host.setdefault(c.dock.name, []).append(c)
for host_name, members in by_host.items():
    host = fx.op(host_name)
    if host is None:
        continue
    for idx, c in enumerate(sorted(members, key=lambda o: o.name)):
        c.nodeX = host.nodeX + idx * 140
        c.nodeY = host.nodeY - 120

# enclosing annotation
non_ann = [c for c in fx.children if c.type != 'annotate']
if fx.op('ann_shotfx'):
    fx.op('ann_shotfx').destroy()
xs = [c.nodeX for c in non_ann]
ys = [c.nodeY for c in non_ann]
ann = fx.create(annotateCOMP, 'ann_shotfx')
ann.nodeX = min(xs) - 70
ann.nodeY = min(ys) - 70
ann.nodeWidth = max(xs) - min(xs) + 140
ann.nodeHeight = max(ys) - min(ys) + 240
if hasattr(ann.par, 'Titletext'):
    ann.par.Titletext = 'Film 304 Shot-Specific VFX (Spider / Buzz-Lamp & Steam / Impact & Frosted Glass)'
if hasattr(ann.par, 'encloseops'):
    ann.par.encloseops = True
try:
    ann.utility = True
except Exception:
    pass

# ---------------------------------------------------------------------------
# 4. /project1 ShotFX page + two-way bind
# ---------------------------------------------------------------------------
build_page_on_comp(p1, 'ShotFX', SHOTFX_SPEC, clear_existing=True)
bound_fx = 0
for sp in SHOTFX_SPEC:
    pnm = sp['name']
    if sp.get('kind') == 'RGB':
        for suf in ('r', 'g', 'b'):
            par = getattr(p1.par, pnm + suf, None)
            if par is not None and hasattr(fx.par, pnm + suf):
                par.bindExpr = "op('/project1/film304_shot_fx').par." + pnm + suf
                par.mode = ParMode.BIND
                bound_fx += 1
    else:
        par = getattr(p1.par, pnm, None)
        if par is not None and hasattr(fx.par, pnm):
            par.bindExpr = "op('/project1/film304_shot_fx').par." + pnm
            par.mode = ParMode.BIND
            bound_fx += 1

# ---------------------------------------------------------------------------
# 5. Film304 quick-control bindings at bottom of /project1 Film304 page
# ---------------------------------------------------------------------------
f304 = next((pg for pg in p1.customPages if pg.name == 'Film304'), None)
quick_added = 0
if f304 is not None:
    # destroy stale quick params for idempotency
    for nm, _lbl, _comp, _tp, _kind, _dv, _mn, _mx in FILM304_QUICK:
        ex = getattr(p1.par, nm, None)
        if ex is not None:
            try:
                ex.destroy()
            except Exception:
                pass
    for qidx, (nm, lbl, comp_path, tgt, kind, dv, mn, mx) in enumerate(FILM304_QUICK):
        if kind == 'Toggle':
            tup = f304.appendToggle(nm, label=lbl)
        else:
            tup = f304.appendFloat(nm, label=lbl)
        qp = tup[0]
        qp.default = dv
        try:
            qp.val = dv
        except Exception:
            pass
        if mn is not None:
            qp.min = mn; qp.normMin = mn; qp.clampMin = True
        if mx is not None:
            qp.max = mx; qp.normMax = mx; qp.clampMax = True
        qp.help = 'Quick control bound to ' + comp_path + '.' + tgt
        if qidx == 0:
            qp.startSection = True
        qp.bindExpr = "op('" + comp_path + "').par." + tgt
        qp.mode = ParMode.BIND
        quick_added += 1

# ---------------------------------------------------------------------------
# 6. Wire into canonical chain on /project1
# ---------------------------------------------------------------------------
wire_comp(wp, 'out_master', fx, 'in_beauty')
wire_comp(si, 'out_depth', fx, 'in_depth')
wire_comp(si, 'out_normal', fx, 'in_normal')
wire_comp(si, 'out_id_matte', fx, 'in_id_matte')
wire_comp(si, 'out_beauty', fx, 'in_raw')
# replace direct water_post_apply -> film_grade_stack beauty with shot fx output
wire_comp(fx, 'out_master', fg, 'in_beauty')

# ---------------------------------------------------------------------------
# 7. Update preset_manager + film304_control DATs
# ---------------------------------------------------------------------------
pm = pd.op('preset_manager')
if pm:
    pm.text = PRESET_MANAGER_CODE
ctrl = op('/project1/film304_suite/film304_control')
if ctrl:
    ctrl.text = FILM304_CONTROL_CODE

fx_out.cook(force=True)
p1out = op('/project1/out1')
if p1out:
    p1out.cook(force=True)

result = {
    'rebind_src': rebind_src,
    'bound_fx': bound_fx,
    'quick_added': quick_added,
    'fx_children': len(fx.children),
    'fx_errors': fx.errors(recurse=True),
    'si_errors': si.errors(recurse=True),
    'ann_rect': (ann.nodeX, ann.nodeY, ann.nodeWidth, ann.nodeHeight),
}
"""


def _load_control_template() -> str:
    return (ROOT_DIR / "tools" / "ecosystem" / "film304_control_template.py").read_text(encoding="utf-8")


def run_build() -> dict:
    code = TD_TEMPLATE
    code = code.replace("__SHOTFX_SPEC_JSON__", repr(SHOTFX_PAGE_SPEC))
    code = code.replace("__SHD_SPIDER_JSON__", repr(SHD_SPIDER_FX))
    code = code.replace("__SHD_ATMO_JSON__", repr(SHD_ATMOSPHERE_FX))
    code = code.replace("__SHD_GRAPHIC_JSON__", repr(SHD_GRAPHIC_FX))
    code = code.replace("__SHD_PLATE_JSON__", repr(SHD_PLATE_NORMALIZE_V2))
    code = code.replace("__PRESET_MANAGER_JSON__", repr(PRESET_MANAGER_CODE))
    code = code.replace("__FILM304_CONTROL_JSON__", repr(_load_control_template()))
    code = code.replace("__CONTOUR_JSON__", repr(CONTOURALPHA_SPEC))
    code = code.replace("__FILM304_QUICK_JSON__", repr(FILM304_QUICK))
    code = code.replace("__TIME_EXPR_JSON__", repr(TIME_EXPR))
    code = code.replace("__FRAME_EXPR_JSON__", repr(FRAME_EXPR))
    code = code.replace("__SRC_PAGE_SPECS_JSON__", repr(list(PAGE_SPECS["SourceScene"])))
    code = code.replace("__BUILD_PAGE_HELPER__", TD_BUILD_PAGE_HELPER)
    indented = chr(10).join(("    " + ln if ln.strip() else ln) for ln in code.splitlines())
    wrapped = (
        "import traceback" + chr(10) + "try:" + chr(10) + indented + chr(10)
        + "except Exception:" + chr(10) + "    result = {'build_error': traceback.format_exc()}"
    )
    return execute_python(wrapped, timeout=120)


# ---------------------------------------------------------------------------
# Shot preset JSONs 17..24
# ---------------------------------------------------------------------------
def _rgb_keys(prefix, rgb):
    return {prefix + "r": rgb[0], prefix + "g": rgb[1], prefix + "b": rgb[2]}


def shot_presets() -> dict:
    presets = {}

    p17 = {
        "Shotfxenable": 1, "Toonenable": 1, "Toonmix": 0.45, "Brushradius": 1.6, "Inkstrength": 0.55,
        "Gradeenable": 1, "Grademix": 1.0, "Exposure": 0.05, "Contrast": 1.14, "Filmtemp": -0.08,
        "Cdllift": 0.02, "Cdlgamma": 1.06, "Bloomthresh": 0.92, "Bloomintensity": 0.14,
        "Halationamt": 0.16, "Filmvignette": 0.36, "Filmgrain": 0.09, "Displaytransform": "aces_filmic",
        "Spiderrim": 0.85, "Spiderlift": 0.045, "Rimdarkgate": 0.24,
        "Eyemode": "auto_luma_roi", "Eyethrob": 0.85, "Eyegain": 1.35, "Eyethrobrate": 1.8,
        "Eyethrobdepth": 0.45, "Eyeposx": 0.68, "Eyeposy": 0.09, "Eyeradius": 0.16,
        "Buzzflicker": 0.85, "Buzzrate": 11.0, "Buzzdepth": 0.14, "Buzzposx": 0.55, "Buzzposy": 0.78,
        "Buzzradius": 0.75,
    }
    p17.update(_rgb_keys("Rimcolor", (0.72, 0.86, 1.0)))
    p17.update(_rgb_keys("Eyecolor", (1.0, 0.58, 0.26)))
    p17.update(_rgb_keys("Buzzcolor", (1.0, 0.74, 0.38)))
    presets["17_Shot12_Spider_Reveal"] = (
        "17 Shot12 Spider Reveal",
        "SC012 spider hero reveal: dark-gated cool rim + subtle twin-eye throb + amber buzz-lamp flicker over the breakroom plate.",
        p17,
    )

    p18 = {
        "Shotfxenable": 1, "Toonenable": 1, "Toonmix": 0.60, "Brushradius": 1.8, "Inkstrength": 0.72,
        "Ssaostrength": 0.45, "Gradeenable": 1, "Grademix": 1.0, "Exposure": 0.10, "Contrast": 1.24,
        "Cdllift": 0.01, "Cdlgamma": 1.02, "Bloomthresh": 0.85, "Bloomintensity": 0.20,
        "Halationamt": 0.14, "Filmvignette": 0.42, "Filmgrain": 0.08,
        "Spiderrim": 0.45, "Spidergloss": 1.05, "Hatchamt": 0.75, "Hatchangle": 45.0, "Hatchscale": 16.0,
        "Eyemode": "macro_twin", "Eyethrob": 1.05, "Eyegain": 2.0, "Eyethrobrate": 1.4,
        "Eyethrobdepth": 0.35, "Eyeposx": 0.50, "Eyeposy": 0.48, "Eyeradius": 0.24,
    }
    p18.update(_rgb_keys("Eyecolor", (0.92, 0.96, 1.0)))
    presets["18_Shot38_Spider_Macro"] = (
        "18 Shot38 Spider Macro",
        "Shot 38 macro proofing: compound wet-specular eyes, diagonal engraving hatch, carapace gloss.",
        p18,
    )

    p19 = {
        "Shotfxenable": 1, "Toonenable": 1, "Toonmix": 0.55, "Brushradius": 1.6, "Inkstrength": 0.65,
        "Gradeenable": 1, "Grademix": 1.0, "Exposure": 0.15, "Contrast": 1.08, "Cdllift": 0.04,
        "Cdlgamma": 1.05, "Filmvignette": 0.22, "Filmgrain": 0.07,
        "Spiderrim": 0.35, "Spidergloss": 0.55,
        "Eyemode": "macro_twin", "Eyethrob": 0.75, "Eyegain": 1.35, "Eyethrobrate": 2.6,
        "Eyethrobdepth": 0.45, "Eyeposx": 0.50, "Eyeposy": 0.52, "Eyeradius": 0.20,
    }
    p19.update(_rgb_keys("Eyecolor", (0.96, 0.98, 1.0)))
    presets["19_Shot21_Spider_Eye_Flicker"] = (
        "19 Shot21 Spider Eye Flicker",
        "Shot 21-2: macro twin-eye flicker at 2.6 Hz with cool white speculars.",
        p19,
    )

    p20 = {
        "Shotfxenable": 1, "Toonenable": 1, "Toonmix": 0.65, "Brushradius": 1.8, "Inkstrength": 0.80,
        "Gradeenable": 1, "Grademix": 1.0, "Exposure": 0.12, "Contrast": 1.22, "Filmsat": 1.08,
        "Bloomthresh": 0.84, "Bloomintensity": 0.22, "Filmvignette": 0.26, "Filmgrain": 0.08,
        "Impactamt": 1.25, "Impactposx": 0.54, "Impactposy": 0.64, "Impactframe": -1,
        "Impactdur": 6.0, "Impactshake": 0.45, "Chasespeedlines": 0.35,
    }
    presets["20_Shot26_Crash_Impact_Glints"] = (
        "20 Shot26 Crash Impact Glints",
        "Shot 26 crash/smash: crisp anime starburst impact glints + radial speed streaks + camera impulse shake.",
        p20,
    )

    p21 = {
        "Shotfxenable": 1, "Toonenable": 1, "Toonmix": 0.62, "Brushradius": 1.5, "Inkstrength": 0.70,
        "Celsteps": 5, "Normalcel": 0.30, "Papergrain": 0.20,
        "Gradeenable": 1, "Grademix": 1.0, "Exposure": -0.35, "Contrast": 1.15, "Cdllift": 0.01,
        "Cdlgamma": 0.95, "Filmsat": 1.04, "Bloomthresh": 0.92, "Bloomintensity": 0.05,
        "Halationamt": 0.06, "Filmvignette": 0.24, "Filmgrain": 0.08,
        "Chaseboost": 0.70, "Chasespeedlines": 0.25, "Spiderrim": 0.30, "Rimdarkgate": 0.20,
        "Eyemode": "auto_luma_roi", "Eyethrob": 0.45, "Eyegain": 1.1, "Eyethrobrate": 3.5,
        "Eyethrobdepth": 0.45, "Eyeposx": 0.12, "Eyeposy": 0.28, "Eyeradius": 0.12,
    }
    p21.update(_rgb_keys("Eyecolor", (1.0, 0.85, 0.65)))
    presets["21_Shot35_Floor_Chase_Calibrated"] = (
        "21 Shot35 Floor Chase Calibrated",
        "Shot 35 floor chase: highlight-safe calibrated exposure, midtone structure boost, subtle border speed lines.",
        p21,
    )

    p22 = {
        "Shotfxenable": 1, "Toonenable": 1, "Toonmix": 0.45, "Brushradius": 0.8, "Bilateralamt": 0.35,
        "Inkstrength": 0.65, "Sobelthickness": 1.0, "Papergrain": 0.16, "Ssaostrength": 0.12,
        "Gradeenable": 1, "Grademix": 1.0, "Exposure": -0.20, "Contrast": 1.12, "Cdllift": 0.0,
        "Cdlgamma": 0.96, "Bloomthresh": 1.20, "Bloomintensity": 0.0, "Halationamt": 0.0,
        "Filmvignette": 0.18, "Filmgrain": 0.07,
        "Spiderrim": 0.0, "Spiderlift": 0.0, "Haloguard": 1.0,
        "Eyemode": "glint_only", "Eyethrob": 0.40, "Eyegain": 1.1, "Eyethrobrate": 2.0, "Eyethrobdepth": 0.35,
    }
    presets["22_Shot54_Ceiling_Stalk_HaloGuard"] = (
        "22 Shot54 Ceiling Stalk HaloGuard",
        "Shot 54 ceiling stalk: full halo-guard so the dark silhouette never glows against the bright ceiling.",
        p22,
    )

    p23 = {
        "Shotfxenable": 1, "Toonenable": 1, "Toonmix": 0.60, "Brushradius": 1.8, "Inkstrength": 0.72,
        "Papergrain": 0.22, "Gradeenable": 1, "Grademix": 1.0, "Exposure": 0.0, "Contrast": 1.08,
        "Cdllift": 0.03, "Cdlgamma": 1.02, "Bloomthresh": 0.90, "Bloomintensity": 0.08,
        "Halationamt": 0.08, "Filmvignette": 0.18, "Filmgrain": 0.07,
        "Frostamt": 0.88, "Frostuseid": 0, "Frostx0": 0.06, "Frosty0": 0.12, "Frostx1": 0.46,
        "Frosty1": 0.90, "Frostblur": 0.75, "Frostbands": 0.80, "Slamframe": -1, "Slamshake": 0.0,
    }
    presets["23_Shots41_43_47_Frosted_Glass"] = (
        "23 Shots41/43/47 Frosted Glass",
        "Shots 41/43/47: stylized frosted glass diffusion, toon-stepped diagonal etch bands, crisp door-pane frame contour.",
        p23,
    )

    p24 = {
        "Shotfxenable": 1, "Toonenable": 1, "Toonmix": 0.62, "Brushradius": 1.8, "Inkstrength": 0.68,
        "Warmlitshadowsplit": 0.55, "Papergrain": 0.24, "Gradeenable": 1, "Grademix": 1.0,
        "Exposure": 0.05, "Contrast": 1.12, "Filmtemp": 0.14, "Cdllift": 0.03, "Cdlgamma": 1.04,
        "Bloomthresh": 0.82, "Bloomintensity": 0.18, "Halationamt": 0.22, "Filmvignette": 0.24,
        "Filmgrain": 0.08,
        "Buzzflicker": 0.90, "Buzzrate": 11.0, "Buzzdepth": 0.12, "Buzzposx": 0.65, "Buzzposy": 0.62,
        "Buzzradius": 0.60, "Steamamt": 0.95, "Steamposx": 0.63, "Steamposy": 0.46, "Steamscale": 0.30,
        "Steamspeed": 1.05, "Steamcurl": 0.70, "Steamink": 0.40,
    }
    p24.update(_rgb_keys("Buzzcolor", (1.0, 0.72, 0.32)))
    presets["24_Shots13_17_Coffee_Pour_Hero"] = (
        "24 Shots13/17 Coffee Pour Hero",
        "Shots 13/17 coffee pour: rising curling cel-banded espresso steam + warm amber buzz-lamp flicker.",
        p24,
    )

    return presets


def write_presets() -> list:
    PRESETS_DIR.mkdir(parents=True, exist_ok=True)
    written = []
    for pid, (name, desc, params) in shot_presets().items():
        payload = {
            "schema": "melodia.ecosystem.preset.v2",
            "id": pid,
            "name": name,
            "category": "Film 304 Shots",
            "description": desc,
            "include_source": False,
            "params": params,
        }
        fp = PRESETS_DIR / f"{pid}.json"
        fp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        written.append(str(fp))
    return written


if __name__ == "__main__":
    print(json.dumps(run_build(), indent=2))
    written = write_presets()
    print(json.dumps({"presets_written": written}, indent=2))
    scan = execute_python("op('/project1/portfolio_delivery/preset_manager').module.scan_presets(); result = 'scanned ' + str(len(op('/project1/portfolio_delivery/preset_manager').module.scan_presets())) + ' presets'")
    print(json.dumps(scan)[:300])
