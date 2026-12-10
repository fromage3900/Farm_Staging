# film304_control -- Film304 plate bank loader for the canonical ecosystem pipeline
import os
import re
import math
import hashlib

ROOT = project.folder.replace('\\', '/')
DRIVE = os.path.splitdrive(ROOT)[0] or 'D:'

def _work_root(folder_name):
    cand = DRIVE + '/' + folder_name
    return cand if os.path.exists(cand) else ('C:/' + folder_name)

SPIDER_SAFE = _work_root('Film304_SPIDER_RENDER_SAFE')
CONVERGENCE = _work_root('Film304_CONVERGENCE_WORK')
BANK = ROOT + '/cache/film304_bank'
SEQ = ROOT + '/cache/film304_seq'
AOV = BANK + '/presets/Shared_AOV'


def _plate(beauty, depth='', normal='', ident='', seq=False, ev=0.0, desc='', contour_alpha=0.0):
    return {'beauty': beauty, 'depth': depth, 'normal': normal, 'id': ident, 'seq': seq, 'ev': ev, 'desc': desc, 'contour_alpha': contour_alpha}


PLATES = {
    'sc035_cpu1080_f168': _plate(SPIDER_SAFE + '/images/bench_scene35_cpu1080/sc035_cpu1080.0168.exr', '', '', '', ev=None, desc='SC035 1080p CPU frame 168, spider floor'),
    'sc012_final_f060': _plate(SPIDER_SAFE + '/images/proof_scene12_final/sc012_final.0060.exr', '', '', '', ev=None, desc='SC012 Breakroom frame 60, spider foreground'),
    'sc035_motion_4f_seq': _plate(SPIDER_SAFE + '/images/proof_scene35_motion_ll0/masterLayer', '', '', '', seq=True, ev=None, desc='SC035 motion proof sequence, source frames 1/42/105/168'),
    'sc035_seq_proof': _plate(SPIDER_SAFE + '/images/proof_scene35_seq/masterLayer', '', '', '', seq=True, ev=None, desc='SC035 sequence proof masterLayer'),
    'converged_smoke_f0001': _plate(CONVERGENCE + '/render_output/smoke/Film304_Beauty/converged_smoke.0001.exr', '', '', '', ev=4.0, desc='Breakroom converged smoke frame 0001'),
    'office_wide_morning': _plate(BANK + '/presets/01_MorningCool/Wide_Beauty.exr', AOV + '/Wide_Depth.exr', AOV + '/Wide_Normal.exr', AOV + '/Wide_ID.exr', ev=2.4, desc='Office wide, morning cool light'),
    'office_herodesk_morning': _plate(BANK + '/presets/01_MorningCool/HeroDesk_Beauty.exr', AOV + '/HeroDesk_Depth.exr', AOV + '/HeroDesk_Normal.exr', AOV + '/HeroDesk_ID.exr', ev=2.4, desc='Office hero desk, morning cool light'),
    'office_wide_golden': _plate(BANK + '/presets/02_GoldenNoonShafts/Wide_Beauty.exr', AOV + '/Wide_Depth.exr', AOV + '/Wide_Normal.exr', AOV + '/Wide_ID.exr', ev=2.4, desc='Office wide, golden noon shafts'),
    'office_herodesk_golden': _plate(BANK + '/presets/02_GoldenNoonShafts/HeroDesk_Beauty.exr', AOV + '/HeroDesk_Depth.exr', AOV + '/HeroDesk_Normal.exr', AOV + '/HeroDesk_ID.exr', ev=2.4, desc='Office hero desk, golden noon shafts'),
    'office_wide_dusk': _plate(BANK + '/presets/03_DuskTerracottaTeal/Wide_Beauty.exr', AOV + '/Wide_Depth.exr', AOV + '/Wide_Normal.exr', AOV + '/Wide_ID.exr', ev=2.4, desc='Office wide, dusk terracotta/teal'),
    'office_herodesk_dusk': _plate(BANK + '/presets/03_DuskTerracottaTeal/HeroDesk_Beauty.exr', AOV + '/HeroDesk_Depth.exr', AOV + '/HeroDesk_Normal.exr', AOV + '/HeroDesk_ID.exr', ev=2.4, desc='Office hero desk, dusk terracotta/teal'),
    'office_wide_neon': _plate(BANK + '/presets/04_OvertimeNeonNight/Wide_Beauty.exr', AOV + '/Wide_Depth.exr', AOV + '/Wide_Normal.exr', AOV + '/Wide_ID.exr', ev=2.4, desc='Office wide, overtime neon night'),
    'office_herodesk_neon': _plate(BANK + '/presets/04_OvertimeNeonNight/HeroDesk_Beauty.exr', AOV + '/HeroDesk_Depth.exr', AOV + '/HeroDesk_Normal.exr', AOV + '/HeroDesk_ID.exr', ev=2.4, desc='Office hero desk, overtime neon night'),
    'canon_aitoon_wide': _plate(BANK + '/Canon_aiToon_Passes_2026-11-18/Canon_aiToon_Wide.exr', AOV + '/Wide_Depth.exr', AOV + '/Wide_Normal.exr', AOV + '/Wide_ID.exr', ev=1.2, desc='Canon office aiToon wide'),
    'canon_aitoon_herodesk': _plate(BANK + '/Canon_aiToon_Passes_2026-11-18/Canon_aiToon_HeroDesk.exr', AOV + '/HeroDesk_Depth.exr', AOV + '/HeroDesk_Normal.exr', AOV + '/HeroDesk_ID.exr', ev=1.2, desc='Canon office aiToon hero desk'),
    'sam_aitoon_f22': _plate(BANK + '/Canon_aiToon_Passes_2026-11-18/LScene4_Sam_aiToon_f22.exr', AOV + '/LScene4_Sam_Depth.exr', AOV + '/LScene4_Sam_Normal.exr', AOV + '/LScene4_Sam_ID.exr', ev=1.2, desc='Sam hero closeup aiToon frame 22'),
    'canon_pbr_wide': _plate(BANK + '/CanonOffice_EXR_2026-11-18/CanonOffice_Wide_1920x1080.exr', AOV + '/Wide_Depth.exr', AOV + '/Wide_Normal.exr', AOV + '/Wide_ID.exr', ev=2.4, desc='Canon office PBR wide'),
    'canon_pbr_herodesk': _plate(BANK + '/CanonOffice_EXR_2026-11-18/CanonOffice_HeroDesk_1920x1080.exr', AOV + '/HeroDesk_Depth.exr', AOV + '/HeroDesk_Normal.exr', AOV + '/HeroDesk_ID.exr', ev=2.4, desc='Canon office PBR hero desk'),
    'canon_pbr_trim': _plate(BANK + '/CanonOffice_EXR_2026-11-18/CanonOffice_BrutalistTrim_1920x1080.exr', AOV + '/Wide_Depth.exr', AOV + '/Wide_Normal.exr', AOV + '/Wide_ID.exr', ev=2.4, desc='Canon office PBR brutalist trim'),
    'office_glide_seq': _plate(SEQ + '/anim_office_glide/seq_B', SEQ + '/anim_office_glide/seq_Z', SEQ + '/anim_office_glide/seq_N', '', seq=True, ev=2.2, desc='Office glide animated sequence, 24 frames'),
    'sam_lscene4_seq': _plate(SEQ + '/anim_l_scene4_jcf/seq_B', SEQ + '/anim_l_scene4_jcf/seq_Z', SEQ + '/anim_l_scene4_jcf/seq_N', '', seq=True, ev=2.2, desc='Sam LScene4 animated sequence, 24 frames'),
    'breakroom_wide_bank0': _plate(BANK + '/deliverables/br_wide_0.exr', '', '', '', ev=1.6, desc='Breakroom wide deliverable bank 0'),
    'breakroom_aitoon_bank0': _plate(BANK + '/deliverables/br_aitoon_0.exr', '', '', '', ev=1.35, desc='Breakroom aiToon deliverable bank 0'),
    'sc035_aitoon_f080_raw': _plate('F:/Render_Farm_Proyect_TakeHome_20261209/Render_Farm_Proyect/data/render_proof_scene35_aitoon_final/scene35_aitoon_f0080_raw.exr', '', '', '', ev=1.2, contour_alpha=0.90, desc='SC035 converged aiToon 1080p f80 (with Arnold contour alpha)'),
    'breakroom_converged_f001': _plate('F:/Film304_CONVERGED_RENDER_SAFE/render_output/production/Film304_Beauty/breakroom_converged.0001.exr', '', '', '', ev=3.5, contour_alpha=0.0, desc='Breakroom converged beauty f0001 (espresso machine hero)'),
    'breakroom_converged_seq': _plate('F:/Film304_CONVERGED_RENDER_SAFE/render_output/production/Film304_Beauty', '', '', '', seq=True, ev=3.5, contour_alpha=0.0, desc='Breakroom converged 8-frame sequence'),
}


def _set_status(msg):
    p1 = op('/project1')
    if hasattr(p1.par, 'Film304status'):
        p1.par.Film304status.val = str(msg)
    print('[FILM304] ' + str(msg))


def _corrupt_warning(path, plate_in=None):
    warning = ''
    try:
        if path and os.path.isfile(path) and os.path.getsize(path) < 16384:
            warning = 'WARNING: tiny/corrupt EXR ({} bytes)'.format(os.path.getsize(path))
        if plate_in and int(plate_in.width) <= 128:
            warning = (warning + '; ' if warning else '') + 'WARNING: tiny/corrupt EXR ({}px wide)'.format(int(plate_in.width))
    except Exception:
        pass
    return warning


def _auto_ev_from_stats(stats):
    try:
        p95 = float(stats.get('p95') or stats.get('max') or 0.0)
        if p95 <= 0.0:
            return 0.0
        ev = math.log2(0.38 / max(p95, 0.0001))
        ev = round(ev * 4.0) / 4.0
        return max(-2.0, min(6.0, ev))
    except Exception:
        return 0.0


def selected_spec():
    p1 = op('/project1')
    key = str(p1.par.Film304plate.eval()) if hasattr(p1.par, 'Film304plate') else 'office_wide_morning'
    return key, PLATES.get(key, PLATES['office_wide_morning'])


def sync_plate_menu():
    p1 = op('/project1')
    if not hasattr(p1.par, 'Film304plate'):
        return
    keys = list(PLATES.keys())
    par = p1.par.Film304plate
    cur = par.eval()
    if list(par.menuNames) != keys:
        par.menuNames = keys
        par.menuLabels = [PLATES[k].get('desc') or k for k in keys]
        if cur in keys:
            par.val = cur


