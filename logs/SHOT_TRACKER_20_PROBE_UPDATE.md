# Film 304 — Shot Tracker Probe Update (auto-generated)

- Source: `X:\Farm_Staging\logs\convergence_report.json`
- Generated: `2026-12-10T12:36:20`
- Shots found in converged inventory: **16/20** (canon-layout only: 4, missing: 0, lineage conflicts: 3)
- Total animation frames across found shots: **1280**
- Render budget at benchmark (8.9 min/frame marginal): **191.1 h** one machine, **47.8 h** on four

| # | Scene | Status | Picked file | Cameras (renderable) | Playback | Frames | Missing refs |
|---|---|---|---|---|---|---:|---:|
| 1 | 2 | **CANON_ONLY** (not converged) | `SC002/L_Scene2_JCF.mb` | C_Scene2_JCFShape | 0.0-66.0 | 67 | None |
| 2 | 5 | FOUND | `scenes/Spline animation/S_Scene5_JCF.mb` | Scene5_CamShape | 367.0-416.0 | 50 | 2 |
| 3 | 8 | FOUND | `scenes/Spline animation/S_Scene8_JCF.mb` | cameraShape1* | 566.0-697.0 | 132 | 2 |
| 4 | 10 | **CANON_ONLY** (not converged) | `SC010/L_Scene10_ZMJ.mb` | cameraShape1* | 1.0-61.0 | 61 | None |
| 5 | 12 | **CANON_ONLY** (not converged) | `SC012/L_Scene12_ZMJ.mb` | cameraShape1* | 1.0-87.0 | 87 | None |
| 6 | 16 | FOUND | `scenes/Spline animation/S_Scene16_ENR.ma` | RenderCamShape* | 1.0-82.0 | 82 | 2 |
| 7 | 20 | FOUND | `scenes/Spline animation/S_Scene20_JCF.mb` | cameraShape1 | 1.0-59.0 | 59 | 3 |
| 8 | 23 | FOUND | `scenes/Spline animation/B_Scene23_KS.mb` | pasted__C_Scene23_ENRShape* | 1.0-53.0 | 53 | 3 |
| 9 | 27 | FOUND | `scenes/Spline animation/S_Scene27_ENR.mb` | MainCamShape, backShape | 0.0-46.0 | 47 | 4 |
| 10 | 34 | **CANON_ONLY** (not converged) | `SC034/L_Scene34_KMP.ma` | C_Scene34_KMPShape* | 2130.0-2221.0 | 92 | None |
| 11 | 38 | CONFLICT dupes! | `scenes/Spline animation/S_Scene38_JCF.mb` | MAINCAM, Scene38_CAM_PMB*, TestCAMShape | 157.0-218.0 | 62 | 6 |
| 12 | 42 | FOUND | `scenes/Spline animation/C_Scene42_PMB_001.mb` | MAINCAM, Scene40_CAM_PMB, Scene42_CAM_PMB, TestCAMShape | 372.0-426.0 | 55 | 7 |
| 13 | 46 | FOUND | `scenes/Spline animation/S_Sceen46_OSC.mb` | camera_sceenShape46 | 0.0-40.0 | 41 | 3 |
| 14 | 56 | FOUND (YJJ pick) | `scenes/Spline animation/S_Scene56_YJJ.mb` | C_Scene56_KMPShape*, pasted__C_Scene23_ENRShape, pasted__C_Scene23_ENRShape, pasted__C_Scene23_ENRShape | 3484.0-3554.0 | 71 | 4 |
| 15 | 62 | CONFLICT dupes! | `scenes/Spline animation/S_Scene62_AC.mb` | MainCamShape, backShape (locked: Cam_Shot62Shape62 1-48) | 0.0-50.0 | 51 | 3 |
| 16 | 63 | CONFLICT dupes! | `scenes/Spline animation/S_Scene63_CRP.mb.mb` | Cameron_Animation_CamShape, MainCamShape, backShape (locked: Cam_Shot63AShape1/Cam_Shot63BShape1 49-72/73-120) | 0.0-80.0 | 81 | 6 |
| 17 | 64 | FOUND | `scenes/Spline animation/S_Scene64_ENR.mb` | MainCamShape, backShape, leftShape (locked: Cam_Shot64AShape1/Cam_Shot64BShape1 121-144/145-192) | 0.0-52.0 | 53 | 6 |
| 18 | 65 | FOUND | `scenes/Spline animation/S_Scene65_ENR.mb` | MainCamShape, backShape, leftShape, persp1Shape* | 48.0-84.0 | 37 | 6 |
| 19 | 66 | FOUND | `scenes/Spline animation/S_Scene66_ENR.mb` | MainCamShape, backShape, leftShape, persp1Shape*, persp2Shape* | 85.0-134.0 | 50 | 6 |
| 20 | 68 | FOUND | `scenes/Spline animation/S_Scene68_ENR.mb` | MainCamShape, backShape, leftShape, persp1Shape*, persp2Shape*, persp3Shape*, persp4Shape* (locked: CAM_SC68_MainShape1 1-120) | 172.0-220.0 | 49 | 6 |

`*` = renderable flag set on camera shape

## Lineage conflicts needing owner decision

(YJJ-preferred auto-resolution applied per owner rule; conflicts below have no YJJ variant or multiple)

- Scene 38: `scenes/Spline animation/S_Scene38_JCF.mb`, `scenes/Spline animation/C_Scene38_PMB_003.mb`
- Scene 62: `scenes/Spline animation/S_Scene62_AC.mb`, `scenes/Spline animation/B_Scene62_AC.mb`
- Scene 63: `scenes/Spline animation/S_Scene63_CRP.mb.mb`, `scenes/Spline animation/S_Scene63_CRP_Revised.mb`

## Render budget

- `total_animation_frames`: 1280
- `benchmark_marginal_min_per_frame`: 8.9
- `one_machine_hours`: 191.1
- `four_machine_hours`: 47.8
- `note`: Playback-range frames across found shots only; startup charged once per shot job. Excludes lighting iteration.
