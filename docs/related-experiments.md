# Earlier studies and demos

[December paper and results](submission-checklist.md) · [Interactive search demo](quickstart.md)

## Earlier studies

Before the grounding experiments, I tested whether changing the candidate list or the way I ranked clips helped recover missed moments.

| Study | Outcome | Report |
| --- | --- | --- |
| Localizer adaptation | First-choice matches 16 → 17 of 30; mean IoU slightly lower | [Mixed](../reports/localizer-comparison-v1/metrics.json) |
| Learned question policy, 100 sources | Learned 93 matches with 26 questions; a fixed gap rule 96 with 45 | [Simple rule wins](../reports/policy-followup-v2/summary.md) |
| Extra CLIP-guided candidate | Coverage 122 → 126 of 128, then 123 → 122 on replication | [Did not replicate](../reports/clip-fallback-replication-20261015/summary.md) |
| Semantic reranker, 399 sources | Original 357 hits, learned 346 | [Stopped](../reports/reranker-nested-20261019/verification.json) |
| Learned feedback, six paired fits | 90% hit rate vs 90.3% for ordinary adaptation with or without filtering | [No gain in hits](../reports/feedback-study-20261019/completion.json) · [Independent review](../reports/feedback-study-20261019/independent-review.json) |
| Intended-occurrence learning, six fits | 30.7% vs 63.2% for filtering | [Negative](../reports/intent-learning-20261023/verification.json) |
| Certified readout, internal assessment | 3 of 48 hits vs 30 of 48 for the crop control | [Negative, family stopped](../reports/intent-internal-assessment-20261026/metrics-summary.json) |

The [December paper and source](../paper/README.md) cover the later studies.

## Other demos

**Ask a question and play the evidence.** Download the HTML files and open them in a browser. Try the [public rabbit-footage demo](../evidence_qa/reports/mdn-rabbit/answer.html) or ask [which recipe step happened out of order](../reports/evidence-qa-20261118/recipe.html). [Evidence player details](../reports/evidence-qa-20261118/README.md)

**Compare two attempts at the same task.** Give it two screen recordings and it finds the lasting differences, even when they run at different speeds. [Failed shipment demo](../workflow_recordings/failed-save.html) · [Choose an attempt](../workflow_compare/reports/repeated-attempt.html) · [Compare one field](../workflow_recordings/channel-field.html) · [Results and limits](../workflow_recordings/README.md)

[![Two dispatch recordings at the moment one confirms a shipment and the other puts it on hold](../workflow_recordings/failed-save.png)](../workflow_recordings/README.md)
