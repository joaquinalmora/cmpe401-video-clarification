# Feasibility checkpoint — September 21, 2026

**Decision:** continue with interactive video localization. A pretrained baseline and a small localizer fine-tuning experiment run locally on CPU. Learned clarification remains the next research component, not a completed capability.

## What now works

- Query a short local video and receive ranked start/end intervals.
- Review 30 baseline examples with playable candidates and thumbnails.
- Save a review, reload it, and export it; this workflow was verified with a clearly marked QA entry on a separate browser origin.
- Fine-tune the 4,228,873-parameter localizer on cached, frozen CLIP features and reload the saved checkpoint for inference.

## Measured results

| Experiment | Before | After / coverage |
| --- | --- | --- |
| Original 30-query exploratory validation baseline | First-choice matches: 14/30 | Top-three oracle coverage: 19/30; all retained candidates: 23/30 |
| New CPU adaptation pilot, 8 development queries | First-choice matches: 6/8 | First-choice matches: 8/8 at selected epoch 5 |
| Adaptation development mean first-candidate IoU | 0.699 | 0.785 |

A match requires temporal IoU >= 0.5 with any annotated reference interval. The two experiments use different query sets and must not be compared as if 14/30 became 8/8 on the same data.

Adaptation used **16 training queries from 16 source videos**, plus **8 separate development sources**, all drawn from official training annotations. Every official-validation source was excluded from both partitions. The fixed seed was 401. Five epochs produced 80 optimizer updates; 88 state tensors changed. Encoders were not updated. The upstream losses include saliency and configured auxiliary losses, unlike the earlier one-example gradient diagnostic.

The loop including per-epoch development evaluation took **1.48 seconds** on CPU with four threads in this very small run. Loading the model and preparing already-cached features took **2.90 seconds** separately. These are warm-cache pilot timings, excluding installation, initial video downloading, and the first feature extraction. The 24 videos occupy **289.7 MB**. Peak memory and full-dataset training cost were not measured.

The first setup attempt extracted features but stopped when the upstream data loader imported a missing `pandas` dependency. That dependency is now pinned in the project; the completed rerun reused the cached features. Both attempt logs are retained. Model selection used development Recall@1, then mean IoU, including the original epoch-zero model as an option. Training loss was non-monotonic (epoch means 1.478, 1.570, 1.531, 1.441, 1.579); do not describe this as demonstrated convergence.

## What the results establish—and their limits

The training/inference/checkpoint path is feasible at this scale. **The 8/8 result is not evidence of 100% generalization.** This development set is tiny, selects the checkpoint, and comes from data used to train the released model originally. I left these videos out of the adaptation updates, but the original model had already trained on them. The original 30-query validation baseline also is not independent final test performance because the released checkpoint was selected using validation.

Six reference-exposed, sampled-frame assistant inspections suggest a mixture of ranking errors, boundary errors, and multi-interval effects. These inspections are not human ambiguity annotations. Some already-specific requests fail, so failure alone is not a reason to ask a question. See [the diagnostic review](diagnostic-review.md).

No learned clarification policy, generated questions, participant evaluation, or independently held-out improvement has been demonstrated. The localizer and dataset are established work; any project contribution must come from the eventual experimental question and evidence. Upstream model/data source: [Moment-DETR](https://github.com/jayleicn/moment_detr).

## Verification and retained artifacts

- 20 automated tests passed; project dependency check passed.
- All eight selected-checkpoint development predictions reproduced exactly after loading the saved weights.
- The standalone inference path reproduced the trainer's baseline and adapted predictions exactly for development query 3418.
- Actual manifest checks found zero train/development source overlap and zero overlap with official-validation sources.
- [Configuration](cpu-adaptation-v1/config.json), [manifest](cpu-adaptation-v1/manifest.json), [complete results](cpu-adaptation-v1/results.json), [inference verification](cpu-adaptation-v1/inference-verification.json), and [review workflow QA](qa/review-workflow.md) are retained.

## Next bounded experiment

Create approximately 10–20 intentionally underspecified queries with explicit intended targets and visibly distinct candidate choices, then obtain human judgments. Include already-clear and multiple-valid-moment controls. Use this to decide whether useful clarification data can be collected consistently before scaling annotation or training the ask/choose policy. Separately plan an evaluation split that acknowledges the released model's prior data exposure.
