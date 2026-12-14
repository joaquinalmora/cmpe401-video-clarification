# Fresh retrieved-candidate pilot

Six source videos were selected with seed 402 from official training annotations before downloads or inference. All prior adaptation/review sources and every official-validation source were excluded. These videos are fresh to this review workflow, but may have been seen during the released model's original training. Reserve all six source groups from future policy training and tuning. No failed samples were replaced.

The unchanged released CLIP-only Moment-DETR and frozen CLIP ran on CPU with four threads. Six of six videos completed, with zero failures. Selected media totals **55,475,922 bytes**. Downloading plus feature extraction/inference took **27.60 seconds**, excluding model loading, installation, and page building. No weights were updated. Per-query timing, hashes, and all raw candidates are in `predictions.json`.

## Actual retrieved candidates

Top-ranked proposals are retained in score order, suppressing an alternative only when temporal IoU with an already-kept proposal is at least 0.7; up to three remain. This fixed heuristic preserves rank one and reduces near duplicates. It does not guarantee semantic diversity or distinct events. Candidate timestamps were not selected or corrected by the assistant. Midpoint thumbnails and eight-second quick previews are automatic; the full predicted interval is playable.

All six original descriptions are specific benchmark queries. They were not automatically labeled ambiguous or rewritten after observing results. The question is a fixed thumbnail-choice template: “Which of these moments matches the event you are looking for?” No language model invents visual descriptions.

| Case | Top-1 reference IoU | Best offered reference IoU | Gap-rule decision |
| --- | --- | --- | --- |
| F01 | 0.994 | 0.994 | answer |
| F02 | 0.923 | 0.923 | answer |
| F03 | 0.772 | 0.772 | answer |
| F04 | 0.982 | 0.982 | answer |
| F05 | 0.768 | 0.768 | answer |
| F06 | 0.791 | 0.915 | ask |

**All six top results meet IoU ≥ 0.5 against at least one annotated interval.** Thus this sample has no threshold-level top-1 errors for questioning to repair. It is useful for checking candidate validity, timing, and unnecessary questioning, but cannot demonstrate threshold-level rescue gains. Do not replace these cases after seeing the result or claim a perfect general-purpose model. Multi-interval references are scored against the best matching interval, not complete coverage of every occurrence.

## Human flow and comparison

The participant uses the dataset description as a prompted search goal. They first judge whether the target is clear and whether the first predicted segment matches. Saving locks this judgment and reveals up to three retrieved candidates. The participant selects A/B/C, none, or unsure. Reference timestamps, scores, and policy decisions are omitted from the public payload; predicted timestamps remain visible. No answer is preselected.

The analyzer replays three fixed policies on the same candidates and one recorded selection: direct answer (first result), always offer a choice when alternatives exist, and ask if the score gap between the first two retained choices is below 0.08. Threshold and suppression were fixed before inference. Scores are uncalibrated. Predicted question counts are 0/6, 6/6, and 1/6 respectively; these are rule decisions, not measured user burden or benefit.

The reviewer was told the aggregate 6/6 top-1 reference result before doing this pilot. That can prime the human judgments; treat them as informed usability/validity feedback, not blinded accuracy evidence. Future human evaluation must withhold aggregate performance and reserve different sources.

All participant cases expose alternatives after the initial judgment, including cases where a replayed policy would not ask. This is **descriptive offline replay**, not a randomized comparison of three user experiences. Stage-two answers may be anchored by the first result. Reference IoU is secondary to human judgments; missing-candidate and unclear-target responses remain explicit. Unclear targets are excluded from the main comparison, reported separately, and never silently counted as successes. “None” means abstain for asking policies; “unsure” remains unresolved. The analyzer rejects QA, wrong revisions, invalid choices, duplicate cases, and inconsistent counts.

## Verification and current status

- Regression checks failed before implementation and passed afterward: source exclusion, candidate suppression, no target leakage, policy decisions, abstention/uncertainty, export role separation, and comparison validation.
- **33 Python tests and 9 JavaScript state tests passed.** Application JavaScript syntax checked.
- In-app browser QA verified initial alternatives hidden, revealed choices after save, locked judgment restored after reload, quick-preview playback (video readyState 4 with no media error in a checked case), full-segment selection, save/advance, and parsed export. One read-only playback inspection timed out after selecting the full segment; the UI confirmed the correct interval. No claim of full playback verification for every clip/browser.
- One synthetic QA record selected “None”; it is archived under ignored `outputs/fresh-retrieval-v1/` and rejected by human analysis. No fresh-pilot human answers have been entered by the assistant.
- Prior raw exports and experiments are unchanged. No training or automatic label acceptance happened in this run.

See `archive/automatic-policy-training-plan.md` for the next training stage and its gate.
