# First expanded baseline — September 19, 2026

**All 30 selected clips completed.** The unchanged released CLIP-only Moment-DETR checkpoint found a relevant moment at temporal IoU ≥ 0.5 in:

| Measure | Result |
| --- | --- |
| First-ranked candidate | 14/30 (46.7%) |
| Any of the first three candidates | 19/30 (63.3%) |
| Mean first-ranked IoU | 0.454 |
| Clip/query completion | 30/30 |
| Run time, including model loading and feature extraction | 44.96 seconds |
| Frozen feature extraction across the 30 queries | 34.63 seconds |

Execution used CPU with four PyTorch threads on the local Apple M4, Python 3.12 / PyTorch 2.14.0. No fine-tuning was performed in this run. Downloads and environment installation are excluded from timings. All features were newly extracted for this experiment.

## Interpretation

Five examples have a suitable candidate in the top three even though the first result misses. These are candidates for inspecting whether a choice interaction could help. **That is an oracle candidate-coverage observation, not a measured benefit from a question or a human answer.** Eleven examples have no top-three candidate reaching the overlap threshold; merely choosing among those candidates cannot produce a threshold-level correct result.

The dataset annotations can contain multiple valid moments. A hit means overlap with any reference, not necessarily the only intended target of an interactive user. We have not independently checked every reference or determined which requests are genuinely ambiguous.

## Protocol and limits

- Fixed seed 401; uniformly sample 30 original source-video groups from eligible official validation annotations, then one query per selected group.
- Exclude the source video used in the earlier pizza demonstration.
- Select before downloading or inference, with no replacement based on model behavior. All selected clips were available and within download limits.
- Use the released CLIP-only checkpoint and its preprocessing; clamp predicted intervals to clip bounds for evaluation.
- Score the original ranked candidates, not human choices. Best-of-three results do not imply a learned method can identify the correct candidate.
- This is a small exploratory **validation subset**. The released checkpoint was selected using validation, so this is not an independent final test evaluation, a full benchmark reproduction, or a novelty claim.
- Videos came from a pinned community mirror. File hashes and duration alignment were recorded; equivalence to the original video archive was not independently authenticated.

Machine-readable predictions, references, sampling manifest, and provenance are in [baseline_validation.json](baseline_validation.json). The execution log is [baseline_run.log](baseline_run.log).

Next: inspect a small, varied set of successes, recoverable ranking errors, and missing-candidate cases in the review page. Decide whether the next effort should improve localization, construct clarification data, or both. No clarification labels have been collected in this run.
