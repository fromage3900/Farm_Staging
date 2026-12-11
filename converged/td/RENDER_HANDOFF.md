# Render -> TD handoff (read this before loading any plate)

Written 2026-12-10 ~16:00 by the render lane. It supersedes every earlier note about which renders TD should load.

## FINAL STATE — closed out 2026-12-11 04:30

Rendering is stopped. This is exactly what exists, what is wrong with it, and how to finish it.

### Final in the team1080 lane (9 shots, in `team1080/exr_manifest.csv`)

`R_Scene12_ENR` (44 fr), `C_Scene26_AC` (13), `C_Scene35_PMB_002` (40), `C_Scene38_PMB_003` (18), `C_Scene41_PMB` (22), `S_Scene21_YJJ` (39), `S_Scene43_YJJ` (36), `S_Scene55_YJJ` (18), `S_Scene63_CRP_Revised` (41). 271 frames total, each 1920x1080 with the 23 channels below, contact sheets in `team1080/_sheets/`.

**Known defect in all 9: the first frame of every shot is wrong.** They were rendered before the scene-evaluation fix: on frame 1 the rigs/lights are in their stale scene-open state, not the animated state (measured: frame 1 probes hit floor/sky at wrong depths where frame 3+ hit the table; RGB averages jump between frame 1 and 3). The fix (a time jog in `prerender/f304_repath.py`, committed) is in the pipeline now but the affected frames were never re-rendered. **To repair: re-render only each shot's first frame, both passes, and re-merge** — see commands below. Do not use frame 1 of any current shot in a comp.

### Partial — not in any manifest, do not load in TD

- `S_Scene62_AC` (frames 0-50 on 2s, 26 frames): 21 of 26 raw ink-pass EXRs exist in `X:/Farm_Staging/render_raw/S_Scene62_AC_balanced/ink/` (frames 0-40). Missing ink frames 42-50, the entire Cryptomatte pass, and all merges. These raw frames were rendered WITH the time-jog fix. To finish: `python converged/pipeline/backup_fast_render.py --shots S_Scene62_AC --preset team1080 --execute` — the renderer reuses existing ink frames.
- `S_Scene54_YJJ`, `S_Scene56_YJJ`: rejected, never re-rendered. Camera-blocking set dressing is hidden at render time via `converged/pipeline/shot_overrides.json` (donut box, syrup bottle). Single test frames with the fix look correct in `smoke_test/blocked_fix/s54.jpg` / `s56.jpg` but **nobody has approved the look** — check those jpgs before committing an hour of render time. Then: `python converged/pipeline/backup_fast_render.py --shots S_Scene54_YJJ S_Scene56_YJJ --preset team1080 --execute`.
- First-frame repair for the 9 final shots: same command per shot after deleting (or moving aside) the shot's first-frame EXR in `team1080/<shot>/` and its raw frame in `render_raw/` — the renderer only fills gaps.

### Operational warnings learned tonight

- **Hang:** one ink pass froze at 74% of a frame with the GPU idle; it had to be killed by hand. `render_shot_gpu.py` has NO hang watchdog — if a log stops growing for >10 minutes, kill the `mayabatch.exe` tree and rerun the same command; existing frames are reused.
- **VRAM:** GPU renders crash or silently write nothing when free VRAM is low (a second render, or the Maya GUI, on the same card). The renderer waits when under ~7 GB free (`F304_MIN_FREE_VRAM_MB` overrides). Never run two GPU renders at once.
- **Runner shells:** the overnight queue died because chained bash one-liners hit Windows fork exhaustion, not because of render errors. Run shots one command at a time, or use `python tools/vfx_queue.py`.
- **`Render.exe` can exit 0 with no image.** Only frames on disk count; the manifest row is only written after every frame passes the channel check.

### Not done, in priority order

1. First-frame repair of the 9 final shots (each is one frame, both passes).
2. Approve the 54/56 test frames, then re-render those two shots.
3. Finish `S_Scene62_AC` (5 ink frames + crypto + merge).
4. Remaining VFX-priority shots not yet rendered at all: see `converged/pipeline/vfx_queue.py` for the list (`S_Scene62_AC` was the last one attempted).
5. `S_Scene19_KS` still references a missing `P_LaptopTwo_KS.ma`; shot 72 is not stamped; the swatter prop may render flat (texture exists in `sourceimages/textures` but the converted shader may not use it — unverified); the Bifrost plan was never written.
6. The alpha of the ink pass is ink-lines-only — build mattes from `crypto_object` (also see below).

---



## Rule