def load_selected():
    p1 = op('/project1')
    si = op('/project1/source_ingest')
    key, spec = selected_spec()
    missing = [spec[k] for k in ('beauty', 'depth', 'normal', 'id') if spec.get(k) and not os.path.exists(spec[k])]
    use_aovs = bool(int(p1.par.Film304useaovs.eval())) if hasattr(p1.par, 'Film304useaovs') else True

    if hasattr(p1.par, 'Outputrouter'):
        p1.par.Outputrouter.val = 'portfolio_pipeline'
    if hasattr(p1.par, 'Sourcemode'):
        p1.par.Sourcemode.val = 'plate_still_seq'
    if hasattr(p1.par, 'Respreset'):
        p1.par.Respreset.val = '1920x1080'
    if hasattr(p1.par, 'Platefile'):
        p1.par.Platefile.val = spec['beauty'].replace('\\', '/')
    for par_name, spec_key in (('Depthfile', 'depth'), ('Normalfile', 'normal'), ('Idmattefile', 'id')):
        if hasattr(p1.par, par_name):
            getattr(p1.par, par_name).val = spec.get(spec_key, '') if use_aovs else ''
    if hasattr(p1.par, 'Plateplay'):
        p1.par.Plateplay.val = int(p1.par.Film304play.eval()) if hasattr(p1.par, 'Film304play') else 0
    if hasattr(p1.par, 'Plateframe'):
        p1.par.Plateframe.val = int(p1.par.Film304frame.eval()) if hasattr(p1.par, 'Film304frame') else 0
    if hasattr(p1.par, 'Plateautoexr'):
        p1.par.Plateautoexr.val = 1
    if hasattr(p1.par, 'Contouralpha'):
        p1.par.Contouralpha.val = float(spec.get('contour_alpha', 0.0))
    sync_plate_menu()
    spec_ev = spec.get('ev', 0.0)
    if spec_ev is not None and hasattr(p1.par, 'Plateev'):
        p1.par.Plateev.val = float(spec_ev)

    helper = op('/project1/source_ingest/source_helper')
    if helper:
        helper.module.reload_plates()

    raw_stats = {}
    auto_note = ''
    plate_in = op('/project1/source_ingest/in_plate_beauty')
    if plate_in:
        plate_in.cook(force=True)
        raw_stats = _top_stats(plate_in)
    warning = _corrupt_warning(spec['beauty'], plate_in)

    if spec_ev is None and hasattr(p1.par, 'Plateev'):
        auto_ev = _auto_ev_from_stats(raw_stats)
        p1.par.Plateev.val = auto_ev
        auto_note = '; smart auto Plateev {:+.2f} from raw p95 {:.6g}'.format(auto_ev, raw_stats.get('p95', 0.0) if isinstance(raw_stats, dict) else 0.0)

    out = op('/project1/out1')
    if out:
        out.cook(force=True)

    ev_now = float(si.par.Plateev.eval()) if si and hasattr(si.par, 'Plateev') else 0.0
    if missing:
        _set_status('MISSING ' + str(len(missing)) + ' asset(s): ' + key + (('; ' + warning) if warning else ''))
        return {'loaded': key, 'missing': missing, 'warning': warning, 'raw_stats': raw_stats, 'plateev': ev_now, 'auto_note': auto_note}
    _set_status((spec.get('desc') or key) + ' [EV {:+.2f}]'.format(ev_now) + auto_note + (('; ' + warning) if warning else ''))
    return {'loaded': key, 'missing': [], 'sequence': bool(spec.get('seq')), 'warning': warning, 'raw_stats': raw_stats, 'plateev': ev_now, 'auto_note': auto_note}


def status_report():
    p1 = op('/project1')
    key, spec = selected_spec()
    paths = {k: spec.get(k, '') for k in ('beauty', 'depth', 'normal', 'id')}
    return {
        'selected': key,
        'paths': paths,
        'exists': {k: (os.path.exists(v) if v else True) for k, v in paths.items()},
        'platefile': str(p1.par.Platefile.eval()) if hasattr(p1.par, 'Platefile') else '',
        'depthfile': str(p1.par.Depthfile.eval()) if hasattr(p1.par, 'Depthfile') else '',
        'normalfile': str(p1.par.Normalfile.eval()) if hasattr(p1.par, 'Normalfile') else '',
        'idfile': str(p1.par.Idmattefile.eval()) if hasattr(p1.par, 'Idmattefile') else '',
    }

# ---- Render-day cockpit custom EXR / variant helpers ----
def _force_cook(path='/project1/out1'):
    target = op(path)
    if target:
        target.cook(force=True)
    return target


def _top_stats(top_op):
    try:
        import numpy as np
        arr = top_op.numpyArray(delayed=False)
        rgb = arr[..., :3]
        return {
            'width': int(top_op.width),
            'height': int(top_op.height),
            'min': round(float(rgb.min()), 6),
            'mean': round(float(rgb.mean()), 6),
            'max': round(float(rgb.max()), 6),
            'p95': round(float(np.percentile(rgb, 95)), 6),
        }
    except Exception as exc:
        return {'error': str(exc)}


def _clean_stem(path):
    stem = os.path.splitext(os.path.basename(str(path or 'plate')))[0]
    stem = re.sub(r'[^a-zA-Z0-9_-]+', '_', stem).strip('_')
    return stem or 'plate'


def _current_plate_stem():
    p1 = op('/project1')
    plate = str(p1.par.Platefile.eval()) if hasattr(p1.par, 'Platefile') else 'plate'
    return _clean_stem(plate)


def clear_aovs():
    p1 = op('/project1')
    for name in ('Depthfile', 'Normalfile', 'Idmattefile'):
        if hasattr(p1.par, name):
            getattr(p1.par, name).val = ''
    helper = op('/project1/source_ingest/source_helper')
    if helper:
        helper.module.reload_plates()
    _force_cook('/project1/out1')
    _set_status('Cleared stale depth/normal/ID AOVs; beauty-only plate active')
    return {'depth': '', 'normal': '', 'idmatte': ''}


def _find_sibling_aovs(path):
    found = {}
    if not os.path.isfile(path):
        return found
    folder = os.path.dirname(path)
    wanted = {'depth': 'depth.exr', 'normal': 'normal.exr', 'id': 'id_matte.exr'}
    try:
        lower_map = {fn.lower(): fn for fn in os.listdir(folder)}
    except Exception:
        lower_map = {}
    for key, filename in wanted.items():
        exact = os.path.join(folder, filename)
        if os.path.exists(exact):
            found[key] = exact.replace('\\', '/')
        elif filename.lower() in lower_map:
            found[key] = os.path.join(folder, lower_map[filename.lower()]).replace('\\', '/')
    return found


def load_custom_exr(path=None, ev=None, clear_stale_aovs=True):
    p1 = op('/project1')
    si = op('/project1/source_ingest')
    if path is None and hasattr(p1.par, 'Film304customexr'):
        path = p1.par.Film304customexr.eval()
    path = str(path or '').strip().replace('\\', '/')
    if not path:
        _set_status('Custom EXR load failed: empty path')
        return {'ok': False, 'error': 'empty path'}
    if not os.path.exists(path):
        _set_status('Custom EXR missing: ' + path)
        return {'ok': False, 'error': 'missing file', 'path': path}

    if hasattr(p1.par, 'Outputrouter'):
        p1.par.Outputrouter.val = 'portfolio_pipeline'
    if hasattr(p1.par, 'Sourcemode'):
        p1.par.Sourcemode.val = 'plate_still_seq'
    if hasattr(p1.par, 'Platefile'):
        p1.par.Platefile.val = path
    if hasattr(p1.par, 'Plateautoexr'):
        p1.par.Plateautoexr.val = 1

    if clear_stale_aovs:
        for name in ('Depthfile', 'Normalfile', 'Idmattefile'):
            if hasattr(p1.par, name):
                getattr(p1.par, name).val = ''

    siblings = _find_sibling_aovs(path)
    for par_name, key in (('Depthfile', 'depth'), ('Normalfile', 'normal'), ('Idmattefile', 'id')):
        if key in siblings and hasattr(p1.par, par_name):
            getattr(p1.par, par_name).val = siblings[key]

    helper = op('/project1/source_ingest/source_helper')
    if helper:
        helper.module.reload_plates()

    raw_stats = {}
    auto_note = ''
    plate_in = op('/project1/source_ingest/in_plate_beauty')
    if plate_in:
        plate_in.cook(force=True)
        raw_stats = _top_stats(plate_in)
    warning = _corrupt_warning(path, plate_in)

    if ev is not None and si and hasattr(si.par, 'Plateev'):
        si.par.Plateev.val = float(ev)
        auto_note = '; manual Plateev {:+.2f}'.format(float(ev))
    elif si and hasattr(si.par, 'Plateev'):
        auto_ev = _auto_ev_from_stats(raw_stats)
        si.par.Plateev.val = auto_ev
        auto_note = '; smart auto Plateev {:+.2f} from raw p95 {:.6g}'.format(auto_ev, raw_stats.get('p95', 0.0) if isinstance(raw_stats, dict) else 0.0)

    _force_cook('/project1/out1')
    final_stats = _top_stats(op('/project1/out1')) if op('/project1/out1') else {}
    res = '{}x{}'.format(final_stats.get('width', '?'), final_stats.get('height', '?'))
    ev_now = float(si.par.Plateev.eval()) if si and hasattr(si.par, 'Plateev') else 0.0
    _set_status('Custom EXR loaded: {} [{}] EV {:+.2f}{}{}'.format(os.path.basename(path), res, ev_now, auto_note, ('; ' + warning) if warning else ''))
    return {
        'ok': True,
        'path': path,
        'sibling_aovs': siblings,
        'depthfile': str(p1.par.Depthfile.eval()) if hasattr(p1.par, 'Depthfile') else '',
        'normalfile': str(p1.par.Normalfile.eval()) if hasattr(p1.par, 'Normalfile') else '',
        'idmattefile': str(p1.par.Idmattefile.eval()) if hasattr(p1.par, 'Idmattefile') else '',
        'plateev': ev_now,
        'auto_note': auto_note,
        'warning': warning,
        'raw_stats': raw_stats,
        'final_stats': final_stats,
    }


def save_variant_png(tag=None):
    p1 = op('/project1')
    pd = op('/project1/portfolio_delivery')
    si = op('/project1/source_ingest')
    exporter = op('/project1/portfolio_delivery/delivery_exporter')
    if not exporter:
        return {'ok': False, 'error': 'delivery_exporter missing'}
    _, out_dir = exporter.module._shot_dir()
    stem = _current_plate_stem()
    preset = str(pd.par.Preset.eval()) if pd and hasattr(pd.par, 'Preset') else 'custom'
    ev = float(si.par.Plateev.eval()) if si and hasattr(si.par, 'Plateev') else 0.0
    if tag:
        safe_tag = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(tag)).strip('_')
        base = '{}__{}'.format(stem, safe_tag or 'variant')
    else:
        base = '{}__{}__ev{:.2f}'.format(stem, preset, ev)
    path = '{}/{}.png'.format(out_dir, base)
    n = 2
    while os.path.exists(path):
        path = '{}/{}_{}.png'.format(out_dir, base, n)
        n += 1
    target = pd.op('in_final') if pd else None
    if not target:
        target = op('/project1/out1')
    target.cook(force=True)
    out = op('/project1/out1')
    if out:
        out.cook(force=True)
    target.save(path)
    stats = _top_stats(target)
    size = os.path.getsize(path) if os.path.exists(path) else 0
    _set_status('Saved variant {} ({} bytes)'.format(os.path.basename(path), size))
    return {'ok': True, 'path': path.replace('\\', '/'), 'bytes': size, 'preset': preset, 'plate': stem, 'ev': ev, 'stats': stats}


