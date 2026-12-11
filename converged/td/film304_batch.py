"""film304_batch -- batch compositing driver for Film304.

Runs the full manifest (or a subset) through the compositor end-to-end:
for each shot, loads it via the sanctioned manifest path, applies the
deterministic per-frame effects layer, exports every frame via the proven
per-file stepping driver, verifies, and writes per-shot + batch reports.

Design contract:
  - Never reimplements export mechanics; drives film304_control.export_sequence
    and waits on its _SEQ_EXPORT result before advancing.
  - Effects are pure deterministic functions of (shot_id, frame_number),
    applied through film304_batch.apply_frame_effects -- called by the
    export hook in film304_control._seq_export_step when the batch module
    is present. No expressions, no noise operators, fully reproducible.
  - Resume-safe: shots with a passing report are skipped unless force=True.
"""

import os
import json
import math
import re
import time

_BATCH = {
    'active': False, 'queue': [], 'idx': 0, 'results': {},
    'started': None, 'current_shot': None, 'waiting_export': False,
    'effects_enabled': True, 'force': False, 'errors': [],
}


def _ctl():
    o = op('/project1/film304_suite/film304_control')
    return o.module if o else None


# ---------------------------------------------------------------- effects ---
# Deterministic per-frame effect recipes. Every function returns a dict of
# {comp_path: {param: value}} applied verbatim before the frame is captured.
# Pure function of (shot_id, frame_number) -- same input, same frame, always.

def _flicker(frame, base=0.0, amp=0.06, speed=0.9, seed=0):
    """Pseudo-random but deterministic lamp-flicker EV offset."""
    x = (frame * 7919 + seed * 104729) % 1000 / 1000.0
    y = ((frame + 13) * 7919 + seed * 104729) % 1000 / 1000.0
    v = 0.5 * math.sin(frame * speed + x * 6.283) + 0.5 * (y - 0.5)
    return base + amp * v


def _pulse(frame, period=24, phase=0.0, depth=1.0):
    """Smooth 0..1 pulse for eye-throb style modulation."""
    v = 0.5 + 0.5 * math.sin((frame + phase) / max(1.0, period) * 6.28318)
    return v * depth


def _scene_of(shot_id):
    sid = (shot_id or '').lower()
    mch = re.search(r'scene0*(\d+)', sid)
    return mch.group(1) if mch else ''


def effects_for_frame(shot_id, frame_number):
    """Return the deterministic effect dict for one frame of one shot.

    Keys are absolute COMP paths in the compositor; inner dicts are
    param-name -> value. Recipes keyed by scene number; unknown shots
    get the neutral baseline (no modulation).
    """
    fx = {}
    grade = '/project1/film_grade_stack'
    scene = _scene_of(shot_id)

    # spider reveal / coffee family: motivated buzz-lamp flicker in darkness
    if scene in ('12', '13', '17'):
        fx[grade] = {'Exposure': round(_flicker(frame_number, base=0.0, amp=0.05), 4)}

    # spider macro family: gloss-forward, bloom rides the eye pulse
    if scene in ('38', '48', '55'):
        p = _pulse(frame_number, period=36, depth=1.0)
        fx[grade] = {'Bloomintensity': round(0.12 + 0.10 * p, 4)}

    # rage/fire climax family: hotter flicker, wider amplitude
    if scene in ('56', '62', '63', '65', '67', '69'):
        fx[grade] = {'Exposure': round(_flicker(frame_number, base=0.0, amp=0.035, speed=1.7, seed=3), 4)}

    return fx


def apply_frame_effects(shot_id, frame_number):
    """Apply the deterministic effect dict for one frame. Called by the
    export hook inside film304_control._seq_export_step. Must be fast,
    exception-proof, and idempotent. Returns the applied dict."""
    try:
        fx = effects_for_frame(shot_id, frame_number)
        for comp_path, params in fx.items():
            comp = op(comp_path)
            if not comp:
                continue
            for pname, val in params.items():
                if hasattr(comp.par, pname):
                    try:
                        getattr(comp.par, pname).val = val
                    except Exception:
                        pass
        return fx
    except Exception:
        return {}


# ----------------------------------------------------------------- batch ---

