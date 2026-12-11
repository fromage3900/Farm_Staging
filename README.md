# Film 304 — Farm Staging

Public working snapshot of the Film 304 Maya/Arnold render-farm staging project.

The useful production project is `converged/`: a Maya workspace containing the shot scenes, lighting scenes, references, textures, canonical team render-layer documents, experimental render-queue automation, smoke-test harnesses, and TouchDesigner EXR/AOV utilities.

## Important before you clone

- This is a **large production repository**: about **2.6 GB** in the current snapshot.
- Large scenes, textures, images, and renders use **Git LFS**. Install Git LFS before cloning.
- The project is Windows-centric and expects **Maya 2027 + Arnold for Maya (MtoA)**.
- This is a working production snapshot, not a cleaned asset-store package. Some legacy audit scripts still reference external drives that are not part of the repository.
- **Canonical final-render pipeline:** the team's `Render Layer Settings + READ ME.pdf` and its accompanying `Render_Layers_Base.json`. The automated 23-channel single-pass/hybrid work in this repository is a VFX augmentation layer, not a replacement for that baseline.

## Start here — clone the repository

### Recommended clone location

For maximum compatibility with legacy Maya scene files, clone to `X:\Farm_Staging` if you can:

```powershell
git lfs install
git clone -c core.longpaths=true https://github.com/fromage3900/Farm_Staging.git X:\Farm_Staging
cd X:\Farm_Staging
git lfs pull
```

If you do not have an `X:` drive, clone anywhere and use the repository normally — the operational scripts are clone-relative:

```powershell
git lfs install
git clone -c core.longpaths=true https://github.com/fromage3900/Farm_Staging.git
cd Farm_Staging
git lfs pull
```

Optional compatibility trick: if you cloned to `C:\src\Farm_Staging` and need it to appear as `X:\Farm_Staging` for older Maya scene data, map the parent folder for the current Windows session:

```powershell
subst X: C:\src
```

Do not run that if `X:` is already used for something else.

## Updating an existing clone

```powershell
cd X:\Farm_Staging    # or wherever you cloned it
git pull --ff-only
git lfs pull
```

If files such as `.mb`, `.ma`, `.png`, `.tx`, or `.exr` look like tiny text files beginning with `version https://git-lfs.github.com/spec/v1`, Git LFS did not download the real content. Run:

```powershell
git lfs install
git lfs pull
```

## What you need installed

| Requirement | Needed for | Notes |
|---|---|---|
| Git for Windows | cloning/pulling | use the `-c core.longpaths=true` clone command above |
| Git LFS | large assets | run `git lfs install` once per machine |
| Maya 2027 | opening scenes/rendering | default path: `C:\Program Files\Autodesk\Maya2027\bin` |
| Arnold for Maya 2027 | rendering + `oiiotool.exe` | default path: `C:\Program Files\Autodesk\Arnold\Maya2027\bin` |
| NVIDIA GPU + current driver | team final rendering | the PDF explicitly says GPU, not CPU |
| TouchDesigner 2025.32460+ | optional post/VFX lane | only needed for the TD workflow |
| Python with numpy + cv2 | optional TD unpacker tools | system Python is enough for those tools |

If Maya or Arnold is installed somewhere else, set these before running scripts:

```powershell
$env:MAYA_BIN = "C:\Program Files\Autodesk\Maya2027\bin"
$env:ARNOLD_BIN = "C:\Program Files\Autodesk\Arnold\Maya2027\bin"
```

## First health check

From the repository root:

```powershell
overnight_readiness\tools\render_node_preflight.bat
```

This checks disk space, verifies `Render.exe` can write a real OpenEXR, and fails on license/watermark problems.

Then inspect the experimental queue dry run only if you are working on the VFX automation lane:

```powershell
powershell -ExecutionPolicy Bypass -File converged\pipeline\render_farm_commands.ps1 -DryRun
```

**Do not treat that automated queue as the team final-render pipeline yet.** It currently targets the experimental `BG_Set`/`CHR_Beauty` split and the 23-channel VFX EXR contract, not the PDF's production render-layer stack.

## Canonical team final-render pipeline

The authoritative instructions are:

- `converged/docs/onedrive_vfx_postproduction/Render Layer Settings + READ ME.pdf`
- `converged/docs/onedrive_vfx_postproduction/Render_Layers/Render_Layers_Base.json`

