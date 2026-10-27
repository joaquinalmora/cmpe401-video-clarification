# Matched intended-occurrence learning — October 23, 2026

**Complete, verified negative result. Stop this recipe; confirmation remains closed.** Astra approved this separately frozen comparison after the real support/headroom audit passed. The new stage used only local verified caches from94 TRAIN sources (188 paired episodes) and38 development sources (76 paired episodes). No source/query/intent change, media work, confirmation processing or participant access occurred.

| Method | Total hits /228 seed-episodes | Success | Mean IoU |
| --- | ---: | ---: | ---: |
| Original ranking (deterministic repeated across seeds) |69|30.263%|0.281977|
| Original same-answer filtering |144|63.158%|0.587091|
| Frozen crop pooling |135|59.211%|0.547512|
| Matched answer-zeroed anchor, raw |69|30.263%|0.281977|
| Matched anchor + independently selected filter |144|63.158%|0.587091|
| **Raw learned feedback — primary** |**70**|**30.702%**|**0.275333**|
| Filtered learned feedback — secondary |144|63.158%|0.587091|
| Raw learned feedback with swapped answers |70|30.702%|0.275337|

The denominator represents the same76 development episodes across three paired seeds, not228 independent cases. Outcomes average the two intents within source and then seeds. Both paired inputs share the same video/query/anchor and differ only in response; the control preserves those anchor features and zeros only answer bits.

All four prespecified advancement conditions failed. The strongest comparator remained simple filtering;20%remaining-error reduction required70.526% success (at least161/228 total hits), versus the observed70/228. Mean IoU declined relative to the comparator; paired-seed hit differences against each seed's stronger raw/filtered anchor control were−24,−25,−25. Truthful-versus-swapped raw hit advantage was zero, below5percentagepoints. The secondary filter tie cannot rescue a failed primary. This does not demonstrate incremental learned feedback benefit.

The primary source-paired conditional95% bootstrap interval versus strongest control was−41.23to−23.68percentagepoints for success and−0.3763to−0.2478 for mean IoU. These condition on the selected pipeline and do not refit selection; they are not confirmation uncertainty. Among23 originally correct development episodes (69 seed-episode trials), the selected raw feedback harmed7. Filtering was selected at epoch0 for all six fits; raw anchor also selected epoch0 throughout. Raw feedback selected epochs2/0/0 for seeds551/552/553. Report the complete twelve-epoch histories rather than mistaking selected epoch0 for unexecuted fitting.

Six fits completed **13,536 updates**, using matched initial parameters and episode order,12epochs and182,596 trainable adapter/head parameters. Gradient, frozen-base, answer-bit isolation, raw-anchor swap-invariance and exact selected-checkpoint reload checks passed. The main stdlib verifier independently reconstructed selected intervals/metrics/tie rules/strongest comparator and gate from cached JSON. Source/input/checkpoint/output hashes were checked after execution. The original frozen localizer remained unchanged.

Worker time was **107.371seconds**, peak sampled process-tree RSS **415.826MB**, CPU2. Full new-family charge was **452.371/1,800seconds**:300seconds conservative setup/QA,107.371worker and45report reserve. Cleanup was clean and unforced; the three recorded supervisor/worker/guard identities have no matching live process. No follow-up job or automatic restart remains.

This cohort solved the previous study's missing directional support and unattainable fixed gate: all three responses were represented and the remaining-error target was attainable. The negative outcome therefore limits this particular adapter/optimization/selection recipe on annotation-conditioned intended-occurrence disambiguation. It does not rule out every feedback architecture, establish a performance ceiling, or demonstrate human benefit. More time alone does not justify retuning this recipe on the same development outcomes.

[Verification](verification.json) · [Independent Astra reconstruction](independent-review.json) · [Prospective protocol](../../docs/intent-learning-execution-20261023.md) · [Support/control audit](../intent-audit-20261023/summary.md) · [Current handoff](../../../HANDOFF.md)
