# M4 execution harness: design for review, October 27, 2026

Status: **reviewed (approve with changes); revisions below are binding. Implemented and synthetic-verified October 27** ([report](../reports/nlq-harness-20261027/summary.md)); no real model or Ego4D data used. It connects the [access-independent study path](nlq-study-path.md) to the existing model stages, so that on access day the work is freeze → scout → run → score. It does not change the [reviewed proposal](long-video-natural-study-proposal-20261027.md), the coordinator, or any of the 42 sources bound by the generated operational stage. Existing stage functions are imported, never edited.

## Problem

Today `nlq_study plan` and `lock` take operator-written JSON: media hashes, coarse relevance and per-window candidates. The harness produces those inputs from real stage executions, with bound provenance and measured cost. The independent review asked for media hashes, prediction provenance and physical cost to be bound rather than supplied by hand.

## Findings from the existing code that shape the design

1. **A query token limit.** The CLIP text path refuses queries over 30 BPE content tokens (`long_video_model._live_features`). Screening checks only 500 characters, so an eligible query could fail at execution. **Proposal:** add a screening disposition `query_over_token_limit`, computed with the vendored CLIP tokenizer (pure Python plus `ftfy`/`regex`, no PyTorch) before the freeze. This is a property of the text, not of outcomes. `prepare` then runs under the model environment's interpreter.
2. **Window preparation needs an exact 300 s CFR30 source.** `prepare_long_video_media` rejects any source whose duration differs from the plan by more than 1e-6. Ego4D canonical clips average about 8 minutes. **Proposal:** a new `prefix` stage writes one deterministic derivative per source: the first 300 s, re-encoded at 30 fps CFR (H.264, fixed settings and recorded binary hashes). It is the same kind of disclosed normalization as the earlier fitting-media stage. Its output hash becomes the `video_sha256` that every later stage binds.
3. **The coarse frame recipe already trims at frame 9000** (300 s at 30 fps) and works from the prefix derivative unchanged.

## Stages per source

All stages run in a fresh, supervised process: 2 numerical threads, owned process-tree sampling, a per-stage ceiling, and no network.

| Stage | Input | Output | Maps to the study as |
| --- | --- | --- | --- |
| `verify` | downloaded clip path + frozen `clip_uid` | clip SHA256, probed duration and frame rate | acquisition failure if absent; `decoded_duration_short` if under 300 s |
| `prefix` | verified clip | exact 300 s CFR30 derivative + hash | decode failure on error |
| `coarse` | prefix + frozen query | 150 projected CLIP image features, 1 text feature, recorded vectors | coarse-two `failed`; the other policies proceed |
| `index` (pure) | recorded features | `long_video_index.score` relevance per window | coarse relevance in `plan` input |
| `window-media` | prefix + one planned window | exact window derivative + hash | window `failed` |
| `retrieve` | window derivative + query | Moment-DETR candidates (≤ 10) + request/checkpoint hashes | window `complete`/`failed` in `lock` input |

`plan` and `lock` remain the existing `nlq_study` commands. The harness only writes their inputs, adding a provenance sidecar (feature, request, checkpoint and derivative hashes per row) that `lock` verifies.

## Ordering and locks

Window selection depends only on coarse relevance, so it is locked **per source** before that source's windows run. A per-source plan record (selected windows for all three policies) is hashed and written before any `window-media` or `retrieve` stage for that source. At the end, the batch `nlq_study plan` is regenerated from the same inputs and must equal the per-source records byte for byte. One physical result per window feeds every policy that selected it, and the union of windows is computed once.

## Quality-blind cost scout