In short, the PDF pipeline is:

1. Set Maya's project to the render project root (`converged` in this repository).
2. Open the correct scene from `scenes/Spline animation`.
3. Reference the approved aiToon Breakroom set and `C_Guy` as directed by the PDF; do not add duplicate props unless instructed.
4. Use the File Path Editor to repath textures into `sourceimages` and verify them in Arnold RenderView.
5. Render at 1080p with `Name#.EXT`, **Merge AOVs enabled**, the correct shot camera, and the correct frame range.
6. Arnold Renderer settings: disconnect the environment, set total ray depth to **3**, maximum subdivisions to **5**, disable Maya legacy AOVs, and render on **GPU**.
7. Import the render-layer JSON, then validate and populate the production layers:
   - `AO_RLayer`
   - `Characters_Rlayer`
   - `Shadow_Rlayer`
   - `Background_Rlayer`
8. Enable only the master/AO/character/shadow layers for the first render sequence as described in the PDF.
9. Then disable those, enable only `Background_Rlayer`, switch the Arnold filter to **Contour**, and render the background frame or sequence.
10. Upload final output to the team's OneDrive `Finals` location and update the spreadsheet.

Layer membership is scene-dependent. The PDF requires visible geometry and shadow-catcher assignments to be checked in Maya RenderView; do not assume the automated queue can infer them correctly.

## Experimental VFX automation lane

The scripts under `converged/pipeline/` are being adapted to add the VFX data stream on top of the team baseline. The target VFX EXR is one multichannel file containing RGBA plus Z depth, N normals, and object Cryptomatte channels. That target is real, but **GPU + contour + those additional AOVs is still an open compatibility bug** in this snapshot. Beauty-only GPU contour frames render; the full VFX AOV stack is not yet proven on GPU.

Until that bug is fixed and verified end-to-end, use the PDF workflow above for team final deliverables. Use `render_farm_commands.ps1` only for controlled experiments in the VFX lane, not as the authoritative final-render instructions.

## Emergency backup rendering and alpha compositing

A backup lane is available in `converged/pipeline/` for tonight's time-constraint scenario. It is additive and does not replace the canonical team PDF workflow.

### Fast automated GPU presets

```powershell
# dry run: print exactly what would run
python converged\pipelineackup_fast_render.py --shots C_Scene35_PMB_002 --preset emergency540 --max-frames 2

# render a short emergency proof at 960x540 and make an mp4
python converged\pipelineackup_fast_render.py --shots C_Scene35_PMB_002 --preset emergency540 --max-frames 2 --execute

# render a broader backup at 1280x720
python converged\pipelineackup_fast_render.py --shots "C_Scene35*" --preset backup720 --execute
```

Presets:

| preset | resolution | render settings lane | use |
|---|---:|---|---|
| `emergency540` | 960x540 | fast: AA 2, ray depth 2 | fastest emergency backup |
| `backup720` | 1280x720 | fast: AA 2, ray depth 2 | better backup quality |
| `team1080` | 1920x1080 | balanced: AA 3, ray depth 3 | closer to team settings |

The underlying `render_shot_gpu.py` uses two GPU passes because contour + Cryptomatte in one Arnold GPU render crashes: pass one writes contour beauty/RGBA plus Z/N; pass two writes Cryptomatte with lighting disabled. They are merged into one 23-channel EXR per frame. A merge validation has already produced a 23-channel EXR with a Cryptomatte manifest from real `C_Scene35_PMB_002` raw frames.

### Reuse a background and composite animation over it

Use `alpha_over_sequence.py` when you have one reusable background plate and a foreground/character RGBA sequence:

```powershell
python converged\pipelinelpha_over_sequence.py `
  --bg "path	oackground_plate.exr" `
  --fg-glob "path	o\character_sequence\*.exr" `
  --out "converged\images_backup\composites\shotname" `
  --mp4
```

The compositor compensates for Arnold contour alpha: if a character interior has zero alpha but visible RGB, it reconstructs enough matte for an emergency composite. It writes `comp.####.png` and optionally `composite_preview.mp4`. This is a backup/review path, not a substitute for final layered team renders.

## Opening the Maya project manually