def render_variant_sheet(presets=None):
    import cv2
    p1 = op('/project1')
    pd = op('/project1/portfolio_delivery')
    pm = op('/project1/portfolio_delivery/preset_manager')
    exporter = op('/project1/portfolio_delivery/delivery_exporter')
    if presets is None:
        presets = [
            '01_Clean_Plate_Neutral',
            '09_Film304_Arcane_Painterly',
            '10_Film304_Kyprianidis_Impasto',
            '11_Film304_Watercolor_Dailies',
            '12_Film304_Golden_Dailies',
            '13_Film304_Noir_Rain',
            '14_Film304_Nikki_Dream',
            '15_Film304_Clay_Sculpt',
            '16_Film304_Anime_Print',
        ]
    if not (pd and pm and exporter):
        return {'ok': False, 'error': 'portfolio delivery or preset manager missing'}
    _, out_dir = exporter.module._shot_dir()
    stem = _current_plate_stem()
    orig_preset = str(pd.par.Preset.eval())
    preset_exec = op('/project1/exec_preset_manager')
    preset_exec_was_active = bool(preset_exec.par.active.eval()) if preset_exec else False
    if preset_exec:
        preset_exec.par.active = False
    target = pd.op('in_final') or op('/project1/out1')
    variants = []
    errors = []
    try:
        for pid in presets:
            try:
                apply_result = pm.module.apply_preset(pid)
                target.cook(force=True)
                out = op('/project1/out1')
                if out:
                    out.cook(force=True)
                path = '{}/{}__{}.png'.format(out_dir, stem, pid)
                target.save(path)
                stats = _top_stats(target)
                rec = {
                    'preset': pid,
                    'apply_result': apply_result,
                    'path': path.replace('\\', '/'),
                    'bytes': os.path.getsize(path) if os.path.exists(path) else 0,
                    'stats': stats,
                }
                variants.append(rec)
            except Exception as exc:
                errors.append({'preset': pid, 'error': str(exc)})
    finally:
        try:
            pm.module.apply_preset(orig_preset)
            out = op('/project1/out1')
            if out:
                out.cook(force=True)
        except Exception as exc:
            errors.append({'restore_preset': orig_preset, 'error': str(exc)})
        finally:
            if preset_exec:
                preset_exec.par.active = preset_exec_was_active

    sheet_path = '{}/{}__variants_3x3.png'.format(out_dir, stem)
    sheet_ok = False
    sheet_error = ''
    try:
        tiles = []
        for rec in variants[:9]:
            img = cv2.imread(rec['path'], cv2.IMREAD_COLOR)
            if img is None:
                raise RuntimeError('cv2 could not read ' + rec['path'])
            tile = cv2.resize(img, (640, 360), interpolation=cv2.INTER_AREA)
            cv2.rectangle(tile, (0, 322), (640, 360), (12, 12, 12), -1)
            cv2.putText(tile, rec['preset'], (10, 346), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (235, 235, 235), 1, cv2.LINE_AA)
            tiles.append(tile)
        if len(tiles) != 9:
            raise RuntimeError('expected 9 tiles, got {}'.format(len(tiles)))
        rows = [cv2.hconcat(tiles[i:i + 3]) for i in range(0, 9, 3)]
        sheet = cv2.vconcat(rows)
        sheet_ok = bool(cv2.imwrite(sheet_path, sheet))
    except Exception as exc:
        sheet_error = str(exc)

    result = {
        'ok': not errors and sheet_ok,
        'out_dir': out_dir.replace('\\', '/'),
        'sheet_path': sheet_path.replace('\\', '/'),
        'sheet_bytes': os.path.getsize(sheet_path) if os.path.exists(sheet_path) else 0,
        'sheet_ok': sheet_ok,
        'sheet_error': sheet_error,
        'orig_preset': orig_preset,
        'restored_preset': str(pd.par.Preset.eval()),
        'variants': variants,
        'errors': errors,
    }
    _set_status('Rendered {} Film304 look variants + 3x3 sheet'.format(len(variants)))
    return result


# ---- Async sequence export (stale-reader proof, per-file explicit stepping) ----
# Design contract (movie-export skill):
#  * Image-sequence playback pre-reads ASYNCHRONOUSLY -- a same-frame
#    force-cook can serve the PREVIOUS texture with no error.
#  * Therefore every file change settles across a real frame advance and the
#    WRITER INPUT is fingerprinted per frame; an unchanged fingerprint means
#    the reader has not applied the load yet -> retry on the next real frame.
#  * VERIFIED 2026-12-10 on this project: the Movie File In sequence-index
#    path is unreliable even across real frame advances (imageindexing=zero
#    with cycle extend sat frozen on one frame for every index value, frame
#    units or ordinal). Per-file explicit stepping -- pointing Platefile at
#    each frame file in turn -- produced four distinct verified frames.
#  * Duplicate output frames are a HARD validation failure, never cosmetic.

def _seq_scan_frame_files(folder):
    """Scan an image-sequence folder -> sorted [(frame_number, filename), ...]."""
    found = {}
    try:
        if os.path.isdir(folder):
            for fn in os.listdir(folder):
                m = re.match(r'^(?P<stem>.+?)[._](?P<frame>\d{2,6})\.(?P<ext>exr|png|jpg|jpeg|tif|tiff|bmp|dpx)$', fn, re.IGNORECASE)
                if m:
                    found.setdefault(int(m.group('frame')), fn)
    except Exception:
        pass
    return sorted(found.items())


def _writer_fingerprint(top_op):
    """Downsampled content fingerprint of the writer-input TOP (staleness detector)."""
    try:
        arr = top_op.numpyArray(delayed=False)
        if arr is None or arr.size == 0:
            return 'empty'
        small = arr[::24, ::24, :3]
        return hashlib.sha256(small.tobytes()).hexdigest()
    except Exception as exc:
        return 'err:' + str(exc)[:80]



def _look_provenance():
    """Snapshot the render-look parameter state for export auditability."""
    prov = {}
    pd = op('/project1/portfolio_delivery')
    if pd:
        try:
            prov['preset_menu'] = str(pd.par.Preset.eval())
        except Exception:
            pass
        try:
            prov['viewmode'] = str(pd.par.Viewmode.eval())
        except Exception:
            pass
    for comp, pars in [
        ('/project1/nikki_film_comp', ['Nikkimix', 'Velvetsheen', 'Starglints', 'Pastellift', 'Heartbokeh']),
        ('/project1/arcane_toon_stack', ['Toonenable', 'Toonmix', 'Inkstrength']),
        ('/project1/film_grade_stack', ['Gradeenable', 'Grademix', 'Exposure', 'Contrast', 'Cdllift', 'Cdlgamma', 'Cdlgain']),
    ]:
        so = op(comp)
        if not so:
            continue
        key = comp.split('/')[-1]
        prov[key] = {}
        for pname in pars:
            try:
                pr = so.par[pname]
                if pr is not None:
                    prov[key][pname] = pr.eval()
            except Exception:
                pass
    return prov


_SEQ_EXPORT = {'active': False, 'result': None}


def export_sequence(fps=24, max_frames=None):
    """Start an async film-sequence export. Returns immediately.

    Drives a run()-chained driver that steps through the sequence by pointing
    Platefile at each explicit frame file (the only reliable pattern for image
    sequences -- verified on this project), verifies each frame at the writer
    input, and writes export_sequence_report.json into the shot folder on
    completion. Poll _SEQ_EXPORT['result'] or read the report for the verdict.
    """
    global _SEQ_EXPORT
    if _SEQ_EXPORT.get('active'):
        return {'ok': False, 'error': 'sequence export already running'}
    p1 = op('/project1')
    si = op('/project1/source_ingest')
    pd = op('/project1/portfolio_delivery')
    exporter = op('/project1/portfolio_delivery/delivery_exporter')
    if not (si and exporter):
        return {'ok': False, 'error': 'source ingest or delivery exporter missing'}
    _, out_dir = exporter.module._shot_dir()
    plate_in = si.op('in_plate_beauty')
    target = pd.op('in_final') if pd and pd.op('in_final') else op('/project1/out1')
    if not (plate_in and target):
        return {'ok': False, 'error': 'plate input or final target missing'}
    plate_in.cook(force=True)

    seq_file = ''
    try:
        seq_file = str(plate_in.par.file.eval()).replace(chr(92), '/')
    except Exception:
        pass
    scanned = _seq_scan_frame_files(seq_file)
    try:
        num_images = max(1, int(getattr(plate_in, 'numImages', 1) or 1))
    except Exception:
        num_images = 1
    is_folder = os.path.isdir(seq_file)
    if scanned:
        frame_files = [(n, seq_file.rstrip('/') + '/' + fn) for n, fn in scanned]
    elif is_folder and num_images > 1:
        frame_files = [(i, seq_file) for i in range(num_images)]
    else:
        cur = int(si.par.Plateframe.eval()) if hasattr(si.par, 'Plateframe') else 0
        frame_files = [(cur, seq_file)]
    if max_frames is not None:
        frame_files = frame_files[:max(1, int(max_frames))]
    frame_numbers = [n for n, _ in frame_files]
    zero_byte_frames = [n for n, fpth in frame_files if os.path.isfile(fpth) and os.path.getsize(fpth) == 0]

    stem = _current_plate_stem()
    frames_dir = '{}/seq_frames'.format(out_dir)
    os.makedirs(frames_dir, exist_ok=True)
    orig_play = int(si.par.Plateplay.eval()) if hasattr(si.par, 'Plateplay') else 0
    orig_frame = int(si.par.Plateframe.eval()) if hasattr(si.par, 'Plateframe') else 0
    orig_platefile = str(si.par.Platefile.eval()) if hasattr(si.par, 'Platefile') else ''
    if hasattr(si.par, 'Plateplay'):
        si.par.Plateplay.val = 0
    target.cook(force=True)
    baseline_fp = _writer_fingerprint(target)

    _SEQ_EXPORT = {
        'active': True, 'result': None, 'fps': fps,
        'out_dir': out_dir, 'stem': stem, 'frames_dir': frames_dir,
        'frame_numbers': frame_numbers, 'frame_files': frame_files,
        'num_images': num_images, 'zero_byte_frames': zero_byte_frames,
        'scanned_files': len(scanned), 'seq_file': seq_file,
        'orig_platefile': orig_platefile,
        'idx': 0, 'phase': 'arm', 'retries': 0, 'max_retries': 12,
        'records': [], 'errors': [],
        'last_fp': baseline_fp, 'baseline_fp': baseline_fp,
        'orig_play': orig_play, 'orig_frame': orig_frame,
        'provenance': _look_provenance(),
        'target_path': target.path,
    }
    _set_status('Sequence export started: {} frames {} -> {}'.format(len(frame_numbers), frame_numbers, out_dir))
    run("op('/project1/film304_suite/film304_control').module._seq_export_step()", delayFrames=1)
    return {
        'ok': True, 'started': True, 'async': True,
        'frames_planned': len(frame_numbers), 'frame_numbers': frame_numbers,
        'stepping': 'per-file explicit', 'out_dir': out_dir.replace(chr(92), '/'),
    }


