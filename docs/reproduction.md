# Core reproduction and historical workflows

Start with [README setup](../README.md#setup-and-use). Use a disposable independent source copy, fresh output identities and appropriate current budgets for repeated science. These recipes describe historical experiments, not continuation of closed assessments. [Phase-two guide](phase2-reproduction.md) covers later experiments/reporting and shared dependencies.

## Original localizer pilot

After bootstrap, the original workflow is `run.py prepare --count 30 --seed 401`, `run.py fetch-videos`, then `run.py baseline`. **The baseline command overwrites `outputs/baseline.json` and tracked `reports/baseline_validation.json`; it has no output-directory option. Do not run it in the evidence checkout.** The sample is official validation and the released checkpoint was validation-selected; no independent test claim follows. Downloads retain failures without replacement, cap selected media at 750 MB and each clip at 45 MB; CLIP is a separate roughly 338 MB asset.

## Small adaptation

Historical commands, in a fresh copy/name:

```sh
.venv/bin/python run.py analyze
.venv/bin/python run.py train-pilot --name cpu-adaptation-NEW
```

Defaults: 16 training/8 development sources, seed 401, five epochs, batch one, AdamW 1e-5, CPU four threads. These historical defaults are not current unattended resource authorization. Frozen encoder; upstream matching/localization/classification/saliency/auxiliary losses; demo text length up to 77 tokens. Development selects the checkpoint and may choose epoch zero. Both partitions originate in upstream TRAIN, so this is not unseen-pretraining evaluation. Original baseline predictions stay unchanged. [Pilot evidence](../reports/pilot-summary-2026-09-21.md).

Use retained adapted weights only when present:

```sh
.venv/bin/python run.py predict --checkpoint outputs/cpu-adaptation-v1/best.pt --video /absolute/path/to/clip.mp4 --query "A person picks up a bag"
```

## Restore completed small policies without retuning

```sh
.venv/bin/python scripts/reproduce_policy.py
.venv/bin/python scripts/archive_followup_freeze.py restore
.venv/bin/python scripts/run_followup.py reproduce
```

The first command reconstructs the original never-ask model from retained candidate data and verifies its hash/probabilities. It does not improve that policy. The second restores the exact later freeze from the weight-free `reports/policy-followup-v2/freeze-record.json`. The final cached integrity check also needs retained videos. Missing assets are a reproduction limitation, not permission to recollect or rerun evaluation. [Follow-up results](../reports/policy-followup-v2/summary.md) and [implementation/recovery limits](../reports/policy-followup-v2/implementation-review.md) remain authoritative for that completed study.

The original prepare/dev/freeze/evaluation sequence is documented in [the frozen protocol](followup-evaluation-plan.md); do not replay it against closed evidence. New independent reproduction needs separate artifacts and protocol controls. No actual participant study is part of setup; use [human-study guidance](human-review-guide.md) only for an explicitly requested task.
