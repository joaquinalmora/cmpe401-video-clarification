# Three-minute presentation draft — October25,2026

Current narration reconciles completedOctober25TRAINdiagnoses. The [October23six-pagepaper](../output/pdf/selective-clarification-review-20261023-diagnostic.pdf) remains a historicalsnapshot awaiting these laterfindings; [pre-span narration](presentation-script-pre-span-20261025.md) is preserved. Deliverytime andrecordingremainunmeasured.

| Target time | Visual |
| --- | --- |
|0:00–0:25|Problem and target-free pipeline|
|0:25–0:50|Policy comparison and ideal-answer caveat|
|0:50–1:10|Earlier negative studies and design correction|
|1:10–1:50|Frozen400-source audit and failed matched learning|
|1:50–2:40|Proposal coverage,3/4capacity andseparate4/4readoutwitness|
|2:40–3:00|Limits and open optimization question|

## Narration

Finding a moment in a video is different from finding the video itself. My project asks when a search system should ask one clarification question, and how a learned model can use the answer.

The pipeline combines frozen CLIP features, a released Moment-DETR localizer and small trained components. Annotation targets provide supervision but stay outside method inputs and displayed questions.

On a frozen one-hundred-source comparison, direct search matched eighty-three cases. The learned policy matched ninety-three with twenty-six questions. A simple score-gap rule matched ninety-six with forty-five questions and higher utility at the declared cost. These are ideal simulated answers, not measured human benefit.

Stronger controls changed the story. Candidate expansion failed replication, semantic reranking lost hits, and an early feedback study exposed missing directional answers and an unattainable advancement gate.

I then froze four hundred sources without redrawing failures. Ninety-four training and thirty-eight development sources supplied informative earlier, later or overlap answers. Filtering reached sixty-three point two percent development success; frozen crop re-localization reached fifty-nine point two percent.

Six matched fits tested answer-conditioned adaptation. Raw learned feedback reached thirty point seven percent, while swapping answers left its hit count unchanged. Filtered feedback only tied filtering. Every advancement condition failed, so that recipe stopped and confirmation stayed closed.

Further work investigated the mechanism. On training data, fifty-nine of seventy-eight filtering errors lacked any correct original proposal. I added an exhaustive, target-free two-second interval bank. Its perfect oracle coverage is candidate support, not prediction accuracy.

A new direct answer-conditioned selector solved three of four training pairs, versus zero for its matched answer-zeroed control. It failed the declared four-pair gate. A separate linear optimization then resolved all four pairs with the hidden representation frozen, demonstrating available training capacity. That does not rescue the failed gate or establish generalization; optimization and objective alignment remain research questions.

The contribution is a reproducible investigation with trained components, explicit information boundaries, strong controls and retained failures. Annotation-defined intent, upstream model exposure and reused development data limit the conclusions. Human benefit and state-of-the-art performance remain unestablished.

Narration: **338words**. Rehearse actualspeech/transitions; wordcountalone doesnotverifythree-minute delivery.

## Evidence and recording

[Policy](../reports/policy-followup-v2/summary.md) · [Intentaudit](../reports/intent-audit-20261023/summary.md) · [Negativelearning](../reports/intent-learning-20261023/summary.md) · [Candidateheadroom](../reports/intent-candidate-headroom-20261025/summary.md) · [Newselector](../reports/intent-span-study-20261025/summary.md) · [Lossdiagnosis](../reports/intent-loss-diagnostic-20261025/summary.md) · [Readoutwitnessandprotocoldeviation](../reports/intent-readout-probe-20261025/summary.md). The38developmentsourcesyield76paired episodes repeatedacrossthree seeds, not228independentobservations. The3/4TRAINcapacitygate remainsfailed despite the separate optimizationwitness.

Use synthetic or previouslyexposedcachedpublicillustrations,separatefromparticipanttasks. Rehearse,measureandrecordthree minutes. Actualhumanbenefit,SOTAandheldoutimprovementfromtheOctober25methodsarenotclaimed. Publication/submissionstillrequireseparateinstructions.
