# Frozen localizer comparison — October 10, 2026

**Result: a small recall gain, mixed localization quality, and no established reliable overall improvement.** Fine-tuning was real, but the earlier 6/8 → 8/8 development result does not carry over as a comparable gain on fresh evaluation sources.

| Metric | Original localizer | Fine-tuned localizer |
| --- | ---: | ---: |
| First-choice matches at IoU ≥ 0.5 | 16/30 (53.3%) | 17/30 (56.7%) |
| Match somewhere in the first three candidates | 19/30 (63.3%) | 21/30 (70.0%) |
| Mean first-candidate IoU | 0.502748 | 0.499165 |

All **30/30** planned pairs completed, with no failures, retries, replacements, or unattempted cases. Sixteen first-choice matches remained matches, thirteen misses remained misses, one miss became a match, and no match became a miss at the fixed threshold. Threshold crossings and continuous overlap measure different things: some overlap scores declined without crossing the match threshold. Top-three coverage is an oracle candidate diagnostic, not achieved human-assisted accuracy.

The primary recall difference is **+3.33 percentage points**. Its paired source-bootstrap 95% percentile interval is **0 to +10 points**; the exact two-sided McNemar p-value is **1.0**. With only one discordant pair, this does not establish a reliable recall improvement. The mean-IoU difference is **−0.003583**, with bootstrap interval **[−0.026988, +0.013500]**. These are 10,000 paired bootstrap draws with seed 410. The small discrete sample and one training seed limit precision; bootstrap intervals do not establish upstream data independence.

## What was frozen

The earlier five-epoch adaptation on 16 training sources selected `outputs/cpu-adaptation-v1/best.pt` using eight development sources. No further training, checkpoint choice, or tuning occurred here. The original released checkpoint and that selected adapted checkpoint were compared on identical videos, queries, frozen CLIP features, preprocessing, and ranking logic. Checkpoint file hashes and model states remained unchanged.

Before inference, seed 410 selected 30 distinct source groups from official validation, with one query per group. Every official-training source, all earlier validation sample sources, adaptation train/development sources, and the initial pizza demo were excluded. Source selection did not use predictions or scores. The primary metric, secondary metrics, failure rules, and uncertainty method were fixed in [the protocol](../../docs/localizer-comparison-plan.md) and `freeze.json`.

**Scope limitation:** these sources are fresh to this project's evaluation, but official validation informed selection of the released upstream checkpoint. This is not a wholly independent untouched test set. CLIP pretraining exposure is unknown. The pinned community media mirror has not been independently authenticated against the original archive. The result is a bounded validation comparison of this adaptation, not a generalization or human-benefit claim.

## Compute and limits

- Completed evaluation including loading, downloads, feature extraction, both models, and progress saves: **149.38 seconds** (2 minutes 29 seconds).
- Peak sampled worker-tree RSS: **1.713 GB**, below the 3.000 GB termination threshold. This is sampled monitoring, not an instantaneous allocation limit.
- New media downloaded: **373.42 MB**; conservative media allowance consumed: **373.42 MB**, below 450 MB.
- Local CPU only, no paid services. Two PyTorch prediction threads; the unchanged historical constructor briefly sets four threads. The unchanged FFmpeg decoder manages its own threads, so this is not an OS-wide two-core limit.
- External supervisor: 900 seconds plus at most 15 seconds termination grace, 0.1-second memory polling. No limit was hit. The evaluator has finished; no training was started.
- The two historical-case QA checks and result auditing are outside the reported evaluation runtime. Costs are not an estimate for a larger training run.

## Verification and reproduction

The end-to-end CLI check used two **historical** cases only. It reproduced the original saved predictions within 1e-4 after using two prediction threads, checked both real checkpoints, verified exact shared media/cache use, refused a duplicate run, rejected altered frozen inputs, and independently checked fresh-source exclusions. All **62 existing project checks passed**. An independent audit recomputed IoU, hit counts, denominators, transitions, and the exact paired test from saved predictions, verified original annotations and source separation, checked checkpoint/media hashes, and confirmed compute limits. No fresh inference was repeated to validate the result.

Commands (from the project root):

```bash
# Recompute derived metrics and independently verify retained local evidence.
.venv/bin/python scripts/localizer_comparison.py summarize --output outputs/localizer-comparison-v1
.venv/bin/python scripts/verify_localizer_comparison.py --output outputs/localizer-comparison-v1

# Runner acceptance checks use historical cases, not another fresh evaluation.
.venv/bin/python tests/e2e_localizer_comparison.py
.venv/bin/python run.py test
```

The completed output is locked against another evaluation by `started.json`; do not remove it to retry. Preparation used `prepare --output outputs/localizer-comparison-v1`. The independently monitored invocation and exact previously tested supervisor source are archived under `outputs/localizer-comparison-v1/code-snapshot/launch.py` and `supervisor.py`. That launcher used the already installed adjacent time-series Python runtime with psutil 7.2.2 to supervise the video project's Python worker; no package installation was required. Derived-metric reproduction uses the video environment and retained media/checkpoints. These local assets are ignored by Git and remain necessary for the complete hash audit.

Tracked evidence: `freeze.json`, `started.json`, `result.json` (paired predictions and any failures), `metrics.json`, `control.json`, `verification.json`, and `e2e-receipt.json`. The primary freeze SHA-256 is `5ac07a9dd84760c9b61b60940f326e72aaea6a91402e80de29389a38261569f7`. Reports duplicate the exact completed evidence; original local outputs and code snapshots are preserved.

## Project consequence

A defensible project result is: **the small fine-tuning pilot ran successfully; on 30 fresh project-validation sources it added one first-choice match and two top-three matches, while mean overlap slightly declined and reliable superiority was not established.** Retain this mixed result. Further improvement would require a separately planned development experiment, not tuning against these 30 outcomes or enlarging this evaluation until a desired result appears.

The learned clarification policy's earlier ideal-answer results remain separate: 93/100 matches with 26 questions versus direct 83/100; the fixed-gap rule achieved 96/100 with 45 questions and higher chosen utility. Neither these simulations nor this localizer comparison substitutes for human observations. The prepared human review is optional for the model-focused claim and remains uncompleted unless an actual export is supplied.

The technical comparison is complete. The project still needs final 4–6-page formatting, a three-minute presentation, repository packaging, rubric checks, and submission. No publication, paid compute, remote push, or submission occurred.
