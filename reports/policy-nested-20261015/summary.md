# Exploratory nested policy pilot — October 15, 2026

Neither learned policy meets the prespecified advancement rule. The inner-selected gap comparator has the highest primary utility: 0.92995, rescuing 21 cases with 139 questions. Weighted logistic rescues the same 21 with two additional questions; unweighted logistic asks 15 fewer but rescues one fewer. Keep the simple gap comparator and redirect the next video work toward candidate quality and actual answerability.

| Policy | Questions | Rescues | Total hits / 399 | Utility |
|---|---:|---:|---:|---:|
| direct | 0 | 0 | 357 | 0.894737 |
| always | 399 | 23 | 380 | 0.902381 |
| fixed_gap | 145 | 21 | 378 | 0.929198 |
| weighted_cost | 125 | 19 | 376 | 0.926692 |
| unweighted_cost | 131 | 20 | 377 | 0.928446 |
| weighted | 141 | 21 | 378 | 0.929699 |
| unweighted | 124 | 20 | 377 | 0.929323 |
| gap | 139 | 21 | 378 | 0.929950 |

Utility is `(hits − 0.05 × questions) / 399`. These are nested predictions on reused historical development sources, not new final performance. No human answers were collected. Asking uses an ideal oracle: it cannot cause a harmful switch. The 23 repairable events limit precision; overlapping outer fitting sets are not independent replications. The original zero-positive cohort and the one original download failure remain preserved.

Each outer partition selects thresholds from three inner out-of-fold predictions, then refits on the outer fitting set. Standardization, prevalence and class weights use that fit alone. All 32 deterministic convex fits converged; saved coefficients reproduce the held-out logits. Model features are only the existing eight prediction-derived quantities. No encoder/localizer training or media work occurred.

Prior correction lowers the raw weighted score’s probability loss, as expected, but is monotone and cannot improve ranking. Finite-sample probability calibration is not guaranteed.

| Probability score | Brier | Log loss |
|---|---:|---:|
| unweighted | 0.048655 | 0.170981 |
| weighted_corrected | 0.049565 | 0.179659 |
| weighted_raw | 0.167497 | 0.468795 |
| training_prior | 0.054334 | 0.220553 |

At a fixed 25% eligible-source question budget per outer fold:

| Ranking | Questions | Rescues (expected for random) |
|---|---:|---:|
| weighted | 99 | 17.000 |
| unweighted | 99 | 19.000 |
| gap | 99 | 17.000 |
| random_expectation | 99 | 5.712 |

At the secondary 25% question budget, unweighted logistic rescues19cases versus17for gap at the same99questions. This is a promising ranking diagnostic, but it does not meet the prespecified primary advancement rule and is not a human-benefit or independent test result. More fresh development evidence would be needed before promoting it.

Costs 0.02/0.10 and budgets 10%/50% remain separately reported sensitivity analyses in results.json; they do not redefine the primary endpoint. Per-fold and original-cohort metrics are retained there. Neither learned model exceeds the stronger gap by ≥0.01 utility or matches utility with ≥20% fewer questions. No new learned-policy variant is promoted.

The theoretical repairability target is correct for the implemented ideal simulator, whose incremental utility is `ask × (repairable − cost)`. A real interaction instead needs measured rescue, harmful-switch risk and effort; this pilot cannot identify those. The next research stage should improve candidate coverage or use fresh intended-target judgments and genuine participant responses. Existing human-review materials and browser storage remain untouched.

The production worker completed in 0.579s, peak sampled RSS 85.3MB, within CPU2/3GB/600s limits and charged to the shared batch ledger. The first synthetic QA exposed NumPy-bool serialization after eight fits; its failed receipt and time charge remain preserved. The fix then passed real 32-fit synthetic E2E, including reload/logit/utility/scaler/fold/budget checks, followed by all 62 repository-required checks. No long job was restarted.

[Frozen protocol](../../docs/policy-nested-plan.md) · [Independent cached verification](verification.json) · [Full results](results.json) · [Worker evidence](../../outputs/policy-nested-20261015/) · [Historical simulator source](../../src/clarify_video/policy.py).

Recreate this report from unchanged caches with `../time-series-benchmark/.venv/bin/python -B scripts/report_policy_nested.py`. A fresh diagnostic output name is required for fitting; do not overwrite this result or score the old 100-case evaluation.