- **Sources:** the first three eligible sources in frozen order. They are not discarded afterwards; their records are reused by the main run.
- **Measured:** wall-clock, CPU and sampled peak RSS per stage, frames decoded, encoder and localizer forwards.
- **Blindness:** the scorer input is never opened during the scout.
- **Activation:** its own single-use activation, with a gross cap of 15 minutes.
- **Feasibility rule** (fixed before the scout): projected full-cohort time = mean per-source time × eligible count × 1.5 safety factor. If that exceeds the main-run cap the user is willing to grant, or any scout source fails for a non-data reason, stop at feasibility. Do not drop the exhaustive reference or shrink the cohort.

## Cost accounting

- **Physical:** the measured stage times, as executed with sharing.
- **Logical per policy:** reconstructed from the per-stage measurements.
  - Coarse-two is charged verify + prefix + coarse + its windows.
  - Uniform-two and exhaustive-three are charged verify + prefix + their windows.
  - Shared verify + prefix are also reported once as common preparation.
  - Failed and attempted work is charged. This extends the frame-count cost already in `score`.

## Failure and stop semantics

- **No retries.** A stage failure is that row's recorded result.
- **Gross cap or deadline:** stop, and leave the remaining stages and sources `unattempted`. Scoring then reports bounds (already implemented).
- **Environment failures:** a stage failing because of the harness or the environment (missing binary, checksum drift), not the data, stops the run as a whole. It is not recorded as a model miss.

## Testing before any real execution

1. A process E2E with synthetic stage backends (the existing `mode='synthetic'` helpers) over a public-schema fixture plus generated media, covering:
   - every failure mapping and the per-source plan-before-predictions order;
   - batch-plan equality and cap/stop behavior;
   - provenance binding and refusal of edited records;
   - scout blindness.
2. One short real-model smoke on the existing generated 300 s source as a single "source". This needs its own small activation and current laptop availability.
3. The 62 regressions and the study-path E2E.

## Questions for review

1. Is the 30-token disposition acceptable as a pre-freeze screening rule, or should over-length queries be tokenizer-truncated, as the frozen recipe forbids today?
2. Is the CFR30 300 s prefix re-encode an acceptable common normalization, given that all three policies share it?
3. Is the scout's 1.5× feasibility factor and "non-data failure stops" rule sound?

## Binding revisions after independent review (October 27)

The review approved the design with changes. These revisions override the sections above where they differ.

1. **Token rule (Q1): a disposition, frozen now.**
   - A chosen query over 30 CLIP BPE content tokens gets `query_over_token_limit`. There is no fallback query and no truncation.
   - `simple_tokenizer.py` is loaded by file path, so PyTorch is never imported. The hashes of the tokenizer, the BPE vocabulary, `ftfy` and `regex` are bound in the freeze.
   - `schema-report` adds an aggregate over-limit count.
   - This conditions the sample on query length, which is disclosed. It also removes a silent mismatch: the localizer truncates long queries while the coarse path refuses them.
2. **Prefix (Q2): fixed recipe and size.**
   - The prefix uses the coarse recipe `fps=30:start_time=0:round=near,trim=end_frame=9000,setpts=N/(30*TB)`, plus a fixed downscale to a 540 px short side. That matches Ego4D's documented 540ss rendition and keeps every derivative within the existing 200 MB and 1920×1080 limits.
   - Verification: exactly 9000 frames, timestamps within 1e-6, start time 0.
   - Recorded: the source start time, frame rate, rotation and encoder binary hashes.
   - The fit within the 90 s window-media cap is proven on a synthetic 1080p, longer-than-300 s, nonzero-start source before any real run.
3. **Window media is one call on the exhaustive trace.** `prepare_long_video_media` prepares every request in one coordinator trace under one cap, and exhaustive-three makes the physical set {0,1,2}.
   - The harness makes that single call.
   - If it fails, every window of the source is `failed`. A window it leaves `not_attempted` after an earlier failure is `failed`, never retried.
   - Per-window media time is apportioned by window-seconds and labelled reconstructed.
