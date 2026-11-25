# Video project — next work

For the December hand-in, use the [submission to-do](../../HANDOFF.md#submission-to-do). This roadmap tracks research extensions. Operational rules and cross-project status are in [the course handoff](../../HANDOFF.md). Milestones, gates and dates are in the [portfolio timeline](portfolio-timeline-20261027.md). Results are in the [README findings](../README.md#findings) and `reports/`. Earlier versions of this file, with dated narratives of closed studies, are in git history.

## Where the project stands (October 27)

| Milestone | State | Evidence |
| --- | --- | --- |
| M0 studio and routing comparison | Done | [routing report](../reports/studio-routing-20261027/summary.md) |
| M1 first-use install and browser | Done | [first use](../reports/studio-first-use-20261027/summary.md), [browser](../reports/portfolio-browser-20261027/summary.md) |
| M2 and M3 long-video path, generated real-model run | Done | [operational run](../reports/long-video-operational-20261027/summary.md) |
| M4 natural-video study (Ego4D NLQ) | **Prepared; waiting on access** | [proposal](long-video-natural-study-proposal-20261027.md), [study path](nlq-study-path.md), [harness design](nlq-execution-harness-design-20261027.md), [harness](../reports/nlq-harness-20261027/summary.md), [real-model smoke runs](../reports/nlq-harness-smoke-20261027/summary.md) |
| M5 replay and comparison views | Done for available evidence | [replay](long-video-replay.md), [policy comparison](../reports/policy-comparison-20261027/summary.md) |
| M6 paper, talk and final package | Next after M4 (or its feasibility closure) | [current paper](../output/pdf/bounded-feedback-recovery-20261027.pdf), [slides](../output/pdf/studio-routing-presentation-20261027.pdf), [narration](studio-presentation-script-20261027.md) |

## Optional research continuation

1. **When Ego4D access arrives** (agreement signed October 27; a status inquiry was sent November 17; check the existing request at [Lab22](https://www.lab22.ai/ego4d) before acquiring anything), follow this sequence. Each step's tooling exists and is tested:
   1. Download annotations only (`ego4d` 1.7.3 in `.venv-ego4d`; benchmark `EM`, version `v2_1`; [CLI receipt](../reports/ego4d-cli-prep-20261027/summary.md)).
   2. Run `nlq_study.py schema-report` and check the aggregate structure. Change a rule only before the freeze, and only from aggregate structure.
   3. Freeze with `prepare`, publish the 100-row screening table, then download eligible clips with `download-plan`.
   4. Run the quality-blind 3-source scout with its own activation against the owner's fixed **4 h main-run maximum**, using the max-based projection and the 60%-of-ceiling rule. If it projects past the cap, close at feasibility; never shrink the cohort or raise the cap.
   5. Run the main harness, then `plan` → `lock` → `score`, then report and get an independent review.
2. **After M4,** integrate its result into the paper and talk, export the M4 comparison view for real sources, and refresh the source package.
3. **Human work,** in parallel: authorship and claims review, and the timed recording (the script fits in 3 minutes).

## Standing constraints

- All completed studies are closed. That includes the failed learned-readout family, the internal 24, development 38, reserved confirmation 120 and the 70-source fitting cohort. Do not refit, redraw, tune or rescore them, and do not reuse their activations.
- No participant answers or browser storage. The human-study checkpoint is a separate, explicitly requested task ([checkpoint](checkpoint-human-review.md)).
- A negative or infeasible M4 result is a valid outcome: report it and move to M6, without tuning, cohort changes or cap increases.
