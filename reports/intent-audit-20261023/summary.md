# Intended-occurrence information and cheap-control audit — October 23, 2026

**Complete and offline-verified. The support/headroom gate passed; no learned fitting or confirmation was activated.** The terminal run retained the fixed400-source plan and processed all197 permitted annotation-eligible TRAIN/development sources without download/prediction failures or replacement. Both truthful intents produced264 crop episodes across132 informative sources.

| Control | Development hits /76 episodes | Success | Mean IoU |
| --- | ---: | ---: | ---: |
| Original ranking |23/76|30.263%|0.281977|
| Same-feedback filtering |48/76|63.158%|0.587091|
| Original-plus-frozen-crop pooling |45/76|59.211%|0.547512|

Both episodes are averaged within each of38 source groups; each source has equal weight. Filtering is the globally strongest cheap control under the frozen success/mean-IoU/tie rule. This is not a per-source oracle. The crop control did not beat filtering; retain all outputs without changing it.

Informative support is **94 TRAIN sources and38 development**, exceeding the80/30 floors. Development responses include25 earlier,18 later and33 overlap episodes. **22 development sources** have at least one remaining error under filtering, exceeding the10-source floor. The400-source screening denominator remains132 informative,65 coincident-answer,83 without an eligible pair and120 confirmation uninspected. There were no missing predictions. No query/pair/source was redrawn.

Charged family time was **1,528.120 /2,400 seconds**:600seconds conservative setup/QA,875.305seconds original collection,7.815seconds crop execution and45seconds ending/report reserve. Peak sampled process-tree RSS was1.547GB; media payload was2.243GB. Both worker receipts report clean unforced cleanup;379 recorded supervisor/worker/guard identities were checked and none remains live with its recorded creation time. The core cached verifier passed all recorded media/cache/prediction/crop-selection/ledger bindings without new model calls.

This establishes support and remaining errors for the conditional simulator study. It does not establish learned benefit, human benefit, natural-query prevalence or statistical power. The cheap-only prospective20%remaining-error target is70.526% success; a stronger matched adaptation control can raise that target. The next useful step is Astra's review and a separately implemented/tested/frozen matched learned-feedback versus answer-zeroed-anchor comparison. Confirmation remains closed. Existing negative branches and historical final assessments are unchanged.

[Machine-readable verification](verification.json) · [Execution amendment](../../docs/intent-audit-scoped-execution-20261023.md) · [Current project summary](../../docs/submission-checklist.md)