4. **Budget fixed before the scout (Q3).**
   - The user sets the maximum main-run budget before the scout runs. The scout cannot raise it.
   - Feasibility uses the **maximum** per-source scout time × remaining sources × 1.5.
   - Scout and main run share identical per-stage ceilings. Any scout timeout, or any scout stage above 60% of its ceiling, closes at feasibility.
   - Scout stages that started are never redone. Scout sources never attempted may run under the main activation, as fixed here in advance.
5. **Failure classes are mechanical.**
   - Only a failed **pre-stage environment probe** (binaries, checkpoint hashes, free disk, interpreter pins) stops the run and leaves rows `unattempted`.
   - Any stage that started and fails is `failed` for that row, with a cause label but no exclusion.
6. **Workers cannot reach the targets.** An audit hook, extending the pattern at `run_long_video.py:275-286`, denies opening the annotation file, `scorer-input.json` and the Ego4D download metadata directory. Scout and run candidates are not printed before the lock.
7. **Cost items added:**
   - model initialization;
   - controller and cleanup overhead;
   - the pure index and plan stages;
   - acquisition and storage (bytes and download time), reported separately from method cost.
8. **Frozen behaviours:**
   - Empty localizer output fails the stage (`studio_session.py:37`).
   - Candidates beyond ten are truncated (`studio_model.py:143`).
   - Every run uses a fresh feature cache, so there are no cache hits.
9. **Reuse boundary.** `run_long_video.py` is not reused (it hard-codes the generated source). The harness reuses `scoped_supervision.run_stage`, the compute mutex, the 3 GB sampled cap and the 2-thread limits; ffmpeg runs with `-threads 1`.
10. **Smoke run and disk.** The real-model smoke run uses a new workspace and a newly generated long, high-resolution source; it never touches the consumed generated-video family. A disk-reserve check is sized to the eligible clips; full-resolution clips may total tens of GB.

**User decision (October 27): the main-run maximum is 4 hours** of laptop time, fixed before any scout. If the scout projects beyond it, the study closes at feasibility; the cohort is not shrunk and the cap is not raised.

## Amendment A — prefix size and preset (October 27, before any freeze or Ego4D data)

This replaces revision 2's **540 px short side and x264 `medium`** with a **288 px short side and x264 `veryfast`**, keeping CRF 18 and `yuv420p`. The independent review approved it with changes.

**Evidence:** the first real-model smoke run on a generated 1080p30 clip ([report](../reports/nlq-harness-smoke-20261027/summary.md); `costs.json` SHA256 `1ddaf3270e3fcdf9876d6afeb11597713c5849e898b44aedaf75c9a1ee7ef5cc`):
- window media took 81.2 s, 68% of its ceiling;
- the cohort projection was about 6.3 h, over the user's 4 h maximum.

**Why it is safe for the models:** both resize the short side to 224 and centre-crop a 224 square, in the coarse recipe and in Moment-DETR's `data_utils.py:125-159`. The field of view is unchanged at any prefix size.

**Why 288 rather than 256:** 288 gives exact even widths for 16:9 (512) and 4:3 (384) sources, where 256 rounds 16:9 to 456 (about 0.2% stretch). It costs 1.27× the pixels of 256, and still only 28% of 540.

**Disclosed effects:**
- 4:2:0 chroma at 288 is 144 px, below the 224 input.
- Windows are re-encoded once more by the frozen script (a third generation).
- The earlier "matches Ego4D 540ss" rationale no longer applies.

**No Ego4D data, annotations or outcomes had been seen.** Frozen scripts are unchanged.

**Pass criteria for the second smoke run, fixed before it runs.** The source is a generated 1920×1080, 30 fps, 1200 s clip (the longest Ego4D canonical clip length) with a nonzero start. It passes only if all three hold:
1. window media takes ≤ 72 s;
2. every stage stays ≤ 60% of its ceiling;
3. the scout-style projection is ≤ 4 h.

If any criterion fails, there is no further tuning loop. The options are then closing M4 at feasibility, or a disclosed acquisition change made before the scout (Ego4D's downscaled rendition), decided with review.