def batch_export(shots=None, force=False, effects=True, max_frames_per_shot=None):
    """Queue and start a batch export over manifest shots. Async; poll
    batch_status(). shots entries are 'farm:<shot_id>' or bare shot ids."""
    global _BATCH
    if _BATCH.get('active'):
        return {'ok': False, 'error': 'batch already running'}
    ctl = _ctl()
    if ctl is None:
        return {'ok': False, 'error': 'film304_control module missing'}

    rows = ctl.load_manifest_rows()
    if not rows:
        return {'ok': False, 'error': 'manifest empty'}

    wanted = None
    if shots:
        wanted = set(s.split(':', 1)[-1] for s in shots)
    queue = [r for r in rows if wanted is None or r.get('shot_id') in wanted]
    if not queue:
        return {'ok': False, 'error': 'no matching shots in manifest'}

    _BATCH = {
        'active': True, 'queue': queue, 'idx': 0, 'results': {},
        'started': time.time(), 'current_shot': None, 'waiting_export': False,
        'effects_enabled': bool(effects), 'force': bool(force), 'errors': [],
        'max_frames_per_shot': max_frames_per_shot,
    }
    _schedule()
    return {'ok': True, 'queued': [r.get('shot_id') for r in queue]}


def _schedule():
    if op('/project1/film304_suite/film304_batch'):
        run("op('/project1/film304_suite/film304_batch').module.batch_tick()", delayFrames=2)


def batch_tick():
    """Advance the batch state machine one step. Reschedules itself while active."""
    st = _BATCH
    if not st.get('active'):
        return
    ctl = _ctl()
    if ctl is None:
        st['active'] = False
        st['errors'].append({'error': 'film304_control module missing'})
        return

    # waiting on a running export?
    if st.get('waiting_export'):
        exp = getattr(ctl, '_SEQ_EXPORT', {})
        if exp.get('active'):
            _schedule()
            return
        res = exp.get('result') or {}
        sid = st.get('current_shot')
        st['results'][sid] = res
        st['waiting_export'] = False
        st['idx'] += 1

    if st['idx'] >= len(st['queue']):
        st['active'] = False
        _write_batch_report()
        return

    row = st['queue'][st['idx']]
    sid = row.get('shot_id')
    st['current_shot'] = sid

    # resume logic: skip if a passing report exists
    if not st.get('force') and _shot_already_done(sid):
        st['results'][sid] = {'skipped': True, 'reason': 'passing report exists'}
        st['idx'] += 1
        _schedule()
        return

    try:
        load_res = ctl.load_manifest_shot('farm:' + sid)
        if isinstance(load_res, dict) and load_res.get('ok') is False:
            st['errors'].append({'shot': sid, 'error': 'load failed: ' + str(load_res.get('error'))[:120]})
            st['idx'] += 1
            _schedule()
            return
    except Exception as e:
        st['errors'].append({'shot': sid, 'error': 'load exception: ' + str(e)[:120]})
        st['idx'] += 1
        _schedule()
        return

    try:
        kw = {}
        if st.get('max_frames_per_shot'):
            kw['max_frames'] = st['max_frames_per_shot']
        exp_res = ctl.export_sequence(**kw)
        if not exp_res.get('ok'):
            st['errors'].append({'shot': sid, 'error': 'export start failed: ' + str(exp_res.get('error'))[:120]})
            st['idx'] += 1
            _schedule()
            return
        st['waiting_export'] = True
    except Exception as e:
        st['errors'].append({'shot': sid, 'error': 'export exception: ' + str(e)[:120]})
        st['idx'] += 1
    _schedule()


def _shot_already_done(sid):
    try:
        exporter = op('/project1/portfolio_delivery/delivery_exporter')
        if not exporter:
            return False
        _, out_dir = exporter.module._shot_dir()
        rpt = os.path.join(out_dir, 'seq_frames', 'export_sequence_report.json')
        if not os.path.isfile(rpt):
            return False
        data = json.load(open(rpt))
        return bool((data.get('verdict') or {}).get('ok'))
    except Exception:
        return False


def _write_batch_report():
    st = _BATCH
    out = {
        'started': st.get('started'),
        'finished': time.time(),
        'shots': st['results'],
        'errors': st['errors'],
        'ok': not st['errors'],
    }
    try:
        path = 'X:/Farm_Staging/converged/td/batch_export_report.json'
        json.dump(out, open(path, 'w'), indent=1)
    except Exception:
        pass
    return out


def batch_status():
    st = _BATCH
    return {
        'active': st.get('active'),
        'current': st.get('current_shot'),
        'done': sorted(st['results'].keys()),
        'remaining': len(st.get('queue') or []) - st.get('idx', 0),
        'errors': st['errors'][-4:],
    }
