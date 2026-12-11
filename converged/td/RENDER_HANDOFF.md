# Render -> TD handoff (read this before loading any plate)

Written 2026-12-10 ~16:00 by the render lane. It supersedes every earlier note about which renders TD should load.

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

First shot through the current pipeline: `C_Scene35_PMB_002`, frames 1-79 on 2s (40 EXRs), `emergency540` lane. Finished 15:57, listed in that manifest, preview at `converged/images_backup/emergency540/C_Scene35_PMB_002/C_Scene35_PMB_002_preview.mp4`. It is the only current sequence so far.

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
- Only shots whose set reference resolves are renderable; 30 of the 64 stamped shots still need their set reference fixed before they can render.

## Asking for a render

```powershell
python converged\pipeline\backup_fast_render.py --shots <shot_id or glob> --preset emergency540 --execute
```

Without `--execute` it prints the commands and renders nothing. Shot ids are in `converged/pipeline/stamped_shots_summary.json`.
