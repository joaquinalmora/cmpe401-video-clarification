# Automatic oracle-opportunity policy — first pilot

**Interpretation:** completed local training feasibility experiment. The ideal-answer simulator and development threshold selection do not establish independent human benefit.

## Completion, resources, and provenance

- Completed 249/250 selected queries: 199/200 training and 50/50 development; 1 failures retained without replacement.
- Conservative downloaded payload: 2,875,030,400 bytes (2.875 GB), within the 4 GB cap.
- Cumulative active collection: 1402.91 seconds (23.38 minutes), including model loading, downloads, feature extraction, inference, timeout and progress writes. Pauses between runs and manual sample inspection are excluded.
- Feature cache hits: 0/249. Summed feature time: 277.95 seconds; summed localizer forward time: 0.89 seconds.
- Fit plus development threshold selection and checkpoint save/reload: 0.0195 seconds. CPU-only model: 9 learned parameters. Peak memory not measured.
- Seed 403; original source groups separated across train/development; all earlier pilot sources and official-validation sources excluded. Both partitions still come from the released localizer's original training split.
- One raw-stream timeout initially interrupted collection. The failed case was retained, the handler repaired with a regression test, and the original cumulative budget resumed. Aborted read allowances are conservatively charged.

## Label prevalence

| Partition | First correct | Repairable | Unrepairable at IoU 0.5 |
| --- | ---: | ---: | ---: |
| train | 178 | 12 | 9 |
| dev | 47 | 0 | 3 |

The positive training target is repairable only. No human labels were used. The nine training-case frame inspection and complete source/feature/annotation/media checks are recorded in `inspection-notes.json` and `audit.json`. Midpoint previews, broad subjective queries, multiple disjoint references, and near-threshold cases limit semantic interpretation.

## Development selection results — ideal-answer simulation

Learned threshold: **1.01**. Development-tuned gap threshold: **0**. Both were selected on these same development queries. Fixed-gap threshold remains 0.08; question cost remains 0.05.

| Policy | Matches | Recall | Questions | Rescued misses | Utility |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct answer | 47/50 | 94.0% | 0 | 0 | 0.940 |
| Always ask | 47/50 | 94.0% | 50 | 0 | 0.890 |
| Fixed gap 0.08 | 47/50 | 94.0% | 27 | 0 | 0.913 |
| Development-tuned gap | 47/50 | 94.0% | 0 | 0 | 0.940 |
| Learned logistic policy | 47/50 | 94.0% | 0 | 0 | 0.940 |

**Critical interpretation:** The development partition contains zero repairable cases. Threshold selection therefore favors never asking (learned threshold 1.01, tuned gap 0). The learned decision ties direct answer and provides no evidence of learned rescue ability. The coefficients were fitted, but the selected operating point disables questions for every input. The first split and outcome are retained; no replacement split or threshold was substituted to manufacture gains.

Utility = (matches − 0.05 × questions) / completed queries. An ideal answer always selects an offered matching candidate when one exists. Thus the simulator cannot reproduce the uncertain responses observed in the earlier human pilot. Missing targets outside the offered set cannot be rescued.

No independent final test was evaluated. The saved artifact reloaded with identical development predictions; `decide-policy` also requires the same localizer checkpoint and feature schema. The current human-review page does not apply this policy automatically.

## Reproduction and retained artifacts

- `manifest.json`: fixed selection, exclusions, hashes and hyperparameters.
- `dataset.json`: predictions, references, labels, features, failures and cumulative budget.
- `inspection-notes.json`, `audit.json`: limited reference-exposed sample inspection and structural checks.
- `results.json`: all threshold candidates, train/development policy comparisons, per-query decisions and training loss.
- `environment.json`: local runtime and dependency versions.
- Ignored `outputs/policy-oracle-v1/policy.json`: saved coefficients, scaler and threshold.
- `docs/research-log.md`: interruption, decisions, checkpoints and interpretation.

Model SHA-256: `c42ce8cab4a42e8216e4d1b489aac5860f726d1dfa38ab53ea484ee806a6ceea`. Dataset SHA-256: `82a1ff2505bd3c9b5d1650a4731008c2a7f800ecc1f0244a3aebfd9ecc368ff6`.