def _seq_export_step():
    st = _SEQ_EXPORT
    if not st.get('active'):
        return
    try:
        si = op('/project1/source_ingest')
        target = op(st['target_path'])
        if not (si and target):
            st['errors'].append({'fatal': 'source ingest or target vanished mid-export'})
            _seq_export_finish()
            return
        i = st['idx']
        if i >= len(st['frame_files']):
            _seq_export_finish()
            return
        if st['phase'] == 'arm':
            src = st['frame_files'][i][1]
            if st.get('step_target') == 'chroma':
                if os.path.isfile(src) and hasattr(si.par, 'Chromafile'):
                    si.par.Chromafile.val = src.replace(chr(92), '/')
                    cr = op('/project1/source_ingest/in_chroma_fg')
                    if cr and hasattr(cr.par, 'reloadpulse'):
                        cr.par.reloadpulse.pulse()
            elif os.path.isfile(src) and hasattr(si.par, 'Platefile'):
                si.par.Platefile.val = src.replace(chr(92), '/')
                plr = op('/project1/source_ingest/in_plate_beauty')
                if plr and hasattr(plr.par, 'reloadpulse'):
                    plr.par.reloadpulse.pulse()
                csrc = st.get('chroma_files')
                if csrc and i < len(csrc) and os.path.isfile(csrc[i]) and hasattr(si.par, 'Chromafile'):
                    si.par.Chromafile.val = csrc[i].replace(chr(92), '/')
                    cr = op('/project1/source_ingest/in_chroma_fg')
                    if cr and hasattr(cr.par, 'reloadpulse'):
                        cr.par.reloadpulse.pulse()
            for opath in ('/project1/source_ingest/in_plate_beauty', '/project1/portfolio_delivery/in_final', '/project1/out1'):
                oo = op(opath)
                if oo:
                    oo.cook(force=True)
            st['phase'] = 'verify'
            st['retries'] = 0
            run("op('/project1/film304_suite/film304_control').module._seq_export_step()", delayFrames=1)
            return
        # verify phase -- runs on a NEW real frame, so the asynchronous reader
        # had a frame advance to apply the pending file load.
        for opath in ('/project1/source_ingest/in_plate_beauty', '/project1/portfolio_delivery/in_final', '/project1/out1'):
            oo = op(opath)
            if oo:
                oo.cook(force=True)
        fp = _writer_fingerprint(target)
        first_frame_settle = (i == 0 and st.get('frame0_already_loaded') and st['retries'] >= 2 and fp not in ('empty',) and not fp.startswith('err:'))
        if fp != st['last_fp'] or st['retries'] >= st['max_retries'] or first_frame_settle:
            stale = (fp == st['last_fp']) and not first_frame_settle
            frame_path = '{}/{}_f{:04d}.png'.format(st['frames_dir'], st['stem'], i)
            target.save(frame_path)
            data = open(frame_path, 'rb').read() if os.path.exists(frame_path) else b''
            stats = _top_stats(target)
            rec = {
                'frame': i,
                'source_frame': st['frame_files'][i][0],
                'source_file': st['frame_files'][i][1].replace(chr(92), '/'),
                'path': frame_path.replace(chr(92), '/'),
                'bytes': len(data),
                'sha256': hashlib.sha256(data).hexdigest() if data else '',
                'mean': stats.get('mean'), 'width': stats.get('width'), 'height': stats.get('height'),
                'retries': st['retries'],
            }
            if stale:
                rec['unchanged_after_retries'] = True
                st['errors'].append({
                    'frame': i,
                    'source_frame': st['frame_files'][i][0],
                    'error': 'writer input never changed after {} frame advances -- async reader staleness or unreadable source file'.format(st['max_retries']),
                })
            st['records'].append(rec)
            st['last_fp'] = fp
            st['idx'] = i + 1
            st['phase'] = 'arm'
        else:
            st['retries'] += 1
        run("op('/project1/film304_suite/film304_control').module._seq_export_step()", delayFrames=1)
    except Exception as exc:
        import traceback
        st['errors'].append({'fatal': str(exc), 'trace': traceback.format_exc()[-600:]})
        _seq_export_finish()


def _seq_export_finish():
    import json
    import cv2
    st = _SEQ_EXPORT
    realtime_restored = None
    try:
        if st.get('prior_realtime') is not None:
            project.realTime = bool(st['prior_realtime'])
            realtime_restored = bool(project.realTime)
    except Exception as exc:
        realtime_restored = 'err:' + str(exc)[:80]
    _SHOT_STATE['suppress_platefile_autoev'] = False
    si = op('/project1/source_ingest')
    if si:
        try:
            if hasattr(si.par, 'Platefile') and st.get('orig_platefile') and st.get('step_target') != 'chroma':
                si.par.Platefile.val = st['orig_platefile']
            if hasattr(si.par, 'Chromafile') and st.get('orig_chromafile') is not None:
                si.par.Chromafile.val = st['orig_chromafile']
            if hasattr(si.par, 'Plateplay'):
                si.par.Plateplay.val = st.get('orig_play', 0)
            if hasattr(si.par, 'Plateframe'):
                si.par.Plateframe.val = st.get('orig_frame', 0)
            plr = op('/project1/source_ingest/in_plate_beauty')
            if plr and hasattr(plr.par, 'reloadpulse'):
                plr.par.reloadpulse.pulse()
        except Exception:
            pass
    records = st.get('records', [])
    errors = list(st.get('errors', []))
    out_dir = st.get('out_dir', '')
    stem = st.get('stem', 'plate')
    fps = st.get('fps', 24)

    strip_path = '{}/{}__seq_strip.png'.format(out_dir, stem)
    strip_ok = False
    strip_error = ''
    try:
        count = min(12, len(records))
        if count:
            idxs = sorted(set(int(round(x * (len(records) - 1) / float(max(1, count - 1)))) for x in range(count)))
            tiles = []
            for tile_idx in idxs:
                rec = records[tile_idx]
                img = cv2.imread(rec['path'], cv2.IMREAD_COLOR)
                if img is None:
                    continue
                tile = cv2.resize(img, (640, 360), interpolation=cv2.INTER_AREA)
                cv2.rectangle(tile, (0, 322), (640, 360), (12, 12, 12), -1)
                cv2.putText(tile, 'src frame {}'.format(rec.get('source_frame', rec['frame'])), (12, 346), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (235, 235, 235), 1, cv2.LINE_AA)
                tiles.append(tile)
            if tiles:
                cols = 2 if len(tiles) <= 4 else 4
                rows_n = int(math.ceil(len(tiles) / float(cols)))
                blank = tiles[0] * 0
                while len(tiles) < cols * rows_n:
                    tiles.append(blank.copy())
                rows = [cv2.hconcat(tiles[x:x + cols]) for x in range(0, len(tiles), cols)]
                strip = cv2.vconcat(rows)
                strip_ok = bool(cv2.imwrite(strip_path, strip))
    except Exception as exc:
        strip_error = str(exc)

    mp4_path = '{}/{}__seq.mp4'.format(out_dir, stem)
    mp4 = {'path': mp4_path.replace(chr(92), '/'), 'bytes': 0, 'ok': False}
    try:
        valid_imgs = []
        first_shape = None
        for rec in records:
            img = cv2.imread(rec['path'], cv2.IMREAD_COLOR)
            if img is not None:
                if first_shape is None:
                    first_shape = img.shape[:2]
                if img.shape[:2] == first_shape:
                    valid_imgs.append(img)
        if valid_imgs:
            h, w = first_shape
            writer = cv2.VideoWriter(mp4_path, cv2.VideoWriter_fourcc(*'mp4v'), float(fps), (w, h))
            if writer.isOpened():
                for img in valid_imgs:
                    writer.write(img)
                writer.release()
            mp4['bytes'] = os.path.getsize(mp4_path) if os.path.exists(mp4_path) else 0
            mp4['ok'] = mp4['bytes'] > 0
    except Exception as exc:
        mp4['error'] = str(exc)

    unique = len({r['sha256'] for r in records if r.get('sha256')})
    all_unique = unique == len(records) and len(records) > 0
    n_expected = len(st.get('frame_numbers', []))
    duplicate_failure = len(records) > 1 and not all_unique
    if duplicate_failure:
        seen = {}
        for r in records:
            seen.setdefault(r.get('sha256'), []).append(r.get('source_frame'))
        collisions = {h[:12]: frames for h, frames in seen.items() if len(frames) > 1}
        errors.append({
            'validation': 'duplicate frames in output -- render is a still, not animated',
            'unique_sha256': unique, 'frame_count': len(records), 'collisions': collisions,
        })
    zero_byte = st.get('zero_byte_frames') or []
    if zero_byte:
        errors.append({'validation': 'zero-byte source frame files present', 'frames': zero_byte})
    video_results = None
    if st.get('video_export'):
        try:
            video_results = _ffmpeg_encode_and_verify(st)
        except Exception as exc:
            video_results = {'ok': False, 'error': str(exc)[:200]}
        if video_results and not video_results.get('ok'):
            errors.append({'validation': 'video encode failed', 'detail': video_results.get('error', 'see videos')})
    ok = (not errors) and len(records) == n_expected and strip_ok and mp4.get('ok') and not duplicate_failure
    result = {
        'ok': ok,
        'async': True,
        'stepping': 'per-file explicit',
        'out_dir': out_dir.replace(chr(92), '/'),
        'frames_dir': st.get('frames_dir', '').replace(chr(92), '/'),
        'seq_file': st.get('seq_file', ''),
        'num_images': st.get('num_images'),
        'scanned_files': st.get('scanned_files'),
        'frame_numbers': st.get('frame_numbers'),
        'zero_byte_frames': zero_byte,
        'look_provenance': st.get('provenance'),
        'frames_rendered': len(records),
        'fps': fps,
        'frames': records,
        'unique_sha256': unique,
        'all_frames_unique': all_unique,
        'validation': {
            'unique_required_for_motion': len(records) > 1,
            'duplicate_failure': duplicate_failure,
            'uniqueness_is_hard_gate': True,
        },
        'strip_path': strip_path.replace(chr(92), '/'),
        'strip_bytes': os.path.getsize(strip_path) if os.path.exists(strip_path) else 0,
        'strip_ok': strip_ok,
        'strip_error': strip_error,
        'mp4': mp4,
        'video_export': bool(st.get('video_export')),
        'export_format': st.get('export_format'),
        'frame_dup': st.get('frame_dup', 1),
        'videos': (video_results or {}).get('videos') if st.get('video_export') else None,
        'video_ok': (video_results or {}).get('ok') if st.get('video_export') else None,
        'realtime_was_off': bool(st.get('realtime_was_off')),
        'realtime_restored': realtime_restored,
        'locked_ev': st.get('locked_ev'),
        'step_target': st.get('step_target'),
        'restored_plateplay': int(si.par.Plateplay.eval()) if si and hasattr(si.par, 'Plateplay') else None,
        'restored_plateframe': int(si.par.Plateframe.eval()) if si and hasattr(si.par, 'Plateframe') else None,
        'restored_platefile': str(si.par.Platefile.eval()) if si and hasattr(si.par, 'Platefile') else None,
        'errors': errors,
        'state': 'complete',
    }
    try:
        report_path = '{}/export_sequence_report.json'.format(out_dir)
        with open(report_path, 'w') as fh:
            json.dump(result, fh, indent=2)
        result['report_path'] = report_path.replace(chr(92), '/')
    except Exception as exc:
        result['report_error'] = str(exc)
    _SEQ_EXPORT['result'] = result
    _SEQ_EXPORT['active'] = False
    _set_status('Sequence export {}: {} frames, {} unique, MP4 {} bytes{}'.format(
        'COMPLETE' if ok else 'FAILED',
        len(records), unique, mp4.get('bytes', 0),
        ' -- DUPLICATES, not animated' if duplicate_failure else ''))
    return result


