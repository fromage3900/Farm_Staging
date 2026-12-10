"""Minimal TouchDesigner Textport Manifest Loader for Film 304 (Hybrid Architecture).

Loads pipeline/exr_manifest.csv relative to project.folder into a Table DAT ('shot_manifest')
and exposes a single 'Shotindex' parameter driving existing 'bg_in' and 'chr_in' Movie File In TOPs:
  - hybrid_split (locked cams): bg_in = BG_Set (held 1f multichannel), chr_in = CHR_Beauty (sequence RGBA)
  - single_pass  (moving cams): bg_in = single combined multichannel sequence, chr_in = '' (disabled)

Run in TouchDesigner Textport:
  exec(open(project.folder + '/td/load_manifest_snippet.py').read())
"""


def setup_film304_manifest(target_comp_path="/project1"):
    comp = op(target_comp_path)
    if comp is None:
        comp = ui.panes.current.owner

    dat = comp.op("shot_manifest") or comp.create(tableDAT, "shot_manifest")
    dat.par.file = "pipeline/exr_manifest.csv"
    dat.par.loadonstart = True
    dat.par.reload.pulse()

    page = None
    for p in comp.customPages:
        if p.name == "Film304Manifest":
            page = p
            break
    if page is None:
        page = comp.appendCustomPage("Film304Manifest")

    if not hasattr(comp.par, "Shotindex"):
        p_idx = page.appendInt("Shotindex", label="Shot Index")[0]
        p_idx.min = 0
        p_idx.clampMin = True
        p_idx.default = 0
    max_row = max(0, dat.numRows - 2)
    comp.par.Shotindex.max = max_row
    comp.par.Shotindex.clampMax = True

    bg_top = comp.op("bg_in")
    chr_top = comp.op("chr_in")
    row_expr = "int(me.parent().par.Shotindex) + 1"
    if bg_top is not None:
        bg_top.par.file.expr = (
            f"op('shot_manifest')[{row_expr}, 'bg_path'].val.replace('####', str(int(op('shot_manifest')[{row_expr}, 'start_frame'])).zfill(4)) "
            f"if (op('shot_manifest')[{row_expr}, 'render_mode'] == 'hybrid_split' and op('shot_manifest')[{row_expr}, 'bg_path'] not in ('', 'NOT_RENDERED')) "
            f"else ('' if op('shot_manifest')[{row_expr}, 'exr_path'] in (None, '', 'NOT_RENDERED') "
            f"else op('shot_manifest')[{row_expr}, 'exr_path'].val.replace('####', str(int(me.time.frame)).zfill(4)))"
        )
    if chr_top is not None:
        chr_top.par.file.expr = (
            f"'' if (op('shot_manifest')[{row_expr}, 'render_mode'] != 'hybrid_split' or op('shot_manifest')[{row_expr}, 'chr_path'] in (None, '', 'NOT_RENDERED')) "
            f"else op('shot_manifest')[{row_expr}, 'chr_path'].val.replace('####', str(int(me.time.frame)).zfill(4))"
        )

    print(
        f"[Film304] Loaded hybrid shot_manifest rows={max(0, dat.numRows - 1)} in {comp.path}; "
        f"bg_in={'OK' if bg_top else 'MISSING'}, chr_in={'OK' if chr_top else 'MISSING'}"
    )


setup_film304_manifest()
