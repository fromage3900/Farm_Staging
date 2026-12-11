# Film304 — High-Value VFX & Compositing Plan

Written 2026-12-10, after pipeline verification day. Ground rules derived from
what actually happened today: the renders are good, the contour ink is canon,
the noise floor is render-side, and half of "looking cheap" was contamination
from the wrong aesthetic family. This plan is ordered by **screen value per
unit effort** — the top items make the film; the bottom items only happen if
the top ones are done.

---

## 0. The negative space — what we deliberately REMOVE

Already done today, kept permanent:

- **Melodia VJ effects are off the film chain** — Starglints, Astralstars,
  cosmic dust, heart-shaped bokeh. They read as screensaver, not cinema.
- **Papergrain additive noise off** while renders are noisy — re-evaluate
  after clean renders land (it may earn its way back as texture).
- **Auto-EV neutralized** — dark plates no longer get nuked. Manual EV only,
  recorded per-shot in provenance.

This is half the battle and it's already won. Everything below is additive.

---

## 1. Tier 1 — the five that make the film (modulation-only, no new pixels)

These need NO new render data and NO new shader passes — they drive existing
parameters deterministically per frame. All are implemented or implementable
in `film304_batch.effects_for_frame` today.

### 1.1 Motivated light flicker — office buzz-lamp
**Shots: 12, 13, 17 (reveal + coffee), all fluorescent-lit interiors.**
Small exposure modulation (±0.05 EV) at fluorescent-unstable frequencies.
The office stops being a render and starts being a place. This is the single
cheapest cinematic win in the entire plan — light that breathes is life.
*Implemented in batch module — live.*

### 1.2 Spider-eye throb
**Shots: 12 (reveal), 21, 38, 48, 55 (macros).**
Bloom intensity rides a slow pulse (period ~1.5s). Because the eyes are the
brightest speculars in frame, bloom-thresholded glow concentrates exactly on
them — the eyes literally breathe. No masks needed; luminance does the
targeting. *Implemented — live for 38/48/55.*

### 1.3 Print-film contrast + halation discipline
**All shots, always-on.**
The film_grade_stack already has the machinery: contrast ~1.06-1.12, bloom
threshold high enough that ONLY practicals (lamps, window, eyes) bloom, never
skin or walls. Halation stays near zero — it's the parameter most prone to
cheapening. This is a tuning pass, not a build. One evening of looking.

### 1.4 Unifying fine grain — the noise-laundering move
**All shots, always-on.**
The honest answer to render noise you can't remove: drown it in deliberate,
finer, uniform grain. Render speckle is luminance-proportional and blotchy;
film grain at 2-4% with fine structure makes the eye read ALL noise as
texture. `Filmgrain` parameter exists — currently 0. This is the professional
solution to the AA2 problem while final renders are pending, and it costs
nothing. Test at 0.02, 0.035, 0.05 — pick by eye, not by number.

### 1.5 Ink-integrity guard
**All shots.**
The contour lines are the film's spine. After upscale and grain, they must
stay crisp and stable. The bilateral denoise pass (built today) already
preserves them by edge-awareness. Remaining work: verify line stability
across motion frames (no crawling), and keep every downstream effect
ink-aware. A verification item, not a build.

---

## 2. Tier 2 — the depth and separation tier (uses data already in the EXRs)

The renders already embed Z depth, normals, and cryptomatte. These effects
use them. Each is a contained GLSL pass or parameter path.

### 2.1 Depth-haze room tone
**All interior shots, subtle.**
Z-driven atmospheric falloff: distant surfaces cool and lift slightly toward
the room's ambient tone. Flat toon interiors gain dimension immediately.
Cost: one GLSL pass in grade chain reading `in_depth` (already routed).
Keep it subtle — 5-10% depth-dependent lift at the far wall, no more.

### 2.2 Crypto-masked subject separation
**Spider shots especially: 12, 21, 38, 48, 55.**
Cryptomatte isolate the spider: slight warm-forward shift and micro-contrast
on the character, slight cool-and-sink on the background. The eye finds the
subject without knowing why. This is the single biggest "expensive film"
trick available to us — and the matte data is already embedded in every frame.
Cost: crypto pick pass + localized grade, one contained network.

### 2.3 Focal separation (depth DoF, restrained)
**Macro shots 38/48/55 primarily.**
`Dofactive` exists, `Dofuseaov` true, depth is embedded. Macro spider shots
with the focal plane on the eyes and the office melting softly behind —
restrained, never bokeh-bomb. Max blur stays low (3-6px at 1080p). Do NOT
use on wide shots or chase shots — toon reads best deep-focus unless intimate.

### 2.4 Impact glints
**Shot 26 (crash/smash), any contact frame.**
Frame-triggered bloom spike: on exact impact frames (hand-authored list per
shot), bloomintensity spikes for 2-3 frames with fast decay. Already
expressible in the modulation layer — just needs the frame list from the edit.

---

## 3. Tier 3 — shot-specific hero moments (build only if Tier 1-2 landed)

### 3.1 Coffee steam — shots 13/17
Luminance-keyed steam region enhancement + subtle refract wobble. The pour
is a hero moment in the boards; steam is what sells hot coffee. Moderate
build: masked noise-warp pass. Only worth it because these are hero shots.

### 3.2 Hatch texture in macro shadows — shots 38/48/55
Cross-hatch overlay keyed to shadow luminance, matching the film's canon
hatch language. Gives the macro spider shots print-illustration richness.
Careful: must not fight the Arnold-rendered ink — hatch lives in mid-shadows
only, modulated low.

### 3.3 Frosted-glass interior-ink suppression — shots 41/43/47
Crypto-matted interior contour suppression through glass. NOT a build until
the Arnold-side test frame answers how contour actually interacts with the
glass — flagged risk since yesterday, still unresolved.

### 3.4 Ceiling-stalk halo control — shot 54
Dark subject against white ceiling is the inverse exposure problem of shot
12. Conservative bloom, anti-halo discipline. A tuning recipe, not a build.

---

## 4. Explicit non-goals

- **No starfields, sparkles, heartbloom, velvet sheen** — wrong galaxy.
- **No heavy film-grain emulation suites** — fine grain only, 2-4%.
- **No aggressive DoF** — toon is a deep-focus medium except in macro.
- **No chromatic aberration / lens-dirt clichés** — the film's texture comes
  from ink and grain, not lens cosplay.
- **No re-rendering for comp fixable problems** — separation, depth, flicker,
  eye throb are all comp-side by design; the render farm's time is for noise
  and coverage, not relighting.

---

## 5. Execution order against the deadline

1. **Batch infrastructure** — done today: manifest registry, export hook,
   batch driver, deterministic effects layer. Verified compile-clean.
2. **Re-render at proper AA / denoise imager** — in progress, render lane.
   This is the critical path; everything else is ready to receive it.
3. **Tier 1 tuning pass on scene65 + scene38** — grain level, bloom threshold,
   flicker amplitude — one focused session, looking at real frames.
4. **First batch export proof** — full sequences through the batch driver,
   verified zero-drop, effects baked, provenance in every frame record.
5. **Tier 2 builds in order: depth-haze, crypto separation, DoF macro** —
   each is a contained pass, each independently shippable.
6. **Tier 3 only for hero shots that survive the cut.**

The measure of done: a viewer who doesn't know the pipeline should read
"animated film," not "render." Everything in Tier 1 serves that sentence.
