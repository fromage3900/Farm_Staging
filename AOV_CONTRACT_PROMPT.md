# Film304 — experimental VFX AOV contract for the TouchDesigner post pipeline

## Context

**Status:** experimental VFX augmentation. This does **not** supersede the team's `Render Layer Settings + READ ME.pdf` production pipeline. The team baseline remains GPU, Merge AOVs, ray depth 3, max subdivisions 5, Maya legacy AOVs disabled, production render layers, and contour background rendering. The extra Z/N/Cryptomatte contract below must be made to work on top of that baseline; at the time of writing GPU + contour + this extra AOV stack is still an open bug.

TD post effects need auxiliary data beyond the RGBA beauty. Everything below
rides inside the SAME render pass as the beauty — no extra render layers, no
re-render cost beyond trivial buffer write time. Do NOT create separate render
layers/passes for any of these.

## Required output contract (per shot)

One multi-channel half-float EXR per frame, zips compression, ACEScg, containing:

| channel set | Arnold AOV | cost | used for |
|---|---|---|---|
| RGBA (existing) | beauty | — | base plate |
| Z | built-in `Z` depth AOV | ~free | depth-of-field, depth fog, floor-plane masks |
| N | built-in `N` camera-space normals | ~free | rim light, normal-cel shading |
| crypto_object00–02 | Cryptomatte (object level) | small | per-object isolation: frosted-glass door, props, furniture |

Notes:
- Z should be written as float32 if the driver allows per-channel precision;
  half is acceptable at room scale if not.
- Cryptomatte: standard Arnold `crypto_object` with default 3 levels is enough.
  Manifest sidecar must be enabled (default) so TD can resolve names.
- Do NOT split these into separate files — one EXR per frame, all channels.
- Naming/frame contract stays as-is: <shot>.####.exr, 4-digit padding, period in ext.

## What we deliberately do NOT need
- No separate mattes per character (see below — we get that free)
- No motion vectors, no deep, no light groups, no per-light AOVs
- No denoiser on the AOVs (denoise beauty only; AOVs are noiseless by nature)

## Render-layer question for you
The current smoke workflow renders BG_Set and CHR_Beauty as separate layers
(2x render cost). If the split exists only for compositing control,
cryptomatte_object makes it unnecessary — characters can be isolated from a
single combined render. Keep the split ONLY if it exists for lighting
(light-linking) reasons. Exception: shots 41/43/47 (frosted glass) may need
the glass as its own layer regardless — matte edges through transparency do
not anti-alias correctly through cryptomatte. Please test-render one frame of
the frosted-glass door with contour filter active and report how the toon ink
interacts with the transparency — that interaction is a flagged production risk.

## Validation gate
After adding AOVs, re-render smoke_BG_Set.0001 and smoke_CHR_Beauty.0001 and
verify with oiiotool --info -v that channels Z, N, and crypto_object* are
present, then drop the paths in the farm staging folder for TD ingestion testing.
