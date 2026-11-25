# Video project: deliverable checklist

Self-defined project, 40% of the course grade, due December 13, 2026. Solo, with the scope and trained component approved by the professor. The rubric gives the report 20 points, the video 15 and the repository 5 ([report plan](report-plan.md)). Open actions, owners and deadlines are in the [course handoff](../../HANDOFF.md#submission-to-do).

| Deliverable | Current version | Remaining |
| --- | --- | --- |
| Report (4–6 pages, double column) | [Overleaf project](https://www.overleaf.com/project/6b06003134d533e229601a6f), source in [`paper/main.tex`](../paper/main.tex): *Finding the Moment*, 4 pages, all required sections | Owner review of claims, voice and the two newest references |
| Three-minute video | [Slides](../output/pdf/finding-the-moment-presentation-20261124.pdf) ([source](presentation/finding-the-moment-20261124.tex)) and [script](presentation-script-20261124.md), 356 words | Owner rehearsal and recording; check the file plays |
| Repository | This repository: [README](../README.md), reports, protocols and process tests | Owner decision on grader access (currently private); tag the submitted version |

## Evidence behind the report

| Result | Report |
| --- | --- |
| Interactive system with model-free replay | [Method and replay guarantees](studio-method-and-replay.md) |
| Routing comparison: 43 / 83 / 83 / 79 of 140 | [Routing result](../reports/studio-routing-20261027/summary.md) |
| CLIP grounding heads, first test cohort: frames add +0.008 (CI crosses zero) | [Grounding study](../reports/nextgqa-grounding-20261121/README.md) |
| Video-language models, second test cohort: Time-R1 0.320 mean IoU | [Test result](../reports/nextgqa-vlm-20261124/test-result.md) and [development](../reports/nextgqa-vlm-20261124/README.md) |
| Earlier learned-feedback studies (negative, closed) | [Working report](academic-report.md) |

## Preserved earlier versions

The October 27 paper ([PDF](../output/pdf/bounded-feedback-recovery-20261027.pdf), [source](paper/bounded-feedback-recovery-20261027.tex)), slides ([PDF](../output/pdf/studio-routing-presentation-20261027.pdf)) and [script](studio-presentation-script-20261027.md) stay in the repository as earlier candidates.

## Not required

Actual human benefit is not measured; the [optional human-study checkpoint](checkpoint-human-review.md) is not a blocker for model and simulator claims. Every closed cohort, consumed activation and stopped study family stays closed.
