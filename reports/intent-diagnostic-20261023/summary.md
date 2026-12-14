# TRAIN-only answer-conditioned capacity — October 23, 2026

**The fixed diagnostic completed and established partial capacity: 1 of 4 paired TRAIN sources was fully resolved.** This explains a limitation of the response mechanism; it is not a new held-out performance result and does not rescue the failed development comparison.

| Fixed final-epoch outcome | Truthful hits /8 | Swapped hits /8 | Fully resolved source pairs /4 | Truthful mean IoU |
| --- | ---: | ---: | ---: | ---: |
| Matched answer-zeroed anchor |4|4|0|0.495523|
| Response-conditioned feedback |5|3|1|0.606336|

The first four informative TRAIN sources in the original frozen 400-source order were selected before loading their predictions, without correctness/loss/category balancing or replacement. Both original intents/query/clip/shown-window choices were retained. Their answers were 2 earlier / 4 overlap / 2 later. The parent verified and parsed the mixed original TRAIN/development provenance receipt solely to extract these four predetermined records; it performed no development metric/selection. The worker received only separate TRAIN method inputs, supervision and selected cache/prediction descriptors. It denied unselected output/data and network access before input validation. No development/confirmation evaluation or participant processing occurred.

Both arms used the original frozen localizer, fresh identical 182,596-parameter adapter/heads, seed 641 and 200 fixed epochs. Every epoch retained both targets: 8 updates per arm, 3,200 total. The schedule/objective/optimizer matched the prospective protocol; final epoch 200 was the sole endpoint. Snapshots 0/1/10/25/50/100/200 were explanatory learning curves, never selection opportunities. No extension, new seed or second configuration followed.

The resolved source was `FbIuv7yPoFc`: truthful target IoUs 0.979048/0.947383, with a 36.05-second start and 35.33-second end displacement between answers. The other three sources retained only one correct target each. The anchor returned an identical interval across each source's two answers. Swapped predictions exactly reproduced the other member's truthful output. Because the targets are separated, one invariant prediction cannot solve both targets at IoU≥0.5; one resolved pair is therefore constructive evidence that this architecture can learn answer conditioning on that pair. It did not memorize all four pairs. Truthful/swapped outcomes are mechanically related here, not independent statistical tests.

First-to-last mean epoch loss fell 1.142449→0.197706 for the anchor and 1.142462→0.233380 for feedback. Feedback answer-column gradients were nonzero (maximum norm 0.261047), with absolute weight change 6.794846. Anchor answer-column gradients/change were zero in this execution; weight decay could move such weights in other executions, so parameter movement alone would not establish response use. Matched initialization/order/parameter count, frozen-base/evaluation/gradient boundaries, feature-bit isolation, target-argument refusal and exact final-checkpoint reload passed. The original base digest remained unchanged.

The stdlib cached verifier reconstructs all 14 snapshots, raw IoUs/hits/resolved pairs, swaps/anchor invariance, orders, fixed final endpoint and worker-owned artifact hashes. Gradient/base/reload claims remain live execution receipts corroborated by source/hashes rather than tensor recreation by that verifier. All 67 source / 11 input bindings and 27 stage artifact hashes were rechecked. Three recorded supervisor/worker/guard identities had ended; activation replay was refused.

Worker time 24.513 seconds, peak sampled process-tree RSS 391.873 MB, CPU 2. Full new-family charge 234.513/600 seconds includes 180 QA and 30 reporting. Cleanup was clean/unforced and ledger idle. Ten synthetic process checks plus 62 required regressions passed before freeze; nested-target, empty-integrity and pre-access worker-boundary failures were first reproduced and then fixed before activation.

The explanatory conclusion is narrow: the adapter's response path is trainable on at least one fixed pair, but the tested schedule neither fully memorizes this tiny cohort nor establishes generalization. The prior 94 TRAIN / 38 development study remains negative (30.7% versus 63.2% filtering), and confirmation stays closed. The diagnostic stops after this report.

[Verification](verification.json) · [Independent Astra reconstruction](independent-review.json) · [Prospective protocol](../../docs/intent-train-diagnostic-20261023.md) · [Original failed comparison](../intent-learning-20261023/summary.md) · [Current project summary](../../docs/submission-checklist.md)