Load a shot in TD only if it is listed in an `exr_manifest.csv` written by `converged/pipeline/render_shot_gpu.py`.
The renderer adds a row only after every frame of the shot exists and passed the channel check below.
Anything not in one of these manifests is not a current render.

| lane | manifest | frames |
|---|---|---|
| backup, 960x540 | `X:/Farm_Staging/converged/images_backup/emergency540/exr_manifest.csv` | `<shot>/<shot>.####.exr` next to the CSV |
| backup, 1280x720 | `X:/Farm_Staging/converged/images_backup/backup720/exr_manifest.csv` | same |
| team res, 1920x1080 | `X:/Farm_Staging/converged/images_backup/team1080/exr_manifest.csv` | same |
| direct `render_shot_gpu.py` runs | `X:/Farm_Staging/converged/images/exr_manifest.csv` | same |

- A manifest that does not exist yet means nothing has been rendered in that lane. Do not substitute another folder.
- Same 10 columns TD already parses; every row is `render_mode=single_pass`, `exr_path` relative to the CSV folder.
- `exr_manifest.json` beside each CSV has width, height, frame count and render time per shot.
- `converged/pipeline/exr_manifest.csv` does not exist and is no longer the target.

First shot through the current pipeline: `C_Scene35_PMB_002`, frames 1-79 on 2s (40 EXRs), `emergency540` lane. Finished 15:57, listed in that manifest, preview at `converged/images_backup/emergency540/C_Scene35_PMB_002/C_Scene35_PMB_002_preview.mp4`. The 1080p `team1080` lane is the current one — see FINAL STATE above.

## Do not load these (stale)

All were made before the GPU pipeline, with CPU settings, the old BG/CHR split, or diagnostic channel sets.

- `smoke_test/motion_proof/**` (also uses `SC012_Breakroom_AiToon_ShotReady`, which is the wrong Breakroom set and is not in the team OneDrive zip)
- `smoke_test/post_disp_fix/**`, `smoke_test/prod_batch_test2/**`
- `smoke_test/aov_contract_test/**`, `smoke_test/frosted_glass_test/**`
- `smoke_test/cpu_gpu_bench/**`, `smoke_test/tuning_matrix/**` (benchmarks; some EXRs are corrupt)
- `smoke_test/gpu_proof/**` except `final/` (bisect outputs with partial channels)
- any `td_manifest.csv` (was written by a dry run for frames that were never rendered; removed)

Stale paths still hard-coded on the TD side, to be replaced with the manifests above:

- `film304_control.py:924` `MANIFEST_CSV_DEFAULT` -> `smoke_test/motion_proof/exr_manifest.csv`
- `film304_control.py:925` `MANIFEST_CSV_FALLBACK` -> `converged/pipeline/exr_manifest.csv`
- `film304_control.py:931-932` built-in `[LOCAL]` shot -> `smoke_test/post_disp_fix/...`
- `_relocate_patch.py:39-41, 65-84, 99-100` -> frosted_glass_test, aov_contract_test, prod_batch_test2, post_disp_fix, motion_proof
- `README_RUN.md:26-27` manifest default

## What a current frame contains

One EXR per frame, 23 channels in this order, zips, ACEScg:

```
R G B A                      half   aiToon beauty with contour ink lines
Z                            float
N.X N.Y N.Z                  half   world-space normals
crypto_object.R .G .B        half   preview only
crypto_object00/01/02 .RGBA  float  Cryptomatte, depth 6, manifest in the header
```

- `A` is the contour ink alpha, not a solid matte. Arnold's contour filter leaves aiToon interiors at alpha 0. Build mattes from `crypto_object`, not from `A`.
- Rendered on GPU as two passes (contour + Z + N, then Cryptomatte) and merged, because contour and Cryptomatte in one GPU render crashes Arnold 7.5.2. Both passes use the same camera and frame, so the layers line up.
- The 540 and 720 lanes use AA 2, ray depth 2 and skip the Breakroom sun-shaft atmosphere. The 1080 lane uses AA 3, ray depth 3 and keeps it.

## Not available yet

- No BG-plate plus character-layer split comes out of the current pipeline. `hybrid_split` rows will not appear until the render lane says so here. `alpha_over_sequence.py` exists for emergency comps but has not been run on current renders.
- References were repaired on 2026-12-10: 63 of the 64 stamped shots resolve everything. The exception is `S_Scene19_KS` (missing `P_LaptopTwo_KS.ma`).

## Asking for a render

```powershell
python converged\pipeline\backup_fast_render.py --shots <shot_id or glob> --preset emergency540 --execute
```

Without `--execute` it prints the commands and renders nothing. Shot ids are in `converged/pipeline/stamped_shots_summary.json`.
