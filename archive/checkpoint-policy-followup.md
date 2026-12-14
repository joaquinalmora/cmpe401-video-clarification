# Checkpoint — frozen policy follow-up, September 25, 2026

The first automatic policy pilot is preserved unchanged. Its coefficients and scaler now have a separately developed operating threshold and a completed source-held-out policy evaluation.

## Completed

- Fixed seed 404: 150 development + 100 evaluation sources; all 250 completed. Earlier sources and all official validation were excluded. No failures, replacements, or resampling.
- Development: 132 first-correct, 11 repairable, 7 unrepairable. Selected learned threshold 0.75 and gap threshold 0.02, frozen before evaluation.
- Evaluation: 83 first-correct, 13 repairable, 4 unrepairable. Direct: 83 matches/0 questions; learned: 93/26; fixed gap: 96/45; tuned gap: 95/34; always ask: 96/100; original never-ask model: 83/0.
- Learned-minus-direct recall: +10 percentage points; paired source-bootstrap 95% percentile interval +5 to +16 points. Utility difference +0.087, interval +0.0375 to +0.1445. Fixed gap has higher point-estimate utility than learned (0.9375 versus 0.9170).
- Additional media payload 2.792 GB; collection 23.40 active minutes. CPU only; no paid compute. All feature extractions were new.
- 51 Python checks passed. All 250 media hashes and annotation/source identities verified. Exact evaluation reproduction, checksum-identical freeze recovery, and standalone inference without reference answers verified.

This supports ideal-answer simulator benefit over direct answering. It does not establish learned-policy superiority, human usefulness, or an unseen-pretraining localizer test. No new coefficients were trained. The review UI remains on its historical policies.

## Resume and evidence

- `reports/policy-followup-v2/summary.md`: readable results.
- `reports/policy-followup-v2/results.json`: full policy comparisons and paired uncertainty.
- `reports/policy-followup-v2/manifest.json`: immutable sample and dependency/implementation hashes.
- `reports/policy-followup-v2/freeze-record.json`: weight-free freeze metadata.
- `reports/policy-followup-v2/implementation-review.md`: known abnormal-interruption and terminal-budget-stop recovery limits; neither affected this uninterrupted completed run. Address these before future long collections.
- `docs/academic-report.md`: updated abstract, methods, results, discussion, and conclusion.
- `docs/followup-evaluation-plan.md`: original protocol, unchanged after inference.

Verify retained local evidence with `.venv/bin/python scripts/run_followup.py reproduce`. If ignored policy files need recovery, first run `.venv/bin/python scripts/reproduce_policy.py`, then `.venv/bin/python scripts/archive_followup_freeze.py restore`. Reproduction also requires retained local media for its integrity audit. Recovery does not retune thresholds or download videos.

## Next work

The ordered remaining work and completion criteria are in [the roadmap](../docs/roadmap.md). Update September 26: recovery fixes and fresh-review preparation are complete in a separate implementation. See [the new checkpoint](../docs/checkpoint-human-review.md); the work below records the remaining scope at this historical checkpoint.

1. Fix the documented collection-recovery limits before another long run; preserve this frozen implementation/evidence for reproduction.
2. Design and prepare a fresh human review, improve preview coverage, and include the fixed-gap baseline. Keep none/uncertain options and the single-target/all-matches distinction. Do not disclose aggregate correctness before review or reuse these sources as a fresh test.
3. Actual participant judgments are needed for human-benefit claims; simulator labels cannot replace them. The earlier all-matches response remains unresolved.
4. Condense the report to the recorded 4–6-page double-column requirement and prepare the three-minute presentation after the evaluation scope is settled. Exact template/citation details and participation remain open.

No remote repository, publication, paid service, or external communication was created by this work.
