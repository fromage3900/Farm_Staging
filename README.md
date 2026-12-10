# Film 304 — Farm Staging

Public working snapshot of the Film 304 Maya/Arnold render-farm staging project.

The useful production project is `converged/`: a Maya workspace containing the shot scenes, lighting scenes, references, textures, render-queue commands, smoke-test harnesses, and TouchDesigner EXR/AOV utilities.

## Important before you clone

- This is a **large production repository**: about **2.6 GB** in the current snapshot.
- Large scenes, textures, images, and renders use **Git LFS**. Install Git LFS before cloning.
- The project is Windows-centric and expects **Maya 2027 + Arnold for Maya (MtoA)**.
- This is a working production snapshot, not a cleaned asset-store package. Some legacy audit scripts still reference external drives that are not part of the repository; the operational render path documented below is self-contained apart from Maya/Arnold.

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
| NVIDIA GPU + current driver | optional GPU rendering | CPU rendering is the safe default |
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

Then dry-run the production queue:

```powershell
powershell -ExecutionPolicy Bypass -File converged\pipeline\render_farm_commands.ps1 -DryRun
```

The dry run should list the stamped shot queue and print the render commands without rendering frames.

## Rendering one shot

Start with one shot, CPU, dry run:

```powershell
powershell -ExecutionPolicy Bypass -File converged\pipeline\render_farm_commands.ps1 -ShotFilter "C_Scene35_PMB_002" -Device cpu -Threads 16 -DryRun
```

If the command looks correct, remove `-DryRun` to render:

```powershell
powershell -ExecutionPolicy Bypass -File converged\pipeline\render_farm_commands.ps1 -ShotFilter "C_Scene35_PMB_002" -Device cpu -Threads 16
```

Outputs are written under:

```text
converged/images/
```

Use `-ShotFilter "*"` or omit `ShotFilter` only when you intentionally want the full queue.

For GPU rendering, use `-Device gpu`. GPU Arnold toon rendering is a fast/direct-lighting path; validate it against CPU before using it for finals.

## Opening the Maya project manually

1. Open Maya 2027.
2. Set the Maya project/workspace to the repository's `converged` folder.
3. Shot lighting files live in `converged/scenes/lighting/`.
4. Source animation/layout scenes live in `converged/scenes/Spline animation/`.
5. Shared rigs and set masters live in `converged/scenes/Refrences/`.

`Refrences` is intentionally spelled that way because existing scene data uses that path. Do not rename it casually.

## Render output contract

Read `AOV_CONTRACT_PROMPT.md` before changing render settings.

The intended TouchDesigner-ready contract is one multichannel half-float EXR per frame containing:

- RGBA beauty
- `Z` depth
- `N` normals
- `crypto_object` Cryptomatte data

The pipeline uses two shot modes:

- **Locked-camera shots:** one static multichannel `BG_Set` frame plus animated `CHR_Beauty` frames.
- **Moving-camera shots:** one combined multichannel pass per frame.

Frame output normally uses `<shot>.####.exr`, 4-digit padding, on-2s stepping where specified in `converged/pipeline/stamped_shots_summary.json`.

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
| `converged/pipeline/` | shot stamping, render queue, render verification, EXR audit tools |
| `overnight_readiness/` | render-node preflight and overnight proof/audit utilities |
| `smoke_test/` | small focused validation renders and test harnesses |
| `logs/` | convergence, validation, and render-verification reports |
| `render_profile/` | isolated Maya profile used to avoid command-port conflicts in batch renders |
| `tools/` | provenance/audit utilities |
| `probe_farm_deps.py` | Maya dependency probe for the converged project |
| `repath_set_masters.py` | repair/repath the two set-master files inside `converged` |
| `clean_set_master_aovs.py` | remove/reset AOV bloat on set masters |
| `AOV_CONTRACT_PROMPT.md` | required EXR/AOV output contract |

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
