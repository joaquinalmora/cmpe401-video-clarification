# Frozen candidate headroom — October 25, 2026

**Complete TRAIN-only diagnosis; no new model was fitted.** All94 informative TRAIN sources and188 paired episodes retain the frozen400-source plan, original targets, queries and ten proposals. No source was redrawn. Development/confirmation outcomes were not scored.

| Selection or diagnostic | Hits /188 | Success | Both intents covered /94 | Mean IoU |
| --- | ---: | ---: | ---: | ---: |
| Original rank one |60|31.915%|0|0.286526|
| Unchanged categorical filtering |110|58.511%|27|0.519747|
| Best of original ten, privileged oracle |129|68.617%|40|0.611941|
| Best compatible proposal, privileged oracle |127|67.553%|38|0.599051|

The oracle rows use target coordinates to measure candidate coverage. They are diagnostic ceilings, **not deployable methods or learned performance**. The compatible oracle requires the proposal's temporal relation to the shown interval to match the truthful answer; an empty compatible pool has zero coverage. Exact original rank breaks oracle ties.

Of78 filtering errors,19 are repairable by selecting another original proposal;59 (75.64%) have no proposal reaching IoU0.5. Only17 errors are repairable under strict answer compatibility, with two otherwise-covered targets lost because an approximate proposal crosses the shown boundary. Thus ranking alone can repair at most24.36% of TRAIN filtering errors. This points to proposal coverage/interval refinement as a substantial bottleneck, without proving which architecture will generalize. New response-conditioned candidate selection remains a possible narrow study, but it cannot recover absent intervals.

The answer distribution is59earlier/85overlap/44later. The historical screening denominator remains400:200TRAIN/80development/120reserved confirmation, with94informativeTRAINsources included here and all other historical dispositions preserved in the frozen derivative manifest. No new support or fitting gate is declared passed. A new model, loss, TRAIN fit/tuning split and advancement criteria require a separately prospective design. The failed adapter study and completed four-source diagnostic remain unchanged.

## Verification and resources

[19 synthetic process checks](e2e.json) passed after a recorded missing-runner RED. The first attempted video-environment fixture exposed its missing `psutil`; the accepted shared dependency layout (outside this repository, `../../../SHARED-REPRODUCTION.md`) supplies the time-series Python for supervision, without environment edits. Model/feature imports were actively forbidden in the process E2E. The production worker uses standard-library scoring only. The required62 project regressions passed with bytecode disabled and two numerical threads.

[Independent reconstruction](independent-verification.json) recomputed all752 episode-method selections, intervals, IoUs and hit flags, all aggregate/pair/answer/error counts,12source/2input/98parent bindings, the closed ledger and both ended process identities. It imports no project audit/scoring implementation. [Source](independent_reconstruction.py) requires the retained ignored local run and writes a fresh verification receipt; preserve the existing receipt before independent reproduction.

[Completion](completion.json):0.119worker/controller seconds,27.656MB peak sampled owned-tree RSS,90.119/120chargedseconds including60QA and30report reserve; clean unforced cleanup and idle ledger. Single-use activation consumed. Manifest SHA256 `cb63a5f4e364267d3964cdb95e6440c386a1f6b642ebdc774b7764566c2313d7`. No encoder/localizer forward, fitting, new development quality scoring, reserved confirmation outcome, participant answer or network access occurred.

[Prospective protocol and commands](../../docs/intent-candidate-headroom-20261025.md) · [Full TRAIN diagnostic results](results.json). Source export can include this report, verifier, summaries and receipts; raw parent evidence and the operational run remain ignored local assets. The earlier October24 ZIP is a preserved snapshot and predates this study.