# ============================================================================
# PRIORITY 1 -- Shot Swap, locked EV calibration, shot video export
# ============================================================================

_SHOT_STATE = {
    'locked_ev': None,
    'shot_id': None,
    'suppress_platefile_autoev': False,
    'frame_files': [],
    'chr_files': [],
    'kind': '',
}

def _save_shot_state():
    """Persist serializable shot state into film304_suite COMP storage."""
    try:
        suite = op('/project1/film304_suite')
        payload = {
            'shot_id': _SHOT_STATE.get('shot_id'),
            'kind': _SHOT_STATE.get('kind'),
            'render_mode': _SHOT_STATE.get('render_mode'),
            'step': _SHOT_STATE.get('step'),
            'locked_ev': _SHOT_STATE.get('locked_ev'),
            'frame_files': list(_SHOT_STATE.get('frame_files') or []),
            'chr_files': list(_SHOT_STATE.get('chr_files') or []),
            'bg_files': list(_SHOT_STATE.get('bg_files') or []),
            'aov_by_frame': _SHOT_STATE.get('aov_by_frame'),
            'active': bool(_SHOT_STATE.get('active', True)),
            'frame_numbers': list(_SHOT_STATE.get('frame_numbers') or []),
        }
        suite.store('film304_shot_state', payload)
        return True
    except Exception:
        return False


def _load_shot_state():
    """Restore _SHOT_STATE from film304_suite COMP storage (survives DAT recompiles)."""
    try:
        suite = op('/project1/film304_suite')
        payload = suite.fetch('film304_shot_state', None, search=False)
        if isinstance(payload, dict) and payload.get('kind'):
            for k in ('shot_id', 'kind', 'render_mode', 'step', 'locked_ev', 'frame_files',
                      'chr_files', 'bg_files', 'aov_by_frame', 'active', 'frame_numbers'):
                if k in payload:
                    _SHOT_STATE[k] = payload[k]
            return True
    except Exception:
        pass
    return False


UNPACKER = 'X:/Farm_Staging/converged/td/exr_aov_unpacker.py'
MANIFEST_CSV_DEFAULT = 'X:/Farm_Staging/smoke_test/motion_proof/exr_manifest.csv'
MANIFEST_CSV_FALLBACK = 'X:/Farm_Staging/converged/pipeline/exr_manifest.csv'
AOV_CACHE = ROOT + '/cache/aov_unpacked'

LOCAL_SHOTS = {
    'smoke_S_Scene1_JCF': {
        'kind': 'locked',
        'bg': 'X:/Farm_Staging/smoke_test/post_disp_fix/cpu/tmp/BG_Set/S_Scene1_JCF_BG_Set.0001.exr',
        'chr_dir': 'X:/Farm_Staging/smoke_test/post_disp_fix/cpu/tmp/CHR_Beauty',
        'step': 2,
        'label': '[LOCAL] smoke_S_Scene1_JCF (Locked BG+CHR)',
    },
    'sc035_motion_4f_seq': {
        'kind': 'moving',
        'plate_dir': SPIDER_SAFE + '/images/proof_scene35_motion_ll0/masterLayer',
        'step': 1,
        'label': '[LOCAL] sc035_motion_4f_seq (4f Moving)',
    },
    'sc035_aitoon_f080_raw': {
        'kind': 'multichannel',
        'exr': 'F:/Render_Farm_Proyect_TakeHome_20261209/Render_Farm_Proyect/data/render_proof_scene35_aitoon_final/scene35_aitoon_f0080_raw.exr',
        'step': 1,
        'label': '[LOCAL] sc035_aitoon_f080_raw (Multichannel Z+Crypto)',
    },
    'sc012_final_f060': {
        'kind': 'still',
        'exr': SPIDER_SAFE + '/images/proof_scene12_final/sc012_final.0060.exr',
        'step': 1,
        'label': '[LOCAL] sc012_final_f060',
    },
    'breakroom_converged_seq': {
        'kind': 'moving',
        'plate_dir': 'F:/Film304_CONVERGED_RENDER_SAFE/render_output/production/Film304_Beauty',
        'step': 1,
        'label': '[LOCAL] breakroom_converged_seq',
    },
}


def _scan_seq_dir(folder):
    """Sorted [(frame_number, fullpath), ...] for EXR/PNG frames in a folder."""
    out = []
    try:
        if folder and os.path.isdir(folder):
            for fn in os.listdir(folder):
                m = re.match(r'^(?P<stem>.+?)[._](?P<frame>\d{2,6})\.(?P<ext>exr|png)$', fn, re.IGNORECASE)
                if m:
                    fp = folder.rstrip('/') + '/' + fn
                    if os.path.getsize(fp) > 0:
                        out.append((int(m.group('frame')), fp))
    except Exception:
        pass
    return sorted(out)


def load_manifest_rows(csv_path=None):
    """Parse exr_manifest.csv -> list of row dicts. Tolerant of missing file."""
    rows = []
    path = csv_path or MANIFEST_CSV_DEFAULT
    try:
        p1 = op('/project1')
        if hasattr(p1.par, 'Film304manifest'):
            v = str(p1.par.Film304manifest.eval()).replace(chr(92), '/')
            if v:
                path = v
    except Exception:
        pass
    if not os.path.isfile(path) and os.path.isfile(MANIFEST_CSV_FALLBACK):
        path = MANIFEST_CSV_FALLBACK
    if not os.path.isfile(path):
        return rows
    try:
        import csv
        base = os.path.dirname(path).replace(chr(92), '/')
        with open(path, newline='') as fh:
            for row in csv.DictReader(fh):
                r = {k.strip(): (v.strip() if v else '') for k, v in row.items() if k}
                r['_base'] = base
                # backwards compat: 7-col is_static_bg -> render_mode
                if 'render_mode' not in r or not r.get('render_mode'):
                    static_bg = str(r.get('is_static_bg', '')).lower() in ('1', 'true', 'yes')
                    r['render_mode'] = 'hybrid_split' if static_bg else 'single_pass'
                rows.append(r)
    except Exception:
        pass
    return rows


def _resolve_manifest_path(pth, base):
    pth = (pth or '').replace(chr(92), '/')
    if not pth:
        return ''
    if len(pth) > 1 and pth[1] == ':':
        return pth
    if pth.startswith('/'):
        return pth
    return base.rstrip('/') + '/' + pth


def expand_frame_pattern(pattern, start, end, step):
    """Expand a #### frame pattern over start..end stepping `step` -> [(frame, path)]."""
    out = []
    if '####' not in pattern:
        if os.path.isfile(pattern):
            return [(int(start or 0), pattern)]
        scanned = _scan_seq_dir(pattern)
        if scanned:
            return scanned
        return []
    try:
        start = int(start)
        end = int(end)
        step = max(1, int(step or 1))
    except Exception:
        return []
    n = start
    while n <= end:
        fp = pattern.replace('####', '{:04d}'.format(n))
        if os.path.isfile(fp) and os.path.getsize(fp) > 0:
            out.append((n, fp))
        n += step
    return out


def sync_shot_menu():
    """Populate Film304shot menu from exr_manifest.csv + built-in local shots."""
    p1 = op('/project1')
    if not hasattr(p1.par, 'Film304shot'):
        return {'ok': False, 'error': 'Film304shot missing'}
    names = []
    labels = []
    for key, spec in LOCAL_SHOTS.items():
        names.append('local:' + key)
        labels.append(spec['label'])
    for row in load_manifest_rows():
        sid = row.get('shot_id') or row.get('shot') or ''
        if sid:
            names.append('farm:' + sid)
            labels.append(sid)
    par = p1.par.Film304shot
    cur = str(par.eval())
    if list(par.menuNames) != names:
        par.menuNames = names
        par.menuLabels = labels
        if cur in names:
            par.val = cur
    return {'ok': True, 'count': len(names)}


def _calibrate_ev_once(target):
    """Cook target, compute p95-based EV, store in _SHOT_STATE, apply to both EVs."""
    p1 = op('/project1')
    stats = {}
    if target:
        try:
            target.cook(force=True)
            stats = _top_stats(target)
        except Exception:
            pass
    ev = _auto_ev_from_stats(stats)
    _SHOT_STATE['locked_ev'] = ev
    if hasattr(p1.par, 'Plateev'):
        p1.par.Plateev.val = ev
    if hasattr(p1.par, 'Chromaev'):
        p1.par.Chromaev.val = ev
    return ev, stats


def apply_locked_ev():
    """Re-apply the locked EV exactly (used before export / after scrubs)."""
    p1 = op('/project1')
    ev = _SHOT_STATE.get('locked_ev')
    if ev is None:
        return None
    if hasattr(p1.par, 'Plateev'):
        p1.par.Plateev.val = float(ev)
    if hasattr(p1.par, 'Chromaev'):
        p1.par.Chromaev.val = float(ev)
    return float(ev)


def kind_of_shot_active():
    return bool(_SHOT_STATE.get('kind'))


def _is_programmatic_platefile(path):
    """True when the current Platefile matches what the active shot loader/scrubber set."""
    if not path:
        return False
    if _SHOT_STATE.get('_last_programmatic_platefile') and os.path.basename(_SHOT_STATE['_last_programmatic_platefile']) == os.path.basename(path):
        return True
    base = os.path.basename(path)
    cands = []
    if _SHOT_STATE.get('bg_files'):
        cands += list(_SHOT_STATE['bg_files'])
    cands += list(_SHOT_STATE.get('frame_files') or [])
    return any(os.path.basename(c) == base for c in cands)


