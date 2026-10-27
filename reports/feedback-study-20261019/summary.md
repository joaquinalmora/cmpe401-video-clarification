# Cached feedback-model comparison — October19,2026

**Completed. Advancement gate FAILED.** Six paired fits (three seeds per family),12epochs each,299training/100development source groups. 17352 actual updates; nine selected trainable-state checkpoints retained. All data are reused historical development; no independent confirmation or human-benefit claim.

| Method | Mean hits /100 | Hit rate | Mean IoU |
|---|---:|---:|---:|
| Original | 88.000 | 88.00% | 0.782153 |
| Original + feedback filter | 88.000 | 88.00% | 0.782153 |
| Frozen crop + original proposals | 88.000 | 88.00% | 0.760946 |
| Ordinary adaptation | 90.333 | 90.33% | 0.785747 |
| Ordinary adaptation + feedback filter | 90.333 | 90.33% | 0.788679 |
| Learned feedback adaptation | 90.000 | 90.00% | 0.792327 |

Strongest comparator: **Ordinary adaptation + feedback filter**. Learned feedback difference **-0.333percentage points**, meanIoU **+0.003648**. Required≥3points, noIoUdecline and nonnegative paired-seed differences against each seed's strongest raw/filtered ordinary adaptation. Gate was computed with exact integer hit totals; no best-seed selection or ensemble.

| Seed | Feedback hits | Ordinary hits | Filtered ordinary hits | Feedback minus stronger ordinary |
|---|---:|---:|---:|---:|
| 541 | 90 | 90 | 90 | +0 |
| 542 | 90 | 90 | 90 | +0 |
| 543 | 90 | 91 | 91 | -1 |

Conditional source-bootstrap95% interval: hit difference[-1.000,+0.000]points; IoU difference[-0.001182,+0.008543].10000resamples,seed547. These intervals are conditional on the selected exploratory pipeline/comparator and do not correct for development checkpoint selection or earlier data exposure.

Noise diagnostic: corrupted7of71non-unsure answers, same mapping for all methods and clean-selected checkpoints. Feedback hit rate90.00%/meanIoU0.792326; Ordinary adaptation + feedback filter hit rate87.33%/meanIoU0.767634. This sensitivity analysis cannot replace the clean gate.

## Runtime and engineering evidence

Supervised wall time **134.702seconds**, sampled peak **470,761,472bytes**, CPU2. New ledger charged139.702/1800seconds including conservative setup. All399cached original predictions regenerated within1e-4 before fitting. Paired initialization/episode histories, first-update gradient ownership, frozen original/unsure route and exact checkpoint reload checks passed. All owned supervisor/worker/sleep-guard identities ended. Source/input freezes and old phase-two state unchanged.

[Ending verification](verification.json) · [Synthetic model E2E](model-e2e-final.json) · [Metadata/activation E2E](metadata-e2e-final.json) · [Astra prelaunch review](prelaunch-research-review.json) · [Frozen protocol](../../docs/feedback-study-20261019.md). Raw outputs, histories, source audit, all fit results and selected trainable-state checkpoints are retained in `outputs/feedback-study-20261019/study/`. These weights require the pinned original checkpoint; synthetic timing weights were not reused. No completed historical experiment/model, final closure, weather result or participant/browser state changed.

## Interpretation and next step

This tests one small post-projection correction adapter with copied heads, a particular simulated categorical feedback rule and a matched ordinary-adaptation control. Original encoders/localizer are frozen. Data are small, reused, upstream training exposure is possible, checkpoint/comparator selection uses development outcomes, simulator is not a person, and only three seeds are used. It establishes neither SOTA nor the best possible feedback architecture. More epochs or a changed recipe would be a separately declared experiment, not an extension of this frozen run.

Stop this prototype recipe at its failed gate. Retain the original baseline and measured simple feedback controls; do not promote this learned model or silently retune/retrain. No confirmation collection or further job was launched.

Astra cached outcome audit is complete: [independent review](independent-review.json). **Important: the frozen3ppgate was unattainable because unsure bypass caps performance at92%, below the required93.333%.** Actual feedback also trails raw ordinary adaptation. [Detailed interpretation, information coverage and audit limits](interpretation.md).
