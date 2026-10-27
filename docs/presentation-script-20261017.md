# Three-minute presentation draft

Dated narration based on the October 15–17 review paper and reports; it predates the October 19–20 extensions. Update the selected scientific account through [the submission checklist](submission-checklist.md) before recording. This is a narration/storyboard draft, not a recorded presentation. Actual read-aloud timing remains unmeasured. Review authorship and wording before recording; no actual human response is invented.

| Target time | Visual | Message |
| --- | --- | --- |
| 0:00–0:20 | Title and a previously exposed public/synthetic video example | Within-video moment search; why one result can fail |
| 0:20–0:50 | Paper pipeline diagram | Frozen features/localizer, small trained policy, references only for supervision |
| 0:50–1:10 | Three outcome categories | Repair opportunity differs from human usefulness |
| 1:10–1:50 | Frozen100-source policy table |83direct;93learned/26questions;96fixedgap/45questions; utility cost0.05 |
| 1:50–2:30 | Pilot and replication counts |122→126then123→122; retain failure, no promotion |
| 2:30–3:00 | Limitations and takeaway | Mixed adaptation, strong baselines, exposure, human benefit unmeasured |

## Narration

Finding a moment in a video is different from finding the video itself. My project asks when a search system should offer a clarification choice instead of returning only its first result.

The pipeline runs locally. Frozen CLIP features feed a released Moment-DETR localizer. A small trained policy then uses prediction scores, gaps, interval widths and overlaps to choose whether to ask. References create training labels, but never enter that decision or the question shown to a person.

I kept three cases separate: the first result is already correct; an alternative could repair it; or none of the offered choices matches the annotation. The policy learns the middle case. This is an ideal-answer opportunity, not a measurement of whether a person understands the question.

The first development set had no repairable failures, so selecting never ask was reasonable there. I then froze the fitted model and selected thresholds on new development sources before a separate one-hundred-source evaluation.

Under ideal simulated answers, direct search matched eighty-three cases. The learned policy matched ninety-three with twenty-six questions. But a simple score-gap rule matched ninety-six and had higher utility at the declared question cost. The learned rule was not the strongest baseline. A later nested diagnostic did not reverse that result.

I also tested whether CLIP could cheaply replace a weak third interval while preserving the first two choices. A pilot gained four matches out of one hundred twenty-eight. I kept the method fixed and replicated it on another one hundred twenty-eight sources. That time it lost one net match. I retained the failure and stopped the variant instead of selecting another seed.

A tiny localizer adaptation also gave mixed results: one more first-choice match on thirty sources, but slightly worse average overlap.

The main lesson is that more training or a positive pilot does not automatically make interaction better. Strong simple baselines, source separation, frozen evaluation and replication changed the conclusion. The system is reproducible local feasibility work. Actual human benefit remains unmeasured and would require real choices, effort and harmful-switching observations.

Narration word count: **339**. At125–145words/minute, uninterrupted reading is approximately2.34–2.71minutes; pauses and screen transitions must be rehearsed within the three-minute target.

## Demonstration and recording notes

Use a cached historical/public or synthetic demonstration, separate from the preserved participant study. Do not open the fresh human-review tasks, reveal their correctness, clear browser storage, or answer for the participant. Label an illustration/synthetic example explicitly. The numerical result slide comes from saved reports; no live final inference is needed.

The existing reference-free local command is `.venv/bin/python run.py predict --video /absolute/path/to/clip.mp4 --query "A person picks up a bag"`. It performs model inference and supports approximately150seconds; do not run it during another heavy job or present illustrative output as an evaluated outcome. An eventual live demonstration requires its own bounded session and must not overlap other heavy work. Recorded metrics remain the saved results regardless of demonstration behavior.

Use [the October 17 review paper](../output/pdf/selective-clarification-review-20261017.pdf), [frozen policy table](../reports/policy-followup-v2/summary.md), [negative replication](../reports/clip-fallback-replication-20261015/summary.md) and [metric-definition clarification](../reports/metric-definition-clarification-20261015.md). Recording, choosing final author details and submission remain human actions.
