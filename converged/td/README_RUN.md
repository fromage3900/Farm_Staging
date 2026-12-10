# Film 304 — TouchDesigner Priority 1 Runbook

Working proof of motion + scene swap for the Film 304 VFX pipeline in TouchDesigner.

## Files

| file | role |
|---|---|
| `exr_aov_unpacker.py` | oiiotool-based multichannel EXR unpacker (Z float32, N half16 0.5N+0.5, Cryptomatte object ID matte). CLI + module. |
| `film304_control.py` | contents of `/project1/film304_suite/film304_control` DAT — shot swap, locked EV, playback tick, export_shot_video. |
| `parexec_film304.py` | contents of `/project1/film304_suite/parexec_film304` DAT — parameter callbacks. |
| `shd_chroma_comp.glsl` | `/project1/source_ingest/shd_chroma_comp` — Arnold contour-alpha `CHR_Beauty` over `BG_Set` compositor (`Chromacontour=1`) + standard premultiplied RGBA mode (`Chromacontour=0`). |
| `setup_priority1_td.py` | one-shot applier: pushes DAT text + shader, creates Film304 page controls, locks 24 fps, sets UI defaults. Run with system python while TD is live. |

## Opening the project

Open `F:/MelodiaTouchDesigner_Film304_Readiness_20261209/grandmaster_melodia7.16.toe`
in TouchDesigner 2025.32460+. The project is locked to **24 fps** (`project.cookRate = 24`,
`/local/time` rate 24, Interpolate Frames Off on all plate readers) and opens
`/win_studio_ui` on the **Film304** tab with the TD toon overlay OFF
(`Toonenable = 0` — Arnold already bakes contours).

## Shot Swap (Film304 page, top of `/project1`)

1. `Film304manifest` — path to Neon's `exr_manifest.csv`
   (default `X:/Farm_Staging/smoke_test/motion_proof/exr_manifest.csv`,
   falls back to `X:/Farm_Staging/converged/pipeline/exr_manifest.csv`).
2. `Film304refreshmanifest` — re-read the CSV and repopulate the menu.
3. `Film304shot` — shot menu. `[LOCAL]` entries are built-in ready shots;
   farm entries appear automatically as the CSV updates.
4. `Film304loadshot` — loads the selected shot: unpacks AOVs, wires
   `Platefile`/`Chromafile`/`Depthfile`/`Normalfile`/`Idmattefile`,
   calibrates EV **once** (p95 target 0.38) and locks it for the shot.
5. `Film304play` / `Film304frame` — live on-2s playback at 24 fps (each source
   frame held for `step` ticks) / scrubbing by source-frame index.
6. `Film304exportvideo` — deterministic export (realtime OFF, locked EV,
   per-file stepping, fingerprint-verified) to ProRes 422 HQ `.mov` and/or
   review H.264 `.mp4` at 24 fps with ffprobe + framemd5 validation, written
   next to `export_sequence_report.json` in the shot's portfolio folder.

## Manifest schema (10-column hybrid)

```csv
shot_id,render_mode,bg_path,chr_path,exr_path,start_frame,end_frame,step,is_locked_cam,is_glass_split
SC012_Breakroom_AiToon_ShotReady,single_pass,,,images/SC012.../SC012....####.exr,36,46,2,false,false
S_Scene1_JCF,hybrid_split,images/.../BG_Set/....0045.exr,images/.../CHR_Beauty/....####.exr,,45,55,2,true,false
```

- `hybrid_split` (locked cam): `bg_path` is ONE held 23-channel multichannel EXR
  (unpacked once); `chr_path` is the animated 4-channel RGBA `CHR_Beauty`
  sequence on 2s, composited over `BG_Set`. Because Arnold's `contour_filter`
  writes contour ink opacity into `CHR_Beauty.A` (leaving the character interior
  `A = 0` with solid `RGB > 0` on black), `Chromacontour = 1` builds the solid
  character mask via `max(A, bodyMask(RGB))` and multiplies contour ink cleanly;
  set `Chromacontour = 0` for standard solid-alpha premultiplied RGBA layers.
- `single_pass` (moving cam): `exr_path` is the animated 23-channel multichannel
  sequence; every frame is unpacked (Z/N/crypto) into the AOV cache.
- Paths may be relative to the CSV's folder. `####` expands over
  `start_frame..end_frame` stepping `step`. Legacy 7-column CSVs
  (`is_static_bg`) are still accepted.

## Unpacker CLI

```
python exr_aov_unpacker.py inspect <exr>
python exr_aov_unpacker.py unpack <exr> --cache <cache_dir>
python exr_aov_unpacker.py selftest
```

- `_Z.exr`: float32, R=G=B=Z, A=1 (TD `source_ingest` depth contract).
- `_N.exr`: half16, `0.5*N+0.5` world-space encoded, A=1 (absent when the
  source has no N — TD falls back to alpha-rim/luma edges).
- `_ID.exr`: half16 semantic Cryptomatte — R glass/door/window, G characters,
  B props/floor, A=1. Hex IDs decode **big-endian**
  (`struct.unpack('>f', bytes.fromhex(h))` — verified against
  `scene35_aitoon_f0080_raw.exr`, 42 manifest matches vs 0 little-endian).
- Cache: `cache/aov_unpacked/<shot>/` — skips work when source mtime+size match.

Requires `C:/Program Files/Autodesk/Arnold/Maya2027/bin/oiiotool.exe` and
system python with numpy+cv2.

## EV calibration contract

- Auto EV targets p95 = **0.38**, clamped [-2, +6], quarter-stop rounded.
- Loading a shot calibrates EV **once** and locks it (`_SHOT_STATE['locked_ev']`),
  applied identically to `Plateev` and `Chromaev`. Never re-calibrates during
  scrub or export.
- Directly editing `Platefile`: 2-frame-delayed callback re-calibrates for
  EXR sources, or resets `Plateev = 0` + `Plateautoexr = 0` for LDR (png/jpg/mp4).

## Reproducing the live setup on any 7.15+ project

```
python F:/film-304-toon-spine/Tools/td_film304/setup_priority1_td.py
```

(with TD running and Envoy MCP on 127.0.0.1:9870). Idempotent.


## Priority 2 additions

- `shotfx_shaders.py` / `build_film304_shot_fx.py` � Shot FX shader chain upgraded:
  `pass_spider_fx` input 3 is now the Cryptomatte **ID matte** (`in_id_matte`).
  Spider rim/gloss/hatch/eye-throb are gated by the character bucket (`idSamp.g`)
  with an eroded-silhouette rim; frosted glass uses the glass bucket (`idSamp.r`)
  with a Sobel cryptomatte frame edge; floor-chase micro-contrast boosts
  floor/props (`idSamp.b`) while protecting characters.
- `presets/17..26_*.json` � storyboard-aligned shot presets (all `Toonenable: 0`,
  exposure-centered, `Shotfxenable: 1`). New: `25_Shot48_Daylight_Backsplash`,
  `26_Shot55_Spider_Macro_Escalation`.
- Shot state persists across DAT recompiles / `.toe` reloads via COMP storage
  (`film304_suite` key `film304_shot_state`); reopening the project resumes
  live playback of the selected manifest shot automatically when
  `Plateplay == 1`.
- Live-FX hero export example: `exports/portfolio/SC012_Shot12_HeroFX/`
  (ProRes 422 HQ + review mp4, 24 fps, 6 unique source frames x2 on-2s hold).