def on_platefile_changed():
    """2-frame-delayed callback after direct Platefile edit: reset/lock EV by file type."""
    p1 = op('/project1')
    if _SHOT_STATE.get('suppress_platefile_autoev'):
        return {'suppressed': True}
    if _SEQ_EXPORT.get('active'):
        return {'suppressed': 'export_active'}
    path = str(p1.par.Platefile.eval()).replace(chr(92), '/') if hasattr(p1.par, 'Platefile') else ''
    if _is_programmatic_platefile(path):
        return {'suppressed': 'programmatic_shot_file'}
    low = path.lower()
    probe = path
    is_exr = low.endswith('.exr') or (os.path.isdir(path) and any(f.lower().endswith('.exr') for f in os.listdir(path)[:50]))
    if kind_of_shot_active():
        _SHOT_STATE['active'] = False
        _SHOT_STATE['kind'] = ''
        _SHOT_STATE['chr_files'] = []
        _SHOT_STATE['frame_files'] = []
    if hasattr(p1.par, 'Chromaenable'):
        p1.par.Chromaenable.val = 0
    if hasattr(p1.par, 'Plateplay'):
        p1.par.Plateplay.val = 0
    if is_exr:
        if hasattr(p1.par, 'Plateautoexr'):
            p1.par.Plateautoexr.val = 1
        plate_in = op('/project1/source_ingest/in_plate_beauty')
        ev, stats = _calibrate_ev_once(plate_in)
        if hasattr(p1.par, 'Film304ev'):
            try:
                p1.par.Film304ev.val = ev
            except Exception:
                pass
        msg = 'Platefile edit -> EV auto {:+.2f} (p95 {:.4g})'.format(ev, stats.get('p95', 0.0))
        _set_status(msg)
        return {'exr': True, 'ev': ev, 'p95': stats.get('p95')}
    if os.path.isdir(probe) and not is_exr:
        pass
    if hasattr(p1.par, 'Plateautoexr'):
        p1.par.Plateautoexr.val = 0
    if hasattr(p1.par, 'Plateev'):
        p1.par.Plateev.val = 0.0
    _SHOT_STATE['locked_ev'] = 0.0
    _set_status('Platefile edit -> LDR source, EV reset 0.0')
    return {'exr': False, 'ev': 0.0}


def recalc_ev():
    """Pulse handler: force re-calibration of EV from current plate."""
    plate_in = op('/project1/source_ingest/in_plate_beauty')
    ev, stats = _calibrate_ev_once(plate_in)
    _set_status('EV recalibrated {:+.2f} (p95 {:.4g})'.format(ev, stats.get('p95', 0.0)))
    return {'ev': ev, 'stats': stats}


def _unpack_multichannel(exr_path, shot_id):
    """Run exr_aov_unpacker.py with system python -> dict of output paths."""
    import subprocess
    cache_dir = AOV_CACHE + '/' + shot_id
    os.makedirs(cache_dir, exist_ok=True)
    cmd = ['python', UNPACKER, 'unpack', exr_path.replace(chr(92), '/'), '--cache', cache_dir]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        manifest_path = os.path.join(cache_dir, os.path.splitext(os.path.basename(exr_path))[0] + '_unpack_manifest.json')
        if os.path.isfile(manifest_path):
            import json as _json
            with open(manifest_path) as fh:
                return {'ok': True, 'manifest': _json.load(fh), 'stdout': proc.stdout[-400:]}
        return {'ok': False, 'error': 'no manifest written', 'stderr': proc.stderr[-400:], 'stdout': proc.stdout[-400:]}
    except Exception as exc:
        return {'ok': False, 'error': str(exc)[:200]}



def load_manifest_shot(sel=None):
    """Load a shot from the Film304shot menu: LOCAL shots or farm manifest rows."""
    p1 = op('/project1')
    si = op('/project1/source_ingest')
    if not (p1 and si):
        return {'ok': False, 'error': 'missing ops'}
    if sel is None:
        sel = str(p1.par.Film304shot.eval()) if hasattr(p1.par, 'Film304shot') else ''
    _SHOT_STATE['suppress_platefile_autoev'] = True
    try:
        if hasattr(p1.par, 'Film304shot') and sel and sel in list(p1.par.Film304shot.menuNames):
            try:
                p1.par.Film304shot.val = sel
            except Exception:
                pass
        if sel.startswith('local:'):
            key = sel.split(':', 1)[1]
            spec = LOCAL_SHOTS.get(key)
            if not spec:
                return {'ok': False, 'error': 'unknown local shot ' + key}
            return _load_local_shot(key, spec)
        if sel.startswith('farm:'):
            sid = sel.split(':', 1)[1]
            for row in load_manifest_rows():
                if (row.get('shot_id') or row.get('shot')) == sid:
                    return _load_farm_row(sid, row)
            return {'ok': False, 'error': 'shot not in manifest: ' + sid}
        return {'ok': False, 'error': 'empty shot selection'}
    finally:
        _SHOT_STATE['suppress_platefile_autoev'] = False


def _apply_shot_common(shot_id, kind):
    p1 = op('/project1')
    if hasattr(p1.par, 'Outputrouter'):
        p1.par.Outputrouter.val = 'portfolio_pipeline'
    if hasattr(p1.par, 'Sourcemode'):
        p1.par.Sourcemode.val = 'plate_still_seq'
    if hasattr(p1.par, 'Respreset'):
        p1.par.Respreset.val = '1920x1080'
    if hasattr(p1.par, 'Plateautoexr'):
        p1.par.Plateautoexr.val = 1
    if hasattr(p1.par, 'Plateplay'):
        p1.par.Plateplay.val = 0
    _SHOT_STATE['shot_id'] = shot_id
    _SHOT_STATE['kind'] = kind
    _SHOT_STATE['active'] = True
    if kind != 'locked':
        _SHOT_STATE['bg_files'] = []
    helper = op('/project1/source_ingest/source_helper')
    if helper:
        try:
            helper.module.reload_plates()
        except Exception:
            pass


def _load_local_shot(key, spec):
    p1 = op('/project1')
    kind = spec['kind']
    info = {'ok': True, 'shot': key, 'kind': kind}
    if kind == 'locked':
        bg = spec['bg'].replace(chr(92), '/')
        chr_frames = _scan_seq_dir(spec['chr_dir'])
        if not os.path.isfile(bg):
            return {'ok': False, 'error': 'bg missing: ' + bg}
        if not chr_frames:
            return {'ok': False, 'error': 'no CHR frames in ' + spec['chr_dir']}
        p1.par.Platefile.val = bg
        if hasattr(p1.par, 'Chromaenable'):
            p1.par.Chromaenable.val = 1
        if hasattr(p1.par, 'Chromasource'):
            p1.par.Chromasource.val = 'rgba_layer_over'
        if hasattr(p1.par, 'Chromacontour'):
            p1.par.Chromacontour.val = 1
        if hasattr(p1.par, 'Chromafile'):
            p1.par.Chromafile.val = chr_frames[0][1].replace(chr(92), '/')
        if hasattr(p1.par, 'Contouralpha'):
            p1.par.Contouralpha.val = 0.0
        _SHOT_STATE['frame_files'] = []
        _SHOT_STATE['chr_files'] = [fp for _, fp in chr_frames]
        _SHOT_STATE['bg_files'] = [bg]
        _apply_shot_common(key, kind)
        ev, stats = _calibrate_ev_once(op('/project1/source_ingest/in_plate_beauty'))
        info['chr_frame_count'] = len(chr_frames)
        info['ev'] = ev
        _set_status('{} loaded: locked BG + {} CHR frames [EV {:+.2f}]'.format(key, len(chr_frames), ev))
    elif kind in ('moving', 'still'):
        if kind == 'moving':
            frames = _scan_seq_dir(spec['plate_dir'])
            if not frames:
                return {'ok': False, 'error': 'no frames in ' + spec['plate_dir']}
            first = frames[0][1]
            _SHOT_STATE['frame_files'] = [fp for _, fp in frames]
            info['frame_count'] = len(frames)
        else:
            first = spec['exr'].replace(chr(92), '/')
            _SHOT_STATE['frame_files'] = [first]
        if hasattr(p1.par, 'Chromaenable'):
            p1.par.Chromaenable.val = 0
        p1.par.Platefile.val = first.replace(chr(92), '/')
        if hasattr(p1.par, 'Contouralpha'):
            p1.par.Contouralpha.val = 0.9 if 'aitoon' in first else 0.0
        _apply_shot_common(key, kind)
        ev, stats = _calibrate_ev_once(op('/project1/source_ingest/in_plate_beauty'))
        info['ev'] = ev
        _set_status('{} loaded: {} frame(s) [EV {:+.2f}]'.format(key, len(_SHOT_STATE['frame_files']), ev))
    elif kind == 'multichannel':
        exr = spec['exr'].replace(chr(92), '/')
        if not os.path.isfile(exr):
            return {'ok': False, 'error': 'exr missing: ' + exr}
        up = _unpack_multichannel(exr, key)
        info['unpack'] = {k: v for k, v in up.items() if k != 'manifest'}
        if up.get('ok'):
            man = up['manifest']
            if hasattr(p1.par, 'Depthfile'):
                p1.par.Depthfile.val = ((man.get('outputs') or {}).get('z') or man.get('depth') or '').replace(chr(92), '/')
            if hasattr(p1.par, 'Normalfile'):
                p1.par.Normalfile.val = ((man.get('outputs') or {}).get('normal') or man.get('normal') or '').replace(chr(92), '/')
            if hasattr(p1.par, 'Idmattefile'):
                p1.par.Idmattefile.val = ((man.get('outputs') or {}).get('id') or man.get('id_matte') or '').replace(chr(92), '/')
        if hasattr(p1.par, 'Chromaenable'):
            p1.par.Chromaenable.val = 0
        p1.par.Platefile.val = exr
        if hasattr(p1.par, 'Contouralpha'):
            p1.par.Contouralpha.val = 0.9
        _SHOT_STATE['frame_files'] = [exr]
        _SHOT_STATE['chr_files'] = []
        _apply_shot_common(key, kind)
        ev, stats = _calibrate_ev_once(op('/project1/source_ingest/in_plate_beauty'))
        info['ev'] = ev
        _set_status('{} loaded: multichannel unpacked [EV {:+.2f}]'.format(key, ev))
    _save_shot_state()
    out = op('/project1/out1')
    if out:
        out.cook(force=True)
    return info


def _load_farm_row(sid, row):
    """Load a shot described by exr_manifest.csv -- delegates to the hybrid-schema loader."""
    return _load_farm_row_v2(sid, row)


