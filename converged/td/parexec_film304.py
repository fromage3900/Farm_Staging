# parexec_film304 -- dedicated Film304 control and delivery callbacks
def _delivery():
    return op('/project1/portfolio_delivery/delivery_exporter')


def _control():
    return op('/project1/film304_suite/film304_control')


def onPulse(par):
    ctl = _control()
    if par.name == 'Film304load' and ctl:
        ctl.module.load_selected()
    elif par.name == 'Film304loadcustom' and ctl:
        print('[FILM304]', ctl.module.load_custom_exr())
    elif par.name == 'Film304clearaovs' and ctl:
        print('[FILM304]', ctl.module.clear_aovs())
    elif par.name == 'Film304savevariant' and ctl:
        print('[FILM304]', ctl.module.save_variant_png())
    elif par.name == 'Film304renderallvariants' and ctl:
        print('[FILM304]', ctl.module.render_variant_sheet())
    elif par.name == 'Film304exportseq' and ctl:
        print('[FILM304]', ctl.module.export_sequence())
    elif par.name == 'Film304refreshmanifest' and ctl:
        print('[FILM304]', ctl.module.sync_shot_menu())
    elif par.name == 'Film304loadshot' and ctl:
        print('[FILM304]', ctl.module.load_manifest_shot())
    elif par.name == 'Film304recalcev' and ctl:
        print('[FILM304]', ctl.module.recalc_ev())
    elif par.name == 'Film304exportvideo' and ctl:
        p1 = op('/project1')
        fmt = str(p1.par.Film304exportformat.eval()) if hasattr(p1.par, 'Film304exportformat') else 'both'
        hold = bool(int(p1.par.Film304holdon2s.eval())) if hasattr(p1.par, 'Film304holdon2s') else True
        print('[FILM304]', ctl.module.export_shot_video(export_format=fmt, hold_on_2s=hold))
    elif par.name == 'Exportstill' and _delivery():
        print('[EXPORT]', _delivery().module.export_still())
    elif par.name == 'Exportab' and _delivery():
        print('[EXPORT]', _delivery().module.export_ab())
    elif par.name == 'Exportbreakdown' and _delivery():
        print('[EXPORT]', _delivery().module.export_breakdown())
    elif par.name == 'Exportloop' and _delivery():
        print('[EXPORT]', _delivery().module.export_loop())
    elif par.name == 'Exportpack' and _delivery():
        print('[EXPORT]', _delivery().module.export_pack(include_loop=True))


def onValueChange(par, prev):
    ctl = _control()
    if not ctl:
        return
    if par.name == 'Platefile':
        # direct user edit: 2-frame delayed EV reset/calibration by file type
        run("op('/project1/film304_suite/film304_control').module.on_platefile_changed()", delayFrames=2)
    elif par.name == 'Film304shot':
        ctl.module.sync_shot_menu()
        p1 = op('/project1')
        if hasattr(p1.par, 'Film304status'):
            p1.par.Film304status.val = 'shot selected: {} -- pulse Load & Unpack Shot'.format(par.eval())
    elif par.name == 'Film304frame':
        p1 = op('/project1')
        kind = ctl.module._SHOT_STATE.get('kind')
        if kind in ('locked', 'moving'):
            print('[FILM304]', ctl.module.scrub_shot_frame(int(par.eval())))
        elif hasattr(p1.par, 'Plateframe'):
            p1.par.Plateframe.val = int(par.eval())
    elif par.name == 'Film304ev':
        p1 = op('/project1')
        ev = float(par.eval())
        if hasattr(p1.par, 'Plateev'):
            p1.par.Plateev.val = ev
        if hasattr(p1.par, 'Chromaev'):
            p1.par.Chromaev.val = ev
        ctl.module._SHOT_STATE['locked_ev'] = ev
    elif par.name == 'Film304play':
        p1 = op('/project1')
        if hasattr(p1.par, 'Plateplay'):
            p1.par.Plateplay.val = int(par.eval())
