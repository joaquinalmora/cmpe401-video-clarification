# Reproducing the video search experiments

The [interactive demo](quickstart.md) uses a generated clip and preset predictions. The [recorded decision replay](../README.md#reproduce-the-decisions) uses only Python’s standard library. The [experiment index](submission-checklist.md) links the paper’s results to the study protocols, reports and fine-tuning instructions.

## Run the pretrained localizer

These commands use Python 3.12 from the project root. Replace the example path with the path to a local video.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
.venv/bin/python -m pip install --no-deps --no-build-isolation -e .
.venv/bin/python run.py bootstrap
.venv/bin/python run.py predict --video /absolute/path/to/clip.mp4 --query "A person picks up a bag"
```

Setup downloads pinned public sources and model assets. Prediction supports clips up to about 150 seconds at one frame every two seconds. Scores are not calibrated probabilities. Run `.venv/bin/python run.py test` after logic changes. [Fresh-environment check](../reports/fresh-main-environments-20261023/verification.json). Full retraining from a fresh install has not been verified.

| Location | Contents |
| --- | --- |
| `src/clarify_video/`, `scripts/` | Pipeline, experiments and reporting |
| `evidence_qa/` | Evidence player, NExT-GQA tools, grounding heads and the video-language-model kernel |
| `workflow_compare/`, `workflow_recordings/` | Two-recording comparison |
| `web/` | Local interface |
| `reports/`, `provenance/` | Evidence and source locks |
| `paper/`, `docs/` | Paper source, protocols and guides |
| `data/`, `.cache/`, `vendor/`, `outputs/` | Ignored local videos, weights, upstream code and generated files |

The search studies used simulated replies. Effects on real users remain unmeasured. Attribution and licenses are in [THIRD_PARTY.md](../THIRD_PARTY.md). Large assets and raw human responses stay outside Git.

## Historical workflows

For an independent rerun, use a separate project copy, new output paths and a new compute budget. The original evaluations are complete. The October instructions in `docs/phase2-reproduction.md` cover historical experiments, reporting and shared dependencies.

## Original localizer pilot

After bootstrap, the original sequence was `run.py prepare --count 30 --seed 401`, `run.py fetch-videos` and `run.py baseline`. **Run this only in a disposable copy.** The baseline command overwrites `outputs/baseline.json` and the tracked `reports/baseline_validation.json`. It has no output-directory option.

I sampled the official validation split. The released [Moment-DETR training code](https://github.com/jayleicn/moment_detr/blob/main/moment_detr/train.py) uses validation performance to select checkpoints, so I treated this as an exploratory check. Failed downloads stay in the sample without replacement. The limits were 750 MB for all selected media and 45 MB per clip, plus about 338 MB for CLIP.

## Small adaptation

These were the pilot commands. Each run needs a new name and a fresh project copy.

```sh
.venv/bin/python run.py analyze
.venv/bin/python run.py train-pilot --name cpu-adaptation-NEW
```

I trained on 16 source videos and used 8 more for development. I ran five epochs with seed 401, a batch size of one, AdamW at 1e-5 and four CPU threads. I kept the encoder frozen and used the original matching, localization, classification, saliency and auxiliary losses. The demo accepts up to 77 text tokens.

I used the development scores to choose a checkpoint, including the original model at epoch zero as an option. Both splits came from the upstream training set, so the released model may already have seen those videos. I kept the original baseline predictions unchanged. [Pilot results](../reports/pilot-summary-2026-09-21.md)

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

The first command reconstructs the original model that never asked a question and verifies its hash and probabilities. The second restores the later frozen policy from `reports/policy-followup-v2/freeze-record.json` without saved weights. The last check requires the original videos. If they are missing, the saved [follow-up results](../reports/policy-followup-v2/summary.md) and [recovery notes](../reports/policy-followup-v2/implementation-review.md) document what was verified. None of these steps retunes the policy.

The [study protocol](followup-evaluation-plan.md) documents preparation, development, model selection and evaluation. A new study needs separate controls and output files. The completed evaluation stays closed. Setup requires no participant study.
