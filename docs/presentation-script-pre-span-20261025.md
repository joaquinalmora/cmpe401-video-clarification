# Three-minute presentation draft — October 23, 2026, completed intent study

Reconciled with the [six-page paper](../output/pdf/selective-clarification-review-20261023-diagnostic.pdf). The [pre-intent October 23 draft](presentation-script-pre-intent-20261023.md) and [October 17 narration](presentation-script-20261017.md) remain preserved. This is a narration/storyboard; actual delivery time and recording remain unmeasured.

| Target time | Visual | Message |
| --- | --- | --- |
| 0:00–0:25 | Title and synthetic/cached public example | Finding an interval; asking and using one answer |
| 0:25–0:55 | Paper pipeline and policy table | Frozen encoders; 83 direct, 93 learned/26 questions, 96 gap/45 questions |
| 0:55–1:20 | Earlier negative studies | Failed replication and stronger cheap controls |
| 1:20–1:50 | Frozen cohort/dispositions and audit table | 400 sources; 94 TRAIN/38 development; informative answers and headroom |
| 1:50–2:35 | Matched-learning results | 30.7% raw learned versus63.2% filter; answer-swap hit count unchanged; gate failed |
| 2:35–3:00 | Limits and takeaways | Stop recipe, preserve confirmation, no human-benefit/SOTA claim |

## Narration

Finding a moment in a video is different from finding the video itself. My project asks when a search system should ask one clarification question, and whether a small learned model can use the answer.

The pipeline runs locally. Frozen CLIP features feed a released Moment-DETR localizer. A compact trained policy decides whether to offer retrieved alternatives. Annotation references provide supervision but remain outside the policy inputs and displayed question.

On a frozen one-hundred-source comparison, direct search matched eighty-three cases. The learned policy matched ninety-three with twenty-six questions. A simple score-gap rule matched ninety-six with forty-five questions and had higher utility at the declared question cost. These are ideal simulated answers, not measured human benefit.

Later experiments tested stronger controls. A candidate-replacement pilot gained four matches, but unchanged-method replication lost one net match. Semantic reranking also lost hits. An initial categorical-feedback experiment tied or underperformed filtering, but lacked directional corrections and had an unattainable gate. That limitation motivated a new intended-occurrence study.

I froze four hundred sources before predictions, without redrawing failed cases. The audit found ninety-four informative training sources and thirty-eight development sources, including earlier, later and overlap answers. Simple filtering reached sixty-three point two percent success; crop re-localization reached fifty-nine point two percent. Enough errors remained to test learning.

The matched comparison kept the same shown interval and features in both models, removing only answer bits from the control. Six fits completed twelve epochs each across three paired seeds. Raw learned feedback reached thirty point seven percent, versus sixty-three point two percent for filtering. Swapping answers left its hit count unchanged. Filtered learned feedback only tied the cheap control. Every advancement condition failed, so the recipe stopped and confirmation remains closed.

A separate training-only diagnostic then learned both intended intervals for one of four paired sources. That shows limited answer conditioning, without changing the negative development result.

The contribution is a reproducible investigation with trained components, explicit information boundaries, strong controls and retained negative findings. Annotation-defined intent, upstream model exposure and development selection limit generalization. The result does not rule out every feedback model, establish a performance ceiling or demonstrate benefit to people.

Narration: **355 words**; approximately 2.45–2.73 minutes at130–145words/minute before pauses. Rehearse actual delivery with transitions to fit three minutes.

## Evidence and recording

Use saved paper/report tables: [policy](../reports/policy-followup-v2/summary.md), [replication](../reports/clip-fallback-replication-20261015/summary.md), [reranker](../reports/reranker-nested-20261019/summary.md), [earlier feedback](../reports/feedback-study-20261019/interpretation.md), [intent audit](../reports/intent-audit-20261023/summary.md), [matched learning](../reports/intent-learning-20261023/summary.md), [TRAIN-only diagnostic](../reports/intent-diagnostic-20261023/summary.md). The38development sources supply76paired episodes across3seeds, not228 independent observations. Policy success, candidate coverage and intended-occurrence retrieval have different endpoints; keep their labels.

Use a synthetic or previously exposed cached public illustration, separate from participant tasks. Rehearse aloud, record and verify the three-minute file. Final author wording and actual recording remain; publication/submission require separate instructions.
