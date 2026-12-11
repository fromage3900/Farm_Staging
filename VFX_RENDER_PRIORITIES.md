# Film 304 — Highest-VFX Scenes: Render Priority Document
**Compiled 2026-12-10 — for TODAY's render queue.**
Pipeline: **Maya 2027 / Arnold 7.5.2.0 + aiToon, contour filter baked at render** (verified working in smoke frames). Post/finishing: TouchDesigner.
Shot enumeration: boards SB_OfficeSpider (shots 1–73) per `OFFICE_SPIDER_SHOT_PLAN.md` — beats and art-direction values only; the UE-material implementation details in that doc do not apply to this pipeline.

Farm reality today: CPU Arnold verified (960×540 smoke, ACEScg, contour width 1.65). GPU path broken (zero-byte). Renders are beauty RGBA only — AOV contract (Z/N/crypto) pending integrator action.

---

## P0 — money shots (the film's look promise; if these fail nothing else matters)

| Shot | Beat | VFX specification |
|---|---|---|
| **12** | spider reveal — **MONEY SHOT** | Spider in darkness, rim **0.85** carrying the silhouette read; spider-eye **throb** (slow menace pulse); buzz-lamp flicker as motivated light source. Dark-corner exposure floor is critical — verify blacks don't crush the rim read. |
| **38** | spider macro — **SECOND MONEY SHOT** | Gloss body + **diagonal hatch** + eyes at **2.0** intensity. Grazing key. This is the image the film gets judged by. Batch 55/48-ECU with it (same setup). |

## P1 — spider VFX coverage

| Shot | Beat | VFX specification |
|---|---|---|
| **21** | floor corner zoom → spider ECU | cute-eyes beat — eye throb tuned DOWN (blink-curious, not menace). Floor/VCT macro. |
| **26** | crash/clank/smash struggle | **impact glints on exact impact frames** — needs the edit's impact-frame list before render/post timing. |
| **35** | floor chase ×4 | top-down track; fast motion — verify contour holds at speed (aiToon contour is stable per-frame; the risk is temporal flicker of thin lines in motion — watch it in the first moving batch). |
| **48** | donut entry + wall spider + ECU | wall spider small with low throb; ECU reuses 38 setup. |
| **54** | ceiling corner stalk | rim against WHITE ceiling — inverse of shot 12: bright-bg halo/bloom control. Conservative bloom in post. |

## P1 — frosted glass run

| Shot | Beat | VFX specification |
|---|---|---|
| **41** | door + coworker ×3 + click | frosted-glass door, coworker behind. Arnold aiToon transparency cost is real — expect these to be the slowest frames in the film per-minute; budget accordingly. |
| **43** | coworker exits CLICK | same glass. |
| **47** | door SLAM + entry | same glass + camera impulse. |

## P2 — Act IV/V VFX peaks

| Shot | Beat | VFX specification |
|---|---|---|
| **56/63** | rage ECU fire eyes | eyes pushed to hot intensity (spec: 3.0-class emissive + heavy flicker) + glow. |
| **62** | spider leap + speed lines | speed-line treatment behind the leap — post/stylized card, not simulation. |
| **61** | slow-mo slice | **frame-rate decision needed BEFORE render**: overcrank the render or ramp in post. Owner call. |
| **67** | sprinkler chaos | biggest FX shot in the film: water streaks + wet-floor read. Arnold water/spray approach undecided — do not queue until decided. |
| **69** | chaos wide fire | fire glow treatment. |
| **72** | spider ON BACK zoom — **button of the film** | contact gag; performance-critical more than technical. |

## P3 — coffee-pour hero moments

| Shot | Beat | VFX specification |
|---|---|---|
| **13** | pour + TING | lamp flicker hero moment (amber buzz ~11Hz-class irregular), steam enhancement in TD post (heat-shimmer wobble — zero Arnold cost). |
| **17** | angry pour, harder key | same rig. |

---

## Cross-cutting requirements

1. **AOV contract** (`X:\Farm_Staging\AOV_CONTRACT_PROMPT.md`): Z + N + crypto_object in the same EXR, ~1–3% cost — required for TD post (depth DoF, rim masks, object isolation).
2. **Rig binds are the critical path** — everything is conditional on bodies.
3. **Impact glints (26) need the edit's impact-frame list** — TD modulation is frame-deterministic.
4. **CPU-only today** at ~8.9 min/frame marginal: realistic scope is P0 + selective P1. GPU fix or overnight batching for the rest.

## Dependency order for today

1. **Shot 12 frame** — proves the dark-corner rim + eye read.
2. **Shot 38 frame** — proves the macro gloss/hatch/eyes look.
3. Pass → batch P1 spider coverage; frosted-glass shots when the glass frames' cost is accepted.
