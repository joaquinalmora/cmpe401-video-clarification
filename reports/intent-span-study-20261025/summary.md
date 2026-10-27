# Direct answer-conditioned span selection — October25,2026

**The new formulation improves observed tiny-TRAIN answer conditioning, but fails its complete-capacity gate. No development or confirmation assessment followed.** The fixed lattice feasibility stage passed; the separately frozen model test resolved3/4pairs against0/4for its matched answer-zeroed control. This is training capacity, not generalization or a SOTA result.

## What changed and why

The [prior TRAIN candidate audit](../intent-candidate-headroom-20261025/summary.md) found59of78filtererrors had no correct originalproposal. A ranker restricted to those proposals could not repair them. The new answer-independent bank adds every interval on the fixedtwo-second grid plus exact finalduration to the originaltenproposals (deduplicated; maximum2860). Annotation targets never enter bank construction.

Across all94informativeTRAINsources/188episodes, a privileged oracle found exact target intervals in the expanded bank:188/188episodes,94/94pairs,meanIoU1.0,includingall59previouslyuncoverederrors. Strict answer-compatible coverage was also188/188. The prespecified170episode/80pair/eightdiagnostic-episodefloors passed. Perfect coverage reflects the exhaustive bank and annotation/grid alignment, **not successful prediction**; selecting the correct interval among thousands remains unresolved.

The new model pools existing frozenCLIPfeatures over each interval, combines query interactions and shown-relative geometry, then scores candidates with a32unitMLP and direct response-specific heads. No CLIP/Moment-DETR forward or pretrained checkpoint load occurred. Caches lack exact timestamps, so this new representation explicitly uses uniformbins across declared clipduration. Supervision is uniform over all intervals reachingIoU0.5, optimized with paired listwise cross-entropy.

## Fixed final-epoch TRAIN results

| Arm | Truthful hits /8 | Both intents solved /4 | Mean IoU |
| --- | ---: | ---: | ---: |
| Matched answer-zeroed selector |3|0|0.298422|
| Direct response-conditioned selector |7|3|0.758144|

Same firstfourinformativeTRAINsources as the earlier diagnostic; seed701,200fixedepochs,49,764parameters,1600total source-pair updates. Both arms had identical initialization and order; only the response-head contribution was zeroed in the control. Exact paired swaps, control invariance, nonzero response gradients, unchanged cached features, target-free method/model interfaces and final-checkpoint reload passed.

The primary gate required4/4fullysolvedpairs at finalepoch200;3/4fails. One intended interval in source`I0DX-dCN9DM` remained atIoU0.142857 while its paired interval was correctly retrieved. It had63positive bank intervals under the fixed objective, so absence of an acceptable proposal does not explain this remaining TRAIN failure. The recorded feedback snapshots at0/1/10/25/50/100/200 had0/0/6/4/4/3/7hits and0/0/2/1/0/0/3solvedpairs. These are descriptive curves, never alternate selection opportunities.

The earlier residual-adapter diagnostic solved1/4pairs and5/8targets. The new3/4and7/8outcome is a descriptive change on the same sources, **not a controlled isolation of architecture effects**: representation, objective, seed, trainable parameter count and update unit differ. Neither result is held-out improvement. This fixed selector formulation stops without extraepochs,seeds,schedulechanges or development advancement. A materially different research question may be reviewed prospectively; the failed gate must remain recorded.

## Verification, resources and reproduction

[16 process E2E checks](e2e.json) include actual synthetic200epochtraining, exact swaps/reload, independent known grid endpoints including fractional finalduration, information/split/query/pair refusals, uncovered target, artifact tampering and consumed replay. [62 required regressions](regression.json) passed. The first integration attempt exposed inclusion of a mutable supervisor progress file in worker-owned hashes; the fixed reporter binds an explicit complete list of its own artifacts. Failed synthetic attempts remain preserved.

[Independent reconstruction](independent-verification.json) regenerated all94target-free banks without importing project implementation, checked all188oracle selections and14snapshots/224truthful-and-swapped intervals, target/pair metrics, artifact hashes and source/input/parent bindings. It verified allfour recorded supervisor/worker identities ended byPIDandcreationtime. Checkpoint bytes were hashed independently; exact reload was checked by the execution worker, without an extra independent model forward. [Verifier source](independent_reconstruction.py) requires ignored local artifacts and writes a new receipt; preserve the existing receipt for reproduction.

[Coverage completion](coverage-completion.json):0.745worker/controller seconds,36.487MBpeak sampledRSS,90.745/120chargedseconds. [Capacity completion](capacity-completion.json):6.114worker/controller seconds,403.472MBpeak sampledRSS,216.114/600chargedseconds. Both useCPU2,cleanunforcedcleanup,idleledgersandconsumedactivations. ConservativeQA/reporting reserves are included; no cap/cutoff was reset. [Worst-case synthetic timing](synthetic-timing.json) remains QA estimation, separate from measured production.

[Prospective protocol and commands](../../docs/intent-span-study-20261025.md) · [Coverage details](coverage-results.json) · [Capacity details](capacity-results.json). Raw feature caches/checkpoints/ledgers remain ignored local assets. Source-only export does not provide them. All original400-source choices/denominators and closed development/confirmation/final/participant boundaries remain preserved.
