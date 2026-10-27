# Three-minute presentation draft — October 23, 2026

Reconciled with the [six-page October 23 paper](../output/pdf/selective-clarification-review-20261023-scoped.pdf), October 19 negative comparisons and October 20 resource-only evidence. The [earlier narration](presentation-script-20261017.md) is preserved. This is a narration/storyboard draft; actual speaking time and recording remain unmeasured.

| Target time | Visual | Message |
| --- | --- | --- |
| 0:00–0:20 | Title and explicitly synthetic/cached public illustration | A video can contain the right event while search returns the wrong interval |
| 0:20–0:50 | Paper pipeline | Frozen CLIP/localizer, trained compact policy, annotation boundary |
| 0:50–1:25 | Policy table | 83 direct; 93 learned/26 questions; 96 gap/45 questions, stronger utility |
| 1:25–1:55 | Negative-result table | Candidate replication fails; semantic reranking 346 vs 357 |
| 1:55–2:30 | Feedback and headroom | 90% vs 90.333%; no directional development corrections; unattainable gate |
| 2:30–3:00 | Resource-only pilot and limits | Eight sources, no new quality result; strong controls and honest uncertainty |

## Narration

Finding a moment in a video is different from finding the video itself. My project asks when a search system should offer one clarification choice instead of returning only its first interval.

The pipeline runs locally. Frozen CLIP features feed a released Moment-DETR localizer. A compact trained policy uses prediction scores, gaps, widths and overlaps to decide whether to ask. Annotation references create training labels, but never enter that decision or the question shown to a person.

I distinguish a correct first result, a repairable miss, and an event absent from every offered choice. An ideal simulated answer can repair the second case. It does not measure whether people understand the previews or find the interruption worthwhile.

On a frozen one-hundred-source comparison, direct search matched eighty-three cases. The learned policy matched ninety-three with twenty-six questions. A simple score-gap rule matched ninety-six with forty-five questions and had higher utility at the declared question cost. The learned policy was not the strongest comparator.

Later experiments strengthened that caution. A cheap candidate-replacement pilot gained four matches, but unchanged-method replication lost one net match. Semantic reranking produced three hundred forty-six hits against the original three hundred fifty-seven on reused development sources.

Learned categorical feedback reached ninety percent, versus ninety point three three three percent for ordinary adaptation plus filtering. Development had overlap and unsure responses, but no earlier or later corrections. The unsure bypass also made its advancement gate unattainable. That limits the failure's interpretation; it does not rescue a positive result.

A new intended-occurrence design fixes two annotated moments before predictions. Its eight-source pilot established preliminary processing cost only. Informative support and cheap-control headroom remain unmeasured, and confirmation stays reserved.

My contribution is a reproducible investigation with trained components, strong controls and retained negative findings. Small samples, upstream exposure and ideal answers limit generalization. Actual human benefit remains unmeasured.

Narration: **306 words**; at 130–145 words/minute, approximately 2.11–2.35 minutes before pauses. Actual delivery must be rehearsed.

## Evidence and recording

Use saved figures/tables from the paper and reports: [policy](../reports/policy-followup-v2/summary.md), [replication](../reports/clip-fallback-replication-20261015/summary.md), [reranking](../reports/reranker-nested-20261019/summary.md), [feedback interpretation](../reports/feedback-study-20261019/interpretation.md), [resource-only pilot](../reports/intent-resource-20261020/summary.md). Policy hits, candidate coverage, development retrieval and resource throughput have different endpoints; retain their labels on visuals.

Use a synthetic or previously exposed cached public illustration, separate from participant tasks. No new inference, final scoring or participant/browser access is needed for recording. Rehearse aloud with transitions, shorten if necessary, then record and verify a three-minute file. Final author wording, recording, publication and submission remain human actions.