1. Open Maya 2027.
2. Set the Maya project/workspace to the repository's `converged` folder.
3. Shot lighting files live in `converged/scenes/lighting/`.
4. Source animation/layout scenes live in `converged/scenes/Spline animation/`.
5. Shared rigs and set masters live in `converged/scenes/Refrences/`.

`Refrences` is intentionally spelled that way because existing scene data uses that path. Do not rename it casually.

## Render output contracts — do not mix these up

### Team final baseline

For final team deliverables, follow the PDF pipeline above: production render layers, Merge AOVs, GPU, contour background pass, 1080p, ray depth 3, max subdivisions 5, and Maya legacy AOVs disabled.

### VFX data contract being built on top

`AOV_CONTRACT_PROMPT.md` describes the additional VFX data target: one multichannel half-float EXR per frame containing RGBA beauty, `Z`, `N`, and `crypto_object` Cryptomatte data. That file is intended to feed TouchDesigner/post without extra render passes.

This VFX target is **not yet a proven replacement** for the team baseline because Arnold GPU currently crashes or fails when contour rendering is combined with the extra AOV stack in the tested scenes. Treat `BG_Set`/`CHR_Beauty` and single-pass 23-channel output as experimental until the GPU compatibility bug is isolated, fixed, and verified on full frames.

## TouchDesigner / post lane

The TD utilities live in `converged/td/`:

- `exr_aov_unpacker.py` — inspect and unpack multichannel EXRs into TD-friendly Z/N/ID files.
- `load_manifest_snippet.py` — manifest-loading helper.
- `README_RUN.md` — detailed TD runbook and manifest schema.

Useful unpacker commands:

```powershell
python converged\td\exr_aov_unpacker.py selftest
python converged\td\exr_aov_unpacker.py inspect <path-to-exr>
python converged\td\exr_aov_unpacker.py unpack <path-to-exr> --cache <cache-folder>
```

## Repository layout

| Path | Purpose |
|---|---|
| `converged/` | operational Maya project: scenes, references, textures, pipeline, TD utilities |
| `converged/pipeline/` | experimental VFX stamping/queueing plus render verification and EXR audit tools |
| `overnight_readiness/` | render-node preflight and overnight proof/audit utilities |
| `smoke_test/` | small focused validation renders and test harnesses |
| `logs/` | convergence, validation, and render-verification reports |
| `render_profile/` | isolated Maya profile used to avoid command-port conflicts in batch renders |
| `tools/` | provenance/audit utilities |
| `probe_farm_deps.py` | Maya dependency probe for the converged project |
| `repath_set_masters.py` | repair/repath the two set-master files inside `converged` |
| `clean_set_master_aovs.py` | remove/reset AOV bloat on set masters |
| `AOV_CONTRACT_PROMPT.md` | experimental VFX EXR/AOV target; does not supersede the team PDF baseline |

## Intentionally not included

The public operational repository does **not** include:

- `baseline/` — redundant source snapshot; its files are represented in `converged/`
- `_onedrive_20261210/` — bulky source ZIP archives and private/link-bearing download artifacts
- Maya thumbnail/autosave/cache junk
- Python `__pycache__` files

This keeps the clone focused on the usable production project instead of duplicate packaging.

## Batch-render safety notes

- `converged/pipeline/render_farm_commands.ps1` sets `MAYA_APP_DIR` to the repository's clean `render_profile` folder. This prevents interactive Maya command-port/userSetup conflicts from killing batch jobs.
- Never trust a zero exit code alone. Confirm that expected EXR files exist and are non-trivial in size.
- Always pass an explicit shot camera through the queue. Several breakroom scenes also contain environment cameras.
- Do not disable the contour filter to resolve denoiser warnings; the contour look is part of the production style.

## Contributing / making changes

1. Pull first:

   ```powershell
   git pull --ff-only
   git lfs pull
   ```

2. Keep generated render output out of commits unless it is a deliberate proof artifact.
3. Do not commit credentials, license files, local `.env` files, or private cloud/document links.
4. Large binary assets should already be caught by `.gitattributes`; before pushing, check:

   ```powershell
   git lfs status
   ```

5. Push your branch/commit:

   ```powershell
   git push
   ```

## License / reuse

No license file is currently included. Public visibility makes the repository easy to clone, but it does not by itself grant reuse rights for the film assets, rigs, textures, or scenes. Contact the repository owner before reusing material outside the Film 304 production.
