# Prospective TRAIN-only fixed-candidate headroom audit — October 25, 2026

The user prioritizes new research on the free-form personal video project. Astra recommends establishing whether frozen proposals contain the intended intervals before designing a direct answer-conditioned ranker. This is a new explanatory cached-analysis stage, not a continuation of the failed residual-adapter recipe or permission to fit a model.

## Fixed population and endpoints

Use **all 94 informative TRAIN sources / 188 paired episodes** from the completed audit, in the original frozen 400-source plan order. Preserve both preselected targets, video/clip/query identity, shown interval, categorical answers and original ten proposals with unchanged scores/order. Preserve all 400 original screening dispositions, including the 200-source TRAIN denominator and 120 sealed confirmation sources. No balancing, redraw, correctness-based selection or replacement. Missing or mismatched required artifacts makes this stage incomplete.

Report, at temporal IoU≥0.5, original rank one, the unchanged highest-score categorical filter, the best-IoU candidate among all ten, and the best-IoU candidate among only proposals whose temporal relation matches the truthful answer. Empty compatible pools contribute zero coverage/IoU. Oracle ties use original rank. Report hits/188, mean IoU, fully covered source pairs/94 and response counts. Among filter failures, distinguish any-proposal-repairable, relation-compatible-repairable, uncovered, and covered-but-relation-excluded cases. Retain per-episode ranks/intervals/IoUs and exact denominators for independent reconstruction.

Both oracles deliberately use targets and are **privileged diagnostic ceilings, not deployable methods or learned results**. The strict compatible oracle can lose an IoU hit because an approximate proposal crosses the shown boundary; report that loss rather than changing compatibility after inspection. No performance threshold in this audit authorizes training. Candidate support and any later model/design/advance gate require a separate research review and prospective protocol.

## Information boundary and provenance

The parent verifies the original plan SHA256 `79a518711befe5d2c119b26e075eb422e0ce7959b6b68e392e3a85a558d781f1`, completed-audit receipt and its bound original prediction inventory. It selects TRAIN source identities before opening individual predictions, hashes those selected files, reconstructs the original two episodes and writes separate method inputs and TRAIN supervision. The mixed parent inventory is parsed only to select provenance records; it is never scored. Workers receive only this normalized TRAIN derivative and its frozen source bindings. They cannot open the mixed inventory, other runs, raw media/encoder caches, development outcomes or confirmation predictions. Network and model/feature-framework imports are forbidden. Targets enter only the diagnostic scorer; original/filter selection accepts method inputs alone. Unknown target-bearing method/candidate fields, non-TRAIN supervision, changed source/clip/query/answer identity, missing pairs, nonfinite values and changed proposal count/ranking are refused before scoring.

Freeze implementation, protocol, E2E and derivative input hashes **before real TRAIN quality computation**. Preserve all historical code/protocols/receipts and consumed activations. This stage performs no media work, encoder/localizer forward, new quality scoring on development, model fitting, participant processing or final/confirmation access.

## Finite execution and verification

New output identity and single-use activation, **120 seconds total**: 60 conservative setup/QA, at most30 scoped worker/controller seconds, at least30 reporting/controller seconds. Charge larger actual overhead; cap violation or incomplete cleanup invalidates completion. Two numerical threads, sampled owned-tree RSS≤3 GB, minimum5 GB free disk, the accepted Darwin parent-scoped supervisor and shared exclusive compute lock. Freeze a current timezone-aware cutoff no more than10 minutes ahead; execution must fit it. This small cached metadata operation proceeds under the user's current continuation request; it is not a new heavy laptop/model window. Old activations, caps and cutoffs remain unusable. No automatic restart or cap extension.

Synthetic process E2E precedes production: known independently specified candidate/compatible ceilings and filter-error decomposition, exact source-pair counts, model-import refusal, actual scoped worker/ledger/cleanup, cached reconstruction and tampering, consumed replay, expired window, changed bound input, target-bearing fields, development/confirmation split, query/clip/answer mismatch, missing pair, ordering/count and nonfinite refusals. Required project regressions run before freeze. Retain repeatable fixtures, process logs and receipt. Main independently reconstructs the production summary from saved TRAIN inputs and validates owned-process closure; Astra interprets whether candidate support justifies a separately designed ranker or a different proposal-generation question. No scientific fitting or development advancement follows automatically.

## Commands and dependency layout

From the parent implementation directory, choose a fresh output name:

```sh
time-series-benchmark/.venv/bin/python -B video-clarification/tests/e2e_intent_candidate_audit.py \
  --output video-clarification/outputs/intent-candidate-audit-QA-NEW
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_candidate_audit.py prepare \
  --output video-clarification/outputs/intent-candidate-headroom-NEW
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_candidate_audit.py execute \
  --prepared video-clarification/outputs/intent-candidate-headroom-NEW \
  --instruction 'Current authorized cached research continuation; no model fitting'
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_candidate_audit.py verify \
  --prepared video-clarification/outputs/intent-candidate-headroom-NEW
```

Preparation defaults to a new five-minute absolute cutoff. Execute promptly once; an expired preparation remains preserved and cannot be activated. The sibling time-series lock supplies the supervisor's `psutil`; video main dependencies omit it. The worker uses the video Python for standard-library-only scoring. This follows the [shared reproduction layout](../../SHARED-REPRODUCTION.md), without changing either environment. Real saved plan/prediction assets are ignored local inputs, so a source-only clone cannot run production preparation without them. The synthetic E2E creates its own labeled fixtures.
