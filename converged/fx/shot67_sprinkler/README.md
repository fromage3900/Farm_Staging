# Film304 SC067 Sprinkler FX v001

Local metric, Y-up Houdini lookdev for the Scene 67 sprinkler beat: water streaks, splash arcs, and wet-contact point signals for source cut frames **131-171 at 24 fps**. Canonical scene reference: `X:/Farm_Staging/converged/scenes/lighting/S_Scene67_ENR.ma`; candidate Maya render camera noted by production is `|persp1|persp1Shape`.

This is **not** a final composite and does not use a matched set or camera cache. No shot/set geometry was imported, and no geometry was pulled from other drives.

## Files

- `Film304_SC067_Sprinkler_v001.hiplc` — native Houdini Indie scene, saved at frame 151.
- `build_sprinkler.py` — hython builder that creates the network and saves the HIP.
- `sprinkler_sop.py` — pure geometry generation source. The builder embeds this source into the three Python SOPs, so the saved HIP is self-contained.
- `validate_sprinkler.py` — fresh-hython validation/cook harness.
- `sprinkler_validation.json` — cooked stream samples and validation records.
- `Film304_SC067_Sprinkler_contact_sheet.png` — labeled 131/151/171 motion contact sheet.
- `build_log.txt`, `validation_log.txt`, `audit_log.txt` — command evidence.

## Network

Root control container:

```text
/obj/SC067_SPRINKLER
```

Output branches:

```text
/obj/SC067_SPRINKLER/water_solver/OUT_WATER_STREAKS
/obj/SC067_SPRINKLER/contact_solver/OUT_SPLASH_ARCS
/obj/SC067_SPRINKLER/wet_solver/OUT_WET_CONTACTS
```

`OUT_WATER_STREAKS` carries the water display and render flags. The splash and wet outputs are separate named null streams for downstream render/import use.

## Controls

All controls are spare parameters on `/obj/SC067_SPRINKLER`; there are no button parameters.

| Parameter | Default | Meaning |
|---|---:|---|
| `startframe` | `131` | First frame of the source cut; solver time is zero here. |
| `rate` | `135.0` | Drops per second before per-drop phase offsets. |
| `seed` | `67` | Deterministic random seed. |
| `headx` | `0.0` | Local sprinkler head X in metres. |
| `heady` | `2.7` | Local sprinkler head height in metres. |
| `headz` | `0.0` | Local sprinkler head Z in metres. |
| `floory` | `0.0` | Local floor-contact plane height in metres. |
| `speed` | `4.1` | Mean water exit speed in m/s. |
| `spread` | `57.0` | Maximum cone angle in degrees measured downward from vertical. |
| `shutter` | `0.013` | Water streak duration in seconds. |
| `wetlife` | `0.8` | Wet-contact signal lifetime in seconds. |

Physical rates, speeds, spread, shutter, and wet life use nonnegative ranges; spatial offsets have bounded symmetric/local ranges as appropriate.

## Geometry contract

The streams are geometric lookdev signals only:

- water: two-point tapered curve segments with `id`, `width`, `Alpha`, `Cd`, `age`, and `pscale` point attributes;
- splash: short ballistic curve arcs using the same attribute contract;
- wet: floor-contact points at `floory + 0.001` with expanding `pscale` and fading `Alpha`.

There is no claim of matched water shaders, Arnold AOVs, final collision, or final camera fit in this version.

## Validation result

Fresh hython reload of `Film304_SC067_Sprinkler_v001.hiplc` passed all checks:

- frame 131: all three streams empty;
- frame 151: water 144 points / 72 curve prims, splash 14 points / 7 curve prims, wet 41 contact points;
- frame 171: water 144 points / 72 curve prims, splash 10 points / 5 curve prims, wet 106 contact points;
- 151 versus 171 signatures distinct for each stream;
- frame 151 identical after scrubbing through 171 and returning;
- no point more than `1e-5` below `floory`;
- no Python SOP or output-null errors.

## Required before publishing

Before this can be published or composited, it still requires:

1. canonical set fit and alignment against the actual Scene 67 set;
2. a verified camera cache or camera match for `|persp1|persp1Shape` / the final selected render camera;
3. collision geometry or a collision cache for the real ground/set surfaces;
4. translucent-water material/lookdev and render-pass integration;
5. production review of motion, scale, density, and contact placement against the plate.

## Rebuild / validate

The default build is non-destructive: if `Film304_SC067_Sprinkler_v001.hiplc` already exists, it exits with code 2 and refuses to overwrite it. This is intentional so rerunning the builder cannot clobber artist edits made in the native HIP. Use `--replace` only when deliberately regenerating the disposable generated v001 artifact.

```bash
"C:/Program Files/Side Effects Software/Houdini 22.0.368/bin/hython.exe" \
  "X:/Farm_Staging/converged/fx/shot67_sprinkler/build_sprinkler.py"

# Explicit regeneration only:
"C:/Program Files/Side Effects Software/Houdini 22.0.368/bin/hython.exe" \
  "X:/Farm_Staging/converged/fx/shot67_sprinkler/build_sprinkler.py" --replace

"C:/Program Files/Side Effects Software/Houdini 22.0.368/bin/hython.exe" \
  "X:/Farm_Staging/converged/fx/shot67_sprinkler/validate_sprinkler.py" \
  "X:/Farm_Staging/converged/fx/shot67_sprinkler/Film304_SC067_Sprinkler_v001.hiplc"

python "X:/Farm_Staging/converged/fx/shot67_sprinkler/render_preview.py"
```
