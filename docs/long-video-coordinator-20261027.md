# Bounded long-video coordinator — October 27

Status: **synthetic component/runtime proofs and generated-video actual operation verified**. The [completed M3 result](../reports/long-video-operational-20261027/summary.md) ran the frozen real CLIP/Moment-DETR path once on a generated300-second source. It does not establish natural-video quality. Astra independently reconstructed the saved features/index/mapping/decisions and cost arithmetic. The description below distinguishes synthetic component proofs from that later actual execution.
## Interface and fixed recipe

The pure standard-library module `src/clarify_video/long_video.py` exposes `plan`, `transition` and `replay`; `scripts/long_video.py` provides the JSON process interface. It accepts only exact target-free source/query/checkpoint identities, duration, method, call budget and, for coarse selection, a separately bound relevance record. It never receives annotations, future replies, media paths or encoder weights.

The initial scope is `150 < duration <= 300` seconds. Windows are at most 150 seconds with a 120-second stride, stopping at the first window that reaches the source end. A 300-second source yields `[0,150]`, `[120,270]`, `[240,300]`. A 270-second source has only the first two. Budget ranges from one to the number of windows.

`uniform` chooses evenly spaced window indices (middle index for one call; first/last for two). `coarse` orders one finite relevance value per window, descending, with chronological ties. The coarse record binds source/video/query/encoder identities and the fixed recipe; relevance is not a correctness probability. In the verified fixtures those values are supplied synthetic numbers, not encoder outputs.

Each selected request is hashed against the entire planning input. Claims follow the frozen order. A response must match its outstanding window/request hash and contain one to ten valid window-local candidates with descending scores. Mapping adds the window offset once. Across windows, order is frozen window priority followed by within-window rank; raw scores do not cross that boundary. Only exactly equal global intervals merge, retaining every origin and score. Merely overlapping intervals stay distinct.

All planned requests must complete before a result is shown. One later categorical reply filters the global candidate list relative to the immutable shown interval; unsure retains it and empty support is unresolved. **This slice performs no new retrieval after the reply.** Feedback-triggered additional search is deferred, not claimed complete.

## Coverage, failure and replay

State separates planned, attempted and completed regions, their union and the unsearched complement. Union seconds and summed overlapping window-seconds differ. A failed or cancelled claim consumes its recorded slot; the batch becomes terminal, retains unattempted dispositions and cannot retry through another legal transition. Partial candidates are diagnostics, not a completed selected result.

Replay reconstructs the plan, request identities, event chain, mapping, origins, coverage and final state. It runs with NumPy/SciPy/Torch/TensorFlow/psutil/Requests absent. This is deterministic recorded-decision replay, not actual inference, physical-resource enforcement, unsigned-history authentication or model/accuracy reproduction. Preserve original JSON bytes for typed-number hashes.

## Recorded global-feature scoring

The separate `long_video_index.score` / `scripts/score_long_video_index.py` path accepts an exact target-free feature record. It requires one projected 512-dimensional global image embedding on every global time `0,2,...<duration` and a single global query embedding. It normalizes finite nonzero vectors and computes the arithmetic mean of frame/text cosines within each half-open window. It reports individual cosines, window counts and a canonical feature-record hash beside the planner-compatible index; the future execution manifest must bind the original feature artifact and this full provenance envelope, not just copy the scores.

Three [process checks](../reports/long-video-coordinator-20261027/index-QA.json) pass in the empty environment. Fabricated orthogonal/opposite vectors independently yield frame cosines `60×1,60×0,30×(-1)` and means `0.8,-0.2,-1` with counts75/75/30; the real coordinator then selects windows0/1. Reversing the query vector reverses those means. Shifted/missing grids, zero norms, wrong dimensions, privileged fields and token/global representation confusion are refused. These are synthetic features, not an actual encoder run.

Source inspection established that the pinned `clip/model.py` exposes global projected text as `encode_text(tokens)['pooler_output']`; the localizer's `ClipFeatureExtractor.encode_text` instead retains token hidden states. They must not be interchanged. The pinned tokenizer also uses `max_valid_length=32`, truncating BPE content to30tokens even with context length77. A future real encoder protocol must freeze that behavior and record effective token identities, preprocessing, frame-time extraction and weight/source hashes. It must not describe localizer token rows as global embeddings. Mean cosine has variable-window-length/event-dilution limits and is not calibrated confidence or a tuned winning aggregation.

## Physical window preparation

`scripts/prepare_long_video_media.py` accepts an event-free replay-valid plan plus the exact MP4 source under project outputs. It validates the original SHA, zero-based video-stream extent, bounded dimensions/bytes and CFR30-representable window lengths before creating output. It binds the exact plan bytes and original/derivative bytes. The separate derivative recipe is one-thread CFR30 H.264 medium CRF18, with PTS reset to zero. This is disclosed re-encoding, not lossless equivalence.

Every selected window starts with a recorded not-attempted disposition. Encoding/probing/hashing share one deadline of at most 90 seconds; a subprocess timeout kills and waits for that subprocess. The final manifest preserves failed/unattempted entries and actual elapsed preparation time. Prepared clips do **not** complete coordinator requests or become searched regions. This utility does not provide the model supervisor's RSS enforcement or a scientific execution activation.

The real ffmpeg fixture generates a 300-second, 2-fps, 320×180 source with a half-open bright marker at global `[149,151)`. The selected `[120,270]` and `[240,300]` clips decode to exactly 4,500 and 1,800 frames at 30 fps. Every presentation timestamp is checked. Independent pixel decodes at local 28.5/29.5/31.1/31.5 seconds produce dark/bright/dark/dark, testing the global-to-local transition. Negative B-frame decode timestamps are not treated as presentation errors.

## Repeat the proofs

From the video project directory, use fresh output names:

```sh
python3.12 -B tests/e2e_long_video.py --output outputs/long-video-QA-NEW
python3.12 -B tests/e2e_long_video_media.py --output outputs/long-video-media-QA-NEW
python3.12 -B tests/e2e_long_video_index.py --output outputs/long-video-index-QA-NEW
```

The coordinator/index suites need only standard-library Python; the media suite additionally needs ffmpeg/ffprobe with libx264. [Coordinator receipt](../reports/long-video-coordinator-20261027/receipt.json) and [media receipt](../reports/long-video-coordinator-20261027/media-QA.json) retain passing checks and source hashes. RED attempts and the ambiguous duplicate-plan failure remain under ignored outputs. No natural media, participant answers, model call, quality scoring or new fit was involved.

## Next ready work

The [generated operational run](../reports/long-video-operational-20261027/summary.md) is complete with consumed activation and no live owned identities. Source-bound component proofs remain five coordinator, three index, four window-media, four frames, three model-helper and eight runtime groups; all62required regressions pass. Keep150-second/75-frame model/session limits and the frozen operational protocol unchanged. The [offline viewer/replay](long-video-replay.md) is process-verified; [current rendered browser acceptance](../reports/portfolio-browser-20261027/summary.md) now passes, with seven screenshots inspected and all recorded processes ended. The [conditional natural-study proposal](long-video-natural-study-proposal-20261027.md) uses the selected Ego4D route but requires actual human agreement review/permitted access and a separately frozen finite stage. Natural-video quality and additional post-reply inference remain unestablished.