def _load_farm_row_legacy(sid, row):
    p1 = op('/project1')
    static_bg = str(row.get('is_static_bg', '')).lower() in ('1', 'true', 'yes')
    bg = (row.get('bg_path') or '').replace(chr(92), '/')
    chr_path = (row.get('chr_path') or '').replace(chr(92), '/')
    info = {'ok': True, 'shot': sid, 'kind': 'locked' if static_bg else 'moving', 'farm': True}
    if static_bg and bg:
        bg_frames = _scan_seq_dir(bg) if os.path.isdir(bg) else []
        bg_file = bg_frames[0][1] if bg_frames else bg
        p1.par.Platefile.val = bg_file
        chr_frames = _scan_seq_dir(chr_path) if os.path.isdir(chr_path) else ([(0, chr_path)] if os.path.isfile(chr_path) else [])
        if hasattr(p1.par, 'Chromaenable'):
            p1.par.Chromaenable.val = 1
        if hasattr(p1.par, 'Chromasource'):
            p1.par.Chromasource.val = 'rgba_layer_over'
        if chr_frames and hasattr(p1.par, 'Chromafile'):
            p1.par.Chromafile.val = chr_frames[0][1].replace(chr(92), '/')
        _SHOT_STATE['chr_files'] = [fp for _, fp in chr_frames]
        _SHOT_STATE['frame_files'] = []
    else:
        src = bg or chr_path
        frames = _scan_seq_dir(src) if os.path.isdir(src) else ([(0, src)] if os.path.isfile(src) else [])
        if frames:
            p1.par.Platefile.val = frames[0][1].replace(chr(92), '/')
        _SHOT_STATE['frame_files'] = [fp for _, fp in frames]
        if os.path.isdir(chr_path):
            _SHOT_STATE['chr_files'] = [fp for _, fp in _scan_seq_dir(chr_path)]
            if hasattr(p1.par, 'Chromaenable'):
                p1.par.Chromaenable.val = 1
            if hasattr(p1.par, 'Chromasource'):
                p1.par.Chromasource.val = 'rgba_layer_over'
    step = 2 if str(row.get('step', '')).strip() in ('2', '2s') else 1
    info['step'] = step
    _SHOT_STATE['step'] = step
    _apply_shot_common(sid, info['kind'])
    ev, stats = _calibrate_ev_once(op('/project1/source_ingest/in_plate_beauty'))
    info['ev'] = ev
    _set_status('farm shot {} loaded [{} EV {:+.2f}]'.format(sid, info['kind'], ev))
    return info


def scrub_shot_frame(n):
    """Step the active shot to source-frame ordinal n (locked: chroma; moving: plate)."""
    p1 = op('/project1')
    n = int(n)
    chr_files = _SHOT_STATE.get('chr_files') or []
    plate_files = _SHOT_STATE.get('frame_files') or []
    kind = _SHOT_STATE.get('kind')
    if kind == 'locked' and chr_files:
        idx = max(0, min(len(chr_files) - 1, n))
        if hasattr(p1.par, 'Chromafile'):
            p1.par.Chromafile.val = chr_files[idx].replace(chr(92), '/')
        cr = op('/project1/source_ingest/in_chroma_fg')
        if cr and hasattr(cr.par, 'reloadpulse'):
            cr.par.reloadpulse.pulse()
        return {'stepped': 'chroma', 'idx': idx, 'of': len(chr_files)}
    if plate_files:
        idx = max(0, min(len(plate_files) - 1, n))
        if hasattr(p1.par, 'Platefile'):
            _SHOT_STATE['suppress_platefile_autoev'] = True
            try:
                p1.par.Platefile.val = plate_files[idx].replace(chr(92), '/')
            finally:
                _SHOT_STATE['suppress_platefile_autoev'] = False
        plr = op('/project1/source_ingest/in_plate_beauty')
        if plr and hasattr(plr.par, 'reloadpulse'):
            plr.par.reloadpulse.pulse()
        if chr_files:
            cidx = max(0, min(len(chr_files) - 1, n))
            if hasattr(p1.par, 'Chromafile'):
                p1.par.Chromafile.val = chr_files[cidx].replace(chr(92), '/')
        return {'stepped': 'plate', 'idx': idx, 'of': len(plate_files)}
    return {'stepped': None}

def export_shot_video(export_format='both', hold_on_2s=True, max_frames=None):
    """Start async shot-video export: realtime OFF, locked EV, per-file stepping,
    ffmpeg ProRes 422 HQ + review mp4 at 24 fps, ffprobe + framemd5 verification.
    Returns immediately; poll _SEQ_EXPORT['result'] or read export_sequence_report.json.
    """
    global _SEQ_EXPORT
    if _SEQ_EXPORT.get('active'):
        return {'ok': False, 'error': 'sequence export already running'}
    p1 = op('/project1')
    si = op('/project1/source_ingest')
    pd = op('/project1/portfolio_delivery')
    exporter = op('/project1/portfolio_delivery/delivery_exporter')
    if not (si and exporter):
        return {'ok': False, 'error': 'source ingest or delivery exporter missing'}
    stem0 = (_SHOT_STATE.get('shot_id') or '').replace('local:', '')
    if stem0 and hasattr(pd.par, 'Shotname'):
        try:
            pd.par.Shotname.val = stem0
        except Exception:
            pass
    _, out_dir = exporter.module._shot_dir()
    target = pd.op('in_final') if pd and pd.op('in_final') else op('/project1/out1')
    if not target:
        return {'ok': False, 'error': 'final target missing'}

    apply_locked_ev()
    locked_ev = _SHOT_STATE.get('locked_ev')
    _SHOT_STATE['suppress_platefile_autoev'] = True

    kind = _SHOT_STATE.get('kind')
    step_target = 'plate'
    if kind == 'locked' and _SHOT_STATE.get('chr_files'):
        frame_files = list(enumerate(_SHOT_STATE['chr_files']))
        step_target = 'chroma'
    elif _SHOT_STATE.get('frame_files'):
        frame_files = list(enumerate(_SHOT_STATE['frame_files']))
    else:
        plate_in = si.op('in_plate_beauty')
        seq_file = str(plate_in.par.file.eval()).replace(chr(92), '/') if plate_in else ''
        scanned = _seq_scan_frame_files(seq_file)
        if scanned:
            frame_files = [(n, seq_file.rstrip('/') + '/' + fn) for n, fn in scanned]
        elif os.path.isfile(seq_file):
            frame_files = [(0, seq_file)]
        else:
            _SHOT_STATE['suppress_platefile_autoev'] = False
            return {'ok': False, 'error': 'no frames to export'}
    if max_frames is not None:
        frame_files = frame_files[:max(1, int(max_frames))]
    if not frame_files:
        _SHOT_STATE['suppress_platefile_autoev'] = False
        return {'ok': False, 'error': 'empty frame list'}

    prior_realtime = bool(project.realTime)
    project.realTime = False

    frame_numbers = [n for n, _ in frame_files]
    zero_byte_frames = [n for n, fpth in frame_files if os.path.isfile(fpth) and os.path.getsize(fpth) == 0]
    stem = (_SHOT_STATE.get('shot_id') or _current_plate_stem() or 'shot').replace('local:', '')
    frames_dir = '{}/seq_frames'.format(out_dir)
    os.makedirs(frames_dir, exist_ok=True)
    orig_play = int(si.par.Plateplay.eval()) if hasattr(si.par, 'Plateplay') else 0
    orig_frame = int(si.par.Plateframe.eval()) if hasattr(si.par, 'Plateframe') else 0
    orig_platefile = str(si.par.Platefile.eval()) if hasattr(si.par, 'Platefile') else ''
    orig_chromafile = str(si.par.Chromafile.eval()) if hasattr(si.par, 'Chromafile') else ''
    if hasattr(si.par, 'Plateplay'):
        si.par.Plateplay.val = 0
    target.cook(force=True)
    baseline_fp = _writer_fingerprint(target)
    cur_active = ''
    if step_target == 'chroma':
        cur_active = str(si.par.Chromafile.eval()).replace(chr(92), '/') if hasattr(si.par, 'Chromafile') else ''
    else:
        cur_active = str(si.par.Platefile.eval()).replace(chr(92), '/') if hasattr(si.par, 'Platefile') else ''
    frame0_loaded = bool(frame_files) and os.path.isfile(frame_files[0][1]) and os.path.basename(cur_active) == os.path.basename(frame_files[0][1])

    shot_step = int(_SHOT_STATE.get('step') or 1)
    dup = 2 if (hold_on_2s and shot_step == 2) else 1

    _SEQ_EXPORT = {
        'active': True, 'result': None, 'fps': 24,
        'out_dir': out_dir, 'stem': stem, 'frames_dir': frames_dir,
        'frame_numbers': frame_numbers, 'frame_files': frame_files,
        'zero_byte_frames': zero_byte_frames,
        'orig_platefile': orig_platefile, 'orig_chromafile': orig_chromafile,
        'idx': 0, 'phase': 'arm', 'retries': 0, 'max_retries': 12,
        'records': [], 'errors': [],
        'last_fp': baseline_fp, 'baseline_fp': baseline_fp,
        'orig_play': orig_play, 'orig_frame': orig_frame,
        'provenance': _look_provenance(),
        'target_path': target.path,
        'step_target': step_target,
        'video_export': True,
        'export_format': export_format,
        'hold_on_2s': bool(hold_on_2s),
        'frame_dup': dup,
        'prior_realtime': prior_realtime,
        'realtime_was_off': True,
        'locked_ev': locked_ev,
        'frame0_already_loaded': frame0_loaded,
    }
    _set_status('Shot video export started: {} frames -> {}'.format(len(frame_numbers), out_dir))
    run("op('/project1/film304_suite/film304_control').module._seq_export_step()", delayFrames=1)
    return {
        'ok': True, 'started': True, 'async': True,
        'frames_planned': len(frame_numbers),
        'step_target': step_target, 'export_format': export_format,
        'frame_dup': dup, 'out_dir': out_dir.replace(chr(92), '/'),
        'realtime_was': prior_realtime,
    }


