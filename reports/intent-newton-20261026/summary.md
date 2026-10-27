# Internal TRAIN numerical continuation — October 26, 2026

**Both new readouts certify on the unchanged 70-source fitting problem. Holdout performance remains unassessed.** The separate stage ended `certified_fitting_only`; no predictions, holdout-label release or scoring occurred. The October 25 run retains its original `optimization_incomplete` outcome.

| Readout | Accepted Newton steps | Numerical objective-gap upper bound |
| --- | ---: | ---: |
| Primary, response conditioned | 5 | 0.000381033 |
| Common answer-blind | 2 | 0.000056951 |
| Geometry/proposal | Reused without fitting | 0.000081151 |

The same 140 fitting episodes, positive sets, compact features, equal-episode original objective and ±1000 box were preserved. Both incomplete readouts started at their unique old fitting endpoints. No hidden/encoder/localizer forward, geometry refit, data redraw or changed statistical penalty occurred. The primary reaches the coefficient boundary; these certificates concern the declared constrained problem. [Fit metadata](fit-summary.json) retains starting/final objectives, steps, gaps and timing.

The exact-Hessian treatment used bounded active-set quadratic steps and original-objective Armijo acceptance. No fallback was required in these two real fits. The independent outward-Decimal criterion remained ≤0.001 with a justified arithmetic allowance. It is numerical evidence, not formal verified arithmetic, a uniqueness guarantee or evidence of held-out benefit.

## Interpretation: certification, not a large optimization gain

The primary objective changed by approximately 0.000359 and the blind objective by 0.00000722. Combining each old objective upper bound with its new certified objective lower bound gives posterior upper bounds on the **old** points' true constrained objective gaps: 0.000739755 and 0.000064172, also below 0.001. Thus the old conservative gradient-based certificates failed; substantial actual underoptimization was not established. Do not retrospectively relabel the old run or choose between old/new coefficients. The planned assessment uses only the fixed Newton endpoints. [Independent interpretation and bound derivation](independent-review.json).

## Verification and closure

[Seven solver process checks](solver-e2e.json), [13 full-stage process checks](stage-e2e.json) and [62 required regressions](regression.json) passed before freezing. Evidence covers analytical optima, ill conditioning/null directions, active-bound release, covariance derivatives/weighting, Armijo/fallback recovery, live phase limits, actual holdout denial, immutable warm starts and no scoring release. Failed synthetic attempts remain preserved.

[Binding verification](binding-verification.json) rechecked source, fitting input and parent provenance hashes without parsing holdout targets. Astra independently checked the final locks, unchanged split/geometry, full-episode Hessian normalization and all three interval-gap combinations. [Closure](closure.json) checked all three recorded worker/controller/sleep-guard identities by PID and creation time; none remained live and no signals were sent.

[Completion](completion.json): 70.051 worker seconds, sampled peak RSS 830.620 MB, **490.051/1200 charged seconds** including 300 conservative QA and 120 controller/reporting reserve. Cleanup was clean and unforced; the ledger is idle and activation consumed. The [prospective numerical protocol](../../docs/intent-internal-newton-20261026.md) and raw local run `outputs/intent-newton-main-20261026` remain frozen.

Astra supports the separately frozen [internal assessment protocol](../../docs/intent-internal-assessment-20261026.md) after its synthetic QA and source/input freeze. That stage must lock all predictions before a separate model-free worker can receive labels. The internal holdout previously contributed to aggregate coverage audits and is not pristine confirmation. All 38 development and 120 reserved confirmation sources remain excluded; participant storage remains untouched.

Subsequent checkpoint: the [October 26 locked internal assessment](../intent-internal-assessment-20261026/summary.md) completed and failed performance gates. This earlier stage’s numerical result and historical classification remain unchanged.
