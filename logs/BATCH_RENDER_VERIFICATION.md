# CORRECTION 2026-12-10 (session closeout) — READ THIS FIRST

Sections of the original report below are anchored on the WRONG canonical source.
The cold-archive v002 master is STALE reference material, not the foundation.
The foundation is Oscar's farm in `X:\Farm_Stagingaseline\`, converging into
`X:\Farm_Staging\converged\`. Consequences:

- The "converged copy is not the hash-verified master" defect claim is INVALID —
  divergence from the archive file is expected, not a bug.
- "No renderable camera" is a camera-ALIGNMENT task, not missing content:
  every shot scene carries its own camera already.
- The fleet's own proof infrastructure lives in `X:\Farm_Staging\overnight_readiness\`
  (proofs/, shot_frame_audit.csv, preflight logs) — use it, not parallel smoke tests.
- The output contract is `AOV_CONTRACT_PROMPT.md` (single-pass EXR: RGBA+Z+N+crypto_object;
  no layer split except possibly frosted-glass shots 41/43/47).

WHAT STILL STANDS (infrastructure-validated, canonical-independent):
1. Render.exe batch DOES preserve contour_filter 1.65 + all imagers + crypto AOVs.
2. MAYA_APP_DIR isolation is REQUIRED for batch jobs: dcc-mcp-maya userSetup
   commandPort conflicts kill renders (exit 210/211) whenever any other mayapy/maya
   process runs. Fix validated: set MAYA_APP_DIR=X:\Farm_Stagingender_profile.
3. Exit 0 can mean ZERO frames written — queue runners must verify output files
   exist and are non-trivial size, never trust exit codes alone.
4. Tracker analysis + YJJ rule: X:\Farm_Staging\logs\shot_tracker_analysis.json,
   SHOT_TRACKER_20_PROBE_UPDATE.md (1280 frames total, ~48 machine-hours on 4).
5. SC046 flag: verify its shot camera alignment first — it was the one shot where
   no shot-camera renderable was observed.

# Film 304 — Batch Render Verification (2026-12-10)

Verified on the real production scene `S_Breakroom_AiToonShaded_v002_20261203.mb`,
frame 1 @ 640x360, `Render.exe -r arnold -rl Film304_Beauty -cam CAM_BR_EspressoCounterShape`.

## VERDICT: Render.exe batch is contour-safe — production rule 3 holds

Evidence (`X:/Farm_Staging/smoke_test/prod_batch_test2/Film304_Beauty/prodbatch.0001.exr`):
- 18-channel float EXR written: RGBA, Z, RGBA_default, crypto_object, crypto_material, emission — full contract
- `contour_filter` (width 1.65) active on RGBA + RGBA_default + crypto AOVs per Arnold log
- All 3 imagers ran in batch: OIDN denoiser, lens effects (bloom), light mixer
- License checkout clean in batch (~1s)
- Wall time ~3 min/frame incl. startup at 640x360 — matches the documented 230-256s benchmark
- Gamma-lifted output is pixel-identical in composition/lighting/steam/toon to owner's `qa/v002_beauty_proof_640x360.png`
- Known accepted tradeoff observed: `[imager] contour_filter incompatible with FIS ... denoiser will still run` (documented in v002 RENDERING.md — do NOT "fix" by disabling contour)

## CRITICAL BLOCKER FOUND + FIX VALIDATED: dcc-mcp-maya userSetup kills batch renders

First attempt FAILED with exit 210/211 before rendering anything:
- `mcp-for-maya userSetup: could not open commandPort` → RecursionError cascade → `lost sys.stderr` → Python broken → "scene failed to render"
- Trigger: ANY other Maya/mayapy instance on the machine holding the commandPort (a mayapy.exe probe/verify process was running concurrently — no interactive Maya needed)
- **This is intermittent by nature**: evening tests pass, 3am queue jobs die when a stray process holds the port. This would have eaten the Dec 15 overnight.

### Fix (validated): isolate render jobs with MAYA_APP_DIR

```
set MAYA_APP_DIR=X:\Farm_Staging\render_profile
Render.exe -r arnold ...
```

With MAYA_APP_DIR pointed at a clean profile dir, userSetup never loads the dcc-mcp
module (it lives in the OneDrive user modules path), no commandPort is opened,
and the render completed exit 0 WHILE another mayapy instance was running.
System plugins (MtoA, Bifrost) are unaffected — they load from Program Files.

**Every render-queue launcher must set MAYA_APP_DIR to a farm-local clean profile.
Do not rely on stripping the module — other lanes use it interactively.**

## ShotReady workspace discovery (affects convergence planning)

`X:/ColdArchive_FromG/.../Film304_MayaWorkspace_2026-11-26/shots/` contains all 20
tracker shots as self-contained Maya projects (`SC###_*_ShotReady.mb`) with:
- references already repathed project-relative, textures bundled
- correct renderable shot cameras (validated per `shot_inspect.json`)
- render globals mostly placeholder 1-10 — frame ranges NOT locked there;
  real frame counts come from animation playback (see shot_tracker_analysis.json)

Per-shot renderable shot cameras (ShotReady builds):
SC002 C_Scene2_JCFShape | SC005 Scene5_CamShape | SC008/10/12/38/42 cameraShape1 |
SC016 RenderCamShape | SC020 C_Scene20_ENRShape | SC023 C_Scene23_ENRShape |
SC027/62/63/64/65/66/68 MainCamShape | SC034 C_Scene34_KMPShape | SC056 camera_sceenShape56

Caveats for the queue:
- Every breakroom shot ALSO has env cam `S_Breakroom_ZMJ1:CAM_BR_EspressoCounterShape`
  renderable — batch jobs MUST pass `-cam` explicitly or risk double/wrong cameras.
- **SC046 defect: no shot camera renderable at all** in the ShotReady build (only env cam).
- Missing-4 canon layouts were copied into converged `scenes/Layout canon/` and probed,
  but the ShotReady projects are the superior lineage for SC002/10/12/34 — recommend
  converging from the workspace, not the raw layout files.
- Open question: ShotReady builds predate the Dec 1 animation freeze — verify whether
  their animation matches the post-freeze spline dump before choosing the render source.