def _ffmpeg_encode_and_verify(st):
    """Encode PNG sequence to ProRes 422 HQ + review mp4 at 24 fps; ffprobe/framemd5 verify."""
    import json
    import shutil
    import subprocess
    records = st.get('records', [])
    out = {'ok': False}
    ffmpeg = shutil.which('ffmpeg')
    ffprobe = shutil.which('ffprobe')
    if not ffmpeg:
        out['error'] = 'ffmpeg not on PATH'
        return out
    stem = st.get('stem', 'shot')
    frames_dir = st.get('frames_dir', '')
    out_dir = st.get('out_dir', '')
    fmt = st.get('export_format', 'both')
    dup = int(st.get('frame_dup') or 1)
    n = len(records)
    if not n:
        out['error'] = 'no frames'
        return out
    pattern = frames_dir.replace(chr(92), '/') + '/{}_f%04d.png'.format(stem)
    videos = {}
    targets = []
    if fmt in ('prores_422hq', 'both'):
        targets.append(('prores_mov', '{}/{}_prores422hq.mov'.format(out_dir, stem),
                        ['-c:v', 'prores_ks', '-profile:v', '3', '-vendor', 'apl0', '-pix_fmt', 'yuv422p10le']))
    if fmt in ('review_mp4', 'both'):
        targets.append(('review_mp4', '{}/{}_review.mp4'.format(out_dir, stem),
                        ['-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-movflags', '+faststart']))
    for key, outpath, codec_args in targets:
        cmd = [ffmpeg, '-y', '-framerate', '24', '-start_number', '0', '-i', pattern]
        if dup == 2:
            cmd += ['-vf', 'fps=24,framestep=1,setpts=N/24/TB', '-r', '24']
        else:
            cmd += ['-r', '24']
        cmd += codec_args + [outpath]
        entry = {'path': outpath.replace(chr(92), '/')}
        try:
            if dup == 2:
                # duplicate each frame once: decode all PNGs in order, write 2x frames via fps filter
                cmd = [ffmpeg, '-y', '-framerate', '12', '-start_number', '0', '-i', pattern] + codec_args + ['-r', '24', outpath]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            entry['bytes'] = os.path.getsize(outpath) if os.path.exists(outpath) else 0
            entry['encode_ok'] = entry['bytes'] > 0 and proc.returncode == 0
            if proc.returncode != 0:
                entry['stderr'] = proc.stderr[-500:]
            if ffprobe and entry['encode_ok']:
                pc = subprocess.run([ffprobe, '-v', 'error', '-select_streams', 'v:0',
                                     '-show_entries', 'stream=codec_name,width,height,r_frame_rate,nb_frames',
                                     '-of', 'json', outpath], capture_output=True, text=True, timeout=120)
                try:
                    streams = json.loads(pc.stdout).get('streams', [])
                    entry['ffprobe'] = streams[0] if streams else {}
                except Exception:
                    entry['ffprobe'] = {'raw': pc.stdout[:300]}
            if entry['encode_ok']:
                mc = subprocess.run([ffmpeg, '-v', 'error', '-i', outpath, '-f', 'framemd5', '-'],
                                    capture_output=True, text=True, timeout=300)
                hashes = [ln.split()[-1] for ln in mc.stdout.splitlines() if ln.strip() and not ln.startswith('#')]
                entry['framemd5_decoded_count'] = len(hashes)
                entry['framemd5_unique_count'] = len(set(hashes))
        except Exception as exc:
            entry['error'] = str(exc)[:200]
        videos[key] = entry
    out['videos'] = videos
    out['expected_encoded_frames'] = n * dup
    out['ok'] = all(e.get('encode_ok') for e in videos.values()) and bool(videos)
    return out

def _load_farm_row_v2(sid, row):
    """Load a 10-column hybrid-schema manifest row (or legacy 7-column)."""
    p1 = op('/project1')
    base = row.get('_base', '')
    render_mode = (row.get('render_mode') or 'single_pass').strip()
    step = 2 if str(row.get('step', '')).strip() in ('2', '2s') else 1
    start = row.get('start_frame') or 0
    end = row.get('end_frame') or 0
    info = {'ok': True, 'shot': sid, 'farm': True, 'render_mode': render_mode, 'step': step}
    _SHOT_STATE['step'] = step

    if render_mode == 'hybrid_split':
        bg = _resolve_manifest_path(row.get('bg_path'), base)
        chr_pat = _resolve_manifest_path(row.get('chr_path'), base)
        chr_frames = expand_frame_pattern(chr_pat, start, end, step)
        if not chr_frames and os.path.isdir(chr_pat):
            chr_frames = _scan_seq_dir(chr_pat)
        if not os.path.isfile(bg):
            return {'ok': False, 'error': 'bg missing: ' + bg}
        if not chr_frames:
            return {'ok': False, 'error': 'no CHR frames for ' + chr_pat}
        # unpack held multichannel BG once (Z / N / crypto)
        up = _unpack_multichannel(bg, sid + '_bg')
        info['unpack'] = {k: v for k, v in up.items() if k != 'manifest'}
        if up.get('ok'):
            man = up['manifest']
            if hasattr(p1.par, 'Depthfile'):
                p1.par.Depthfile.val = ((man.get('outputs') or {}).get('z') or man.get('depth') or '').replace(chr(92), '/')
            if hasattr(p1.par, 'Normalfile'):
                p1.par.Normalfile.val = ((man.get('outputs') or {}).get('normal') or man.get('normal') or '').replace(chr(92), '/')
            if hasattr(p1.par, 'Idmattefile'):
                p1.par.Idmattefile.val = ((man.get('outputs') or {}).get('id') or man.get('id_matte') or '').replace(chr(92), '/')
        p1.par.Platefile.val = bg
        if hasattr(p1.par, 'Chromaenable'):
            p1.par.Chromaenable.val = 1
        if hasattr(p1.par, 'Chromasource'):
            p1.par.Chromasource.val = 'rgba_layer_over'
        if hasattr(p1.par, 'Chromacontour'):
            p1.par.Chromacontour.val = 1
        if hasattr(p1.par, 'Chromafile'):
            p1.par.Chromafile.val = chr_frames[0][1].replace(chr(92), '/')
        if hasattr(p1.par, 'Contouralpha'):
            p1.par.Contouralpha.val = 0.0
        _SHOT_STATE['chr_files'] = [fp for _, fp in chr_frames]
        _SHOT_STATE['frame_files'] = []
        _SHOT_STATE['bg_files'] = [bg]
        _apply_shot_common(sid, 'locked')
        ev, stats = _calibrate_ev_once(op('/project1/source_ingest/in_plate_beauty'))
        info['ev'] = ev
        info['chr_frame_count'] = len(chr_frames)
        info['kind'] = 'locked'
        _set_status('farm {} hybrid_split: BG + {} CHR frames [EV {:+.2f}]'.format(sid, len(chr_frames), ev))
    else:
        # single_pass: moving multichannel EXR sequence on 2s
        exr_pat = _resolve_manifest_path(row.get('exr_path') or row.get('bg_path'), base)
        frames = expand_frame_pattern(exr_pat, start, end, step)
        if not frames and os.path.isdir(exr_pat):
            frames = _scan_seq_dir(exr_pat)
        if not frames:
            return {'ok': False, 'error': 'no frames for ' + exr_pat}
        # unpack every frame (Z/N/crypto per frame); cached, so repeat loads are cheap
        depth_files = {}
        normal_files = {}
        id_files = {}
        n_unpacked = 0
        for fr, fp in frames:
            up = _unpack_multichannel(fp, '{}_{:04d}'.format(sid, fr))
            if up.get('ok'):
                man = up['manifest']
                depth_files[fr] = ((man.get('outputs') or {}).get('z') or man.get('depth') or '')
                normal_files[fr] = ((man.get('outputs') or {}).get('normal') or man.get('normal') or '')
                id_files[fr] = ((man.get('outputs') or {}).get('id') or man.get('id_matte') or '')
                n_unpacked += 1
        info['frames_unpacked'] = n_unpacked
        _SHOT_STATE['aov_by_frame'] = {'depth': depth_files, 'normal': normal_files, 'id': id_files}
        first_fr, first_fp = frames[0]
        if hasattr(p1.par, 'Chromaenable'):
            p1.par.Chromaenable.val = 0
        p1.par.Platefile.val = first_fp.replace(chr(92), '/')
        if hasattr(p1.par, 'Depthfile'):
            p1.par.Depthfile.val = depth_files.get(first_fr, '').replace(chr(92), '/')
        if hasattr(p1.par, 'Normalfile'):
            p1.par.Normalfile.val = normal_files.get(first_fr, '').replace(chr(92), '/')
        if hasattr(p1.par, 'Idmattefile'):
            p1.par.Idmattefile.val = id_files.get(first_fr, '').replace(chr(92), '/')
        if hasattr(p1.par, 'Contouralpha'):
            p1.par.Contouralpha.val = 0.9
        _SHOT_STATE['frame_files'] = [fp for _, fp in frames]
        _SHOT_STATE['frame_numbers'] = [fr for fr, _ in frames]
        _SHOT_STATE['chr_files'] = []
        _apply_shot_common(sid, 'moving')
        ev, stats = _calibrate_ev_once(op('/project1/source_ingest/in_plate_beauty'))
        info['ev'] = ev
        info['frame_count'] = len(frames)
        info['kind'] = 'moving'
        _set_status('farm {} single_pass: {} frames unpacked [EV {:+.2f}]'.format(sid, len(frames), ev))
    _save_shot_state()
    out = op('/project1/out1')
    if out:
        out.cook(force=True)
    return info


def playback_tick():
    """Called every frame by exec_shot_playback. Advances on-2s shot playback live."""
    if _SEQ_EXPORT.get('active'):
        return
    p1 = op('/project1')
    if not hasattr(p1.par, 'Plateplay') or not int(p1.par.Plateplay.eval()):
        return
    if not _SHOT_STATE.get('kind'):
        _load_shot_state()
    if not _SHOT_STATE.get('kind') and not _SHOT_STATE.get('_autoload_attempted'):
        _SHOT_STATE['_autoload_attempted'] = True
        try:
            sel = str(p1.par.Film304shot.eval()) if hasattr(p1.par, 'Film304shot') else ''
            if sel.startswith(('farm:', 'local:')):
                load_manifest_shot(sel)
        except Exception:
            pass
        return
    chr_files = _SHOT_STATE.get('chr_files') or []
    plate_files = _SHOT_STATE.get('frame_files') or []
    kind = _SHOT_STATE.get('kind')
    step = max(1, int(_SHOT_STATE.get('step') or 1))
    files = chr_files if (kind == 'locked' and chr_files) else plate_files
    if len(files) < 2:
        return
    idx = int(_SHOT_STATE.get('play_idx') or 0)
    hold = int(_SHOT_STATE.get('play_hold') or 0)
    hold += 1
    if hold < step:
        _SHOT_STATE['play_hold'] = hold
        return
    _SHOT_STATE['play_hold'] = 0
    idx = (idx + 1) % len(files)
    _SHOT_STATE['play_idx'] = idx
    fp = files[idx].replace(chr(92), '/')
    if kind == 'locked' and chr_files:
        cur = str(p1.par.Chromafile.eval()).replace(chr(92), '/') if hasattr(p1.par, 'Chromafile') else ''
        if cur != fp and hasattr(p1.par, 'Chromafile'):
            p1.par.Chromafile.val = fp
            cr = op('/project1/source_ingest/in_chroma_fg')
            if cr and hasattr(cr.par, 'reloadpulse'):
                cr.par.reloadpulse.pulse()
    else:
        cur = str(p1.par.Platefile.eval()).replace(chr(92), '/') if hasattr(p1.par, 'Platefile') else ''
        if cur != fp and hasattr(p1.par, 'Platefile'):
            _SHOT_STATE['suppress_platefile_autoev'] = True
            try:
                p1.par.Platefile.val = fp
                _SHOT_STATE['_last_programmatic_platefile'] = fp
            finally:
                _SHOT_STATE['suppress_platefile_autoev'] = False
            plr = op('/project1/source_ingest/in_plate_beauty')
            if plr and hasattr(plr.par, 'reloadpulse'):
                plr.par.reloadpulse.pulse()
            aov = _SHOT_STATE.get('aov_by_frame') or {}
            nums = _SHOT_STATE.get('frame_numbers') or []
            if nums and idx < len(nums):
                fr = nums[idx]
                for key, parname in (('depth', 'Depthfile'), ('normal', 'Normalfile'), ('id', 'Idmattefile')):
                    fpath = (aov.get(key) or {}).get(str(fr)) or (aov.get(key) or {}).get(fr) or ''
                    if fpath and hasattr(p1.par, parname):
                        getattr(p1.par, parname).val = fpath.replace(chr(92), '/')