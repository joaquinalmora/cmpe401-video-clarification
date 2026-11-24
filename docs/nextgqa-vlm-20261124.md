# Zero-shot video-language models on NExT-GQA — protocol (November 24, 2026, before any model run)

Independent review: approved with changes, all applied below.

## Question

The [grounding-head study](../reports/nextgqa-grounding-20261121/README.md) found that frozen CLIP ViT-B/32 frame features carry no usable grounding signal: on 200 test questions, adding frames to a text-and-time head changed mean IoU by +0.008 (95% CI −0.024 to +0.039). Do modern video-language models, used without NExT-GQA grounding labels, localize the evidence better than our best learned head (which is mostly a learned temporal prior), and better than a fixed guess?

## Models (fixed now, both Apache-2.0 and ungated on Hugging Face)

| Arm | Repository | Why |
| --- | --- | --- |
| General | `Qwen/Qwen2.5-VL-7B-Instruct` | Widely used open video-language model with time-aligned video input |
| Grounding-trained | `Boshenxx/Time-R1-7B` | Qwen2.5-VL-7B fine-tuned for temporal grounding on Charades-STA, ActivityNet and its own data, without NExT-GQA grounding labels |

Both repositories were confirmed on Hugging Face on November 24 as Apache-2.0 and not gated. The models run on Kaggle's free 2×T4 with SDPA attention and are not fine-tuned. Each run records the exact model revision (commit hash) it downloaded.

**Training-data caveat.** Neither model was trained on NExT-GQA's grounding labels, but their general training data may include NExT-QA or VidOR videos and questions. Results are reported as "without NExT-GQA grounding labels", not as a clean zero-shot claim.

**Precision.** The T4 has no native bfloat16, and Qwen2.5-VL has reported float16 overflow problems. A smoke run on three development videos, including the longest, fixes the precision before the full development run: float16 if no reply is empty or non-finite, otherwise the vision tower in float32. The choice and its smoke results are committed before the full development run.

**Smoke result (November 24).** At 392×280 pixels and up to 128 frames (about 9,000 visual tokens), both models ran out of GPU memory on the 90 s and 38 s smoke videos; the 20 s video returned valid JSON from both in float16. The frame size was reduced to 224×168 (about 3,100 visual tokens) before any full development run, keeping the 128-frame cap, and PyTorch's expandable memory segments were enabled. A second smoke run at 224×168 completed all three videos for both models in float16 with valid JSON and no empty or non-finite replies, so **float16 is kept**. Every predicted span started at 0 s, so both prompts now state the decoded video length ("The video is N seconds long"), an input rather than a label, and the kernel records the time step the processor passes to the model. Time-R1 ran about ten times slower than Qwen2.5-VL with similar replies, so generation now forces the key-value cache on, which does not change greedy outputs. These changes were made before the full development run.

**Invalid first development run (November 24).** The recorded time step showed 0.083 s per temporal patch at 1 frame per second instead of 2.0 s: the processor ignored the frame rate for frames passed as arrays and assumed 24 fps, so both models saw each video's timeline compressed about 24-fold. Answers were unaffected (development accuracy about 75%) but predicted spans clustered near the start (median end 5.1 s; mean IoU 0.14–0.18). The kernel now sets the time step from the sampled frame rate. That run is kept in the development report but not used for selection; the grid was rerun in full with the fix.

## Inference

For each question the model receives the video, the question and the five lettered choices, and must answer in JSON: `{"answer": "<letter>", "start": <seconds>, "end": <seconds>}`. Frames are 224×168 pixels, sampled at the configured rate and thinned uniformly to at most 128 frames; the frames and effective rate actually used are recorded per video, and the model is told that effective rate. Greedy decoding with at most 256 new tokens. The last JSON object in the reply is used, so a model that reasons first can still answer.

The predicted span is clipped to [0, decoded video duration]. A reply counts as **missing** (zero overlap and a wrong answer, even if its letter was valid) when it cannot be parsed, names a letter outside the choices, has end ≤ start, or has nothing left after clipping. An out-of-memory error, timeout or other generation failure also counts as missing, with no retry at another setting; a stopped session may be resumed with the same configuration, and the resume is logged.

Flash videos (FLV with an `.mp4` name) are converted with the same fixed ffmpeg command used for the grounding heads before inference.

## Development (NExT-GQA validation only)

On the 40 development videos ([cohort](../reports/nextgqa-dev-20261121/cohort-manifest.json)), every eligible question is run under a fixed small grid per model: frame rate {1, 2} frames per second × two prompt wordings (written into the kernel before the first run). The configuration with the highest development mean IoU is chosen separately for each model, ties broken by mean IoP. **The arm with the higher development mean IoU becomes the primary model;** the other arm is descriptive only and cannot be cited as the result if it does better on test. All development results are reported, with the question count and the spread across configurations.

## Final evaluation (once, after the freeze commit)

Cohort: NExT-GQA test split at the pinned commit `63772e02`, built with `evidence_qa/grounding/dataset.py <test.csv> <gsub_test.json> <out> --mode first --count 200 --exclude <first test cohort manifest> --disjoint-from <development manifest> <first test cohort manifest> <training manifest>`. That is the first eligible question of each of the first 200 eligible test videos not in the first test cohort, which includes video 6118838509. A video that cannot be decoded stays in the cohort and counts as missing for every method.

Methods on the same 200 questions:
1. Primary video-language model at its chosen configuration.
2. The other video-language model at its chosen configuration.
3. The frozen full grounding head from November 21 (CLIP features, unchanged weights).
4. The frozen text-and-time head from November 21.
5. Fixed middle half of the video.
6. The zero-shot CLIP pilot method.

- **Two co-primary comparisons, Holm-corrected:** mean IoU of method 1 minus method 3 ("better than our best learned head") and method 1 minus method 5 ("localizes better than a fixed guess"), each with a paired bootstrap interval (10,000 resamples, seed 401). Holm's procedure uses the bootstrap p-values; a claim is made only for a comparison that survives it with a lower bound above zero.
- **Secondary:** method 1 minus method 4 (same bootstrap); IoU ≥ 0.3 and ≥ 0.5, mean IoP, IoP ≥ 0.5, answer accuracy and grounded accuracy (correct answer and IoP ≥ 0.5) for every method, scored with the frozen `evidence_qa/grounding/score.py`.
- Missing predictions count as zero overlap for the method that lacks them.
- Methods 3–5 use CLIP's zero-shot answer and the video-language models use their own, so grounded accuracy compares different answer sources; the report says so.

## Freeze

Before any test file of the new cohort is downloaded: commit the chosen configuration of each model, the kernel source and its hash, the model revisions, the cohort rule, and the scorer hash. No change after the first test prediction.

## Reporting limits

One run per model with greedy decoding. 200 questions in CSV order are not a random sample. The learned heads were trained on validation labels and the video-language models were not, so the comparison mixes supervision regimes; the report says so. Published NExT-GQA numbers use other frame settings and prompts and are not directly comparable.
