# Checkpoint — September 21, 2026

## Completed since September 19

- Verified review saving, reload persistence, and JSON download. The single synthetic QA entry is isolated on port 4011 and excluded from research data.
- Added reproducible baseline error diagnosis: 14 top-one hits, 5 top-three ranking errors, 11 top-three misses; 23 queries have a hit somewhere among all retained candidates.
- Inspected sampled candidate/reference midpoint frames for six cases. Recorded these as assistant diagnostic observations, not human annotations or full-video reviews.
- Added and ran a fixed 16-train / 8-development CPU adaptation pilot on official training annotations, excluding all official-validation source videos.
- Five epochs and 80 updates completed. Development first-choice matches moved from 6/8 to 8/8; this tiny, checkpoint-selecting set was potentially seen during the released model's original training. No independent generalization claim.
- Saved best and final localizer weights, complete results, configuration, manifests, logs, and dependency versions. Trained weights work through `predict --checkpoint`.
- 20 automated tests and the dependency check passed. Reloaded checkpoint predictions and independent inference-path parity were verified.

Read `reports/pilot-summary-2026-09-21.md` for results, timing boundaries, and limitations. Original baseline reports and the review page retain the unchanged baseline predictions.

## Resume commands

From this repository:

```bash
.venv/bin/python run.py serve
.venv/bin/python run.py analyze
.venv/bin/python run.py predict --checkpoint outputs/cpu-adaptation-v1/best.pt --video /absolute/path/to/clip.mp4 --query "A person picks up a bag"
```

To intentionally repeat the adaptation with the same settings, use a new name: `.venv/bin/python run.py train-pilot --name cpu-adaptation-v2`. Completed experiment names cannot be overwritten. There is no need to repeat it merely to resume the project.

## Next work

The next contribution is a small, human-checked clarification dataset: approximately 10–20 intentionally underspecified queries, explicit intended targets, and distinct candidate choices, plus already-clear and multiple-valid controls. Assistant judgments and synthetic answers must remain separately identified. Do not train a policy from model failures labeled automatically as ambiguity.

Scale the training/data experiment only after this small annotation exercise indicates the clarification task is useful and manageable. The professor's intermediate pilot deadline, if any, and final experimental scope remain open.

## Saved locally, not in Git

Videos, weights, caches, environment, and generated review files remain ignored. Trained checkpoints are `outputs/cpu-adaptation-v1/best.pt` and `final.pt`. Reports/source are versioned. QA server was stopped after verification. No paid compute, remote repository, publication, or external communication was used.
