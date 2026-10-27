# Internal TRAIN assessment: learned readout fails — October 26, 2026

**The fixed learned readout obtained 3/48 hits (6.25%), versus 30/48 (62.5%) for frozen crop re-localization. Stop this representation/readout family.** All prescribed predictions locked before the separate model-free worker received labels. The 24-source/48-episode internal assessment is now exposed and closed to retuning; its permanent family claim prevents fresh-output repetition. Both precisions support the same stop decision.

| Method | Hits / 48 | Mean IoU | Complete source pairs / 24 |
| --- | ---: | ---: | ---: |
| Primary response-conditioned readout | 3 | 0.073656 | 0 |
| Original ranking | 18 | 0.320762 | 0 |
| Categorical filtering | 28 | 0.517789 | 6 |
| Frozen crop re-localization | 30 | 0.514737 | 8 |
| Proper CLIP control with categorical compatibility | 12 | 0.272931 | 3 |
| Common answer-blind readout | 0 | 0.021728 | 0 |
| Geometry/proposal comparator | 24 | 0.427502 | 3 |
| Primary with paired answers swapped | 0 | 0.005208 | 0 |

The comparator rule prioritizes hits before mean IoU, so crop is strongest despite filtering's slightly higher mean IoU. The fixed advancement target was **34/48 hits**, with no mean-IoU decline and at least three truthful-versus-swapped hits. All three response categories were present in both partitions and 16/24 sources retained a crop error: support and headroom passed. Truthful versus swapped answers, 3–0, passed its narrow diagnostic. Remaining-error reduction and mean-IoU nondecline failed. Primary harmed all 18 originally correct episodes and 29 crop-correct episodes. Category hits were earlier 0/17, later 2/8 and overlap 1/23.

The primary-minus-crop success difference was −56.25 percentage points; the descriptive 10,000-source-paired bootstrap interval was [−70.83, −41.67] points. Mean-IoU difference was −0.441081, interval [−0.538478, −0.343752]. These intervals condition on the selected comparator and the existing models. There are **24 source clusters**, not 48 independent cases. [Both precisions, gates, harms and category/uncertainty summaries](metrics-summary.json).

## Interpretation and closure

The supported conclusion is that adequately certified fitting of this frozen representation did not yield useful internal-holdout performance. The earlier four-source capacity result and [numerical certificates](../intent-newton-20261026/summary.md) remain valid. The 140 fitting episodes' argmax accuracy was not measured, so this is **not** a measured training–holdout accuracy gap or established overfitting. Objective adequacy does not establish a unique argmax or competitive retrieval. The blind control inherits answer-aware representation training; geometry includes query-conditioned proposal information and is not parameter matched.

This holdout is within the original TRAIN cohort and its annotations previously informed aggregate coverage audits; it is not pristine confirmation. The original 94 sources, deterministic 70/24 split, all 188 episodes, source/query/intent choices, 400-source screening denominator and no-redraw accounting remain unchanged. All 38 exposed development and 120 reserved confirmation sources stayed excluded from this stage. No participant or browser storage was accessed. No additional fitting, retuning, comparator substitution, pool enlargement or confirmation processing follows this failed gate.

## Verification and resources

[Fourteen full process checks](e2e.json) and [62 required regressions](regression.json) passed before source/input/protocol freeze. The pure cached CLIP selector is AST-equivalent to its original frozen function; no feature pooling, query projection or crop preprocessing changed. Checks cover actual refusal of fitting/holdout supervision before locking, framework-import refusal, exact control extraction, immutable endpoints, complete predictions, pre-release failures, honest post-release exposure and permanent family replay refusal.

[Independent Astra reconstruction](independent-review.json) verified **768 cached interval evaluations**, both precision results, gates, harms and bootstrap intervals without model inference or optimization. [Binding verification](binding-verification.json) rechecked source, prediction/scoring inputs and parent provenance. [Closure](closure.json) checked all three recorded identities by PID and creation time; none remained live and no signals were sent by the verifier.

[Prediction boundary/computation receipt](prediction-boundary.json): **384 actual readout score evaluations**, zero fits, hidden forwards or encoder/localizer calls. Cached CLIP/control selection is additional method computation. Independent cached IoU evaluation is distinct from readout inference.

[Completion](completion.json): prediction 0.504 seconds/90.587 MB sampled peak RSS; scoring 0.173 seconds/43.434 MB; total **300.678/600 charged seconds**, including 180 QA and 120 controller/reporting reserve. Cleanup was clean and unforced, the ledger is idle and activation consumed. The [prospective protocol](../../docs/intent-internal-assessment-20261026.md), locked predictions and raw local run `outputs/intent-internal-assessment-main-20261026` remain preserved. Source exports omit local compact assets, models, supervision and ledgers; they are not asset-complete scientific reproductions.
