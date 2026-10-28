# M4 harness real-model smoke runs, October 27, 2026

**Outcome:** the real path works end to end, and **its own feasibility check fails under the 540p prefix setting.** This is engineering evidence on generated media, not Ego4D data and not a quality measurement. The user reported the laptop free. The run used a fresh workspace with a single-use activation, a 600 s gross cap, and one newly generated 1920×1080, 30 fps, 320 s clip with a 1.5 s start offset (594 MB). It ran 00:57:24–01:00:13 UTC. The consumed generated-video family was not touched.

## What worked

- Prefix: exactly 9000 frames at 960×540.
- CLIP coarse stage: 150 frames plus 1 text forward with the pinned checkpoint (`40d36571…`); 11 encoder forwards confirmed.
- Window media: three windows prepared.
- Moment-DETR: three calls, each returning 10 candidates, no cache hits, 2 torch threads.
- All stages ended clean and unforced. Peak sampled RSS was 1.67 GB against the 3 GB cap. Ledger charge: 168.7 s.

| Stage | Wall s | Peak RSS MB |
| --- | ---: | ---: |
| prefix (540p, x264 medium) | 58.6 | 786 |
| coarse (CLIP) | 11.2 | 1,483 |
| window media (frozen script) | 81.2 | 167 |
| retrieve ×3 (Moment-DETR) | 6.9 / 6.5 / 4.3 | ~1,670 |

## Why it is not feasible as configured

- Window media took 81.2 s: **68%** of its 120 s stage ceiling, over the 60% scout rule, and close to the frozen script's hard 90 s limit.
- Projected cohort time: 169 s × 90 remaining × 1.5 ≈ **6.3 h**, over the user's 4 h maximum.

The earlier feasibility check used 2 fps synthetic footage, whose duplicated frames compress trivially. Real 30 fps content does not. [Costs](costs.json), [ending](ending.json), [per-source summary](sources-summary.json).

## Proposed change, for review before any freeze

Both models resize every frame to 224 px: the coarse CLIP recipe, and Moment-DETR's `run_on_video/run.py:18` (`size=224, centercrop=True`). A 540p prefix therefore spends encoding time on detail the models never see. The proposal is to change the prefix short side 540 → 256 (the smallest size at or above 224) and the prefix encoder preset medium → veryfast at CRF 18. All three policies share this; frozen scripts are unchanged. A second short smoke run confirms the effect before any freeze.

## Second and third runs, after Amendment A (288 px, `veryfast`)

[Amendment A](../../docs/nlq-execution-harness-design-20261027.md) fixed its pass criteria before the second run:
1. window media ≤ 72 s;
2. every stage ≤ 60% of its ceiling;
3. projection ≤ 4 h.

The source was a generated 1920×1080, 30 fps, **1200 s** clip (the longest Ego4D canonical length) with a 1.5 s start offset, 2.2 GB. Each run used a fresh workspace with a single-use activation and a 600 s cap.

| Run | Prefix s / MB | Coarse s | Media s | Retrieve s | Projection | Max stage fraction | Criteria |
| --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| 2 (01:05:54 UTC) | 14.5 / **2,405** | 6.6 | 23.9 | 4.8 / 4.4 / 3.5 | 2.23 h | 19.9% | all pass |
| 3 (01:10:01 UTC) | 13.1 / **91** | 6.3 | 23.9 | 4.5 / 4.4 / 3.6 | 2.13 h | 19.9% | all pass |

Run 2 exposed a **memory bug that was not a criterion**: the prefix stage peaked at 2.4 GB against the 3 GB cap. Measured directly, ffmpeg itself peaked at 58 MB. The cause was the harness hashing the clip with a whole-file read. Real full-resolution clips could have hit the cap and been recorded as misses. The harness now streams SHA256 (identical digests), which is a bug fix, not parameter tuning, and run 3 confirmed 91 MB.

In every run the real CLIP and Moment-DETR path completed: 150 frames plus the text forward, then three localizer calls with 10 candidates each, with all stages ending clean. Evidence: [run 2](smoke2/), [run 3](smoke3/). Generated media only; the projection still depends on the real eligible count and real footage, which the quality-blind scout measures.
