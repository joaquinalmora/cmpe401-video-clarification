# Prospective direct answer-conditioned span study — October25,2026

Astra recommends a new formulation after the frozen top-ten TRAIN audit found59/78filtererrors uncovered by any original proposal. This replaces neither the negative adapter result nor the original final model. It separates temporal coverage from answer-dependent interval selection. It is a new direction within this project, not a literature-novelty or SOTA claim.

## Answer-independent interval bank and information

For every unchanged clip/query, retain the originaltenintervals and add every positive interval with endpoints on `{0,2,4,…,duration}`. Include the exact final duration, deterministically deduplicate by coordinates, preserve the first original rank/score where duplicated, and append new grid intervals in increasing start/end order. Duration≤150seconds gives at most2860intervals. No annotations, intended target/index, answer, success or future user response enters bank construction. No grid-spacing tuning after outcomes.

Methods retain source/clip/query identity checks, original shown interval and truthful categorical answer. IDs, split labels and targets never enter numeric method features. Use the existing frozen512-dimensional CLIP video/query caches without model/encoder forwards or feature regeneration. Caches do not retain exact timestamps; **this new representation maps the n visual tokens to uniform bins over declared clip duration**, rather than claiming measured timestamps. Pool tokens by interval/bin overlap, normalize the pooled vector, normalize the mean cached query-token vector, and concatenate both and their elementwise product. Add normalized boundaries,width,center,shown endpoints,relative boundaries,candidate-relationonehot, originalscore/presence/inverserank (zero for new grid proposals). This representation is a declared new method; it is not an unchanged-preprocessing replication of the old decoder.

Targets remain separate TRAIN supervision/scoring inputs. Unknown privileged method/candidate fields and non-TRAIN supervision are refused. Workers cannot open other runs, mixed inventories, raw media, encoder directories, pretrained weights, participant/browser storage or network. Capacity workers may read only four explicitly selected cache files. Preserve all original400screening dispositions, source/query/intent choices, failures and every confirmation/final closure.

## Stage1: fixed TRAIN lattice coverage

All94informativeTRAINsources/188episodes from the completed headroom audit, in original400-plan order; no replacement or selection on success. Compare originaltenoracle to latticeoracle and strict answer-compatible latticeoracle. Report exactepisode/paircoverage, best intervals/IoUs, bankcount/hash and how many of the59previously uncovered filtering errors become coverable. Oracles are privileged ceilings, not learned/deployable results.

Prospective feasibility requirements: **≥170/188episodes coverable at IoU≥0.5, ≥80/94complete sourcepairs, all8episodes from the existing first-four-source TRAIN diagnostic coverable**. These are engineering headroom requirements, not power guarantees. If any fails, stop this formulation without a denser grid/redraw or fitting. A pass permits only Stage2 preparation/execution below, not development assessment.

New **120-second family**:60QA,at most30scoped worker/controller,at least30report/controller. Source/input/protocol/test hashes freeze before real coverage scoring. Single-use activation and a fresh currentcutoff within10minutes; prepare defaults to5minutes. Two numerical threads, sampled3GBRSS and5GBfree disk. No model imports or fitting in this stage.

## Stage2: new four-source architecture-capacity test

Only after Stage1 passes, retain the same firstfourinformativeTRAINsources/eightpaired episodes used in the completed diagnostic. Source identities/order and both intended targets are unchanged; no correctness/category balancing, replacements or development use. Start a new **32-unit shared ReLU MLP** on the fixed candidate features. Score each interval as `shared(h)+response_head[r](h)`. The response head has candidate-dependent weights: a response-only scalar would cancel under softmax and is insufficient. No hard answer-compatible postfilter in the primary predictions.

Two matched arms: truthful answer-conditioned selection and the identical model with only the response-head contribution multiplied by zero. All other features remain identical. Same initialized parameters/count and deterministic source-pair permutations; seed701,**200fixedepochs**,onesourcepair/update (average its two losses),**1600total updates** over both arms. AdamW `lr=1e-3`,weightdecay`1e-4`,gradientclip1.0. Listwise cross-entropy uses a uniform target distribution across every fixed-bank interval reaching IoU≥0.5. No-positive episodes fail before fitting; no dropping examples. No old adapter checkpoint or pretrained model load.

The **finalepoch200 is the sole capacity endpoint**; snapshots0/1/10/25/50/100/200 are explanatory curves. Require **4/4sourcepairs fully resolved**, exact paired-answer swaps, answer-zeroed invariance, target-free feature/model interfaces, nonzero feedback response-head gradient, unchanged feature inputs, matched initialization/order/parametercount and exact final-checkpoint reload. A failure stops this fixed formulation; no moreepochs/seeds/subsets/schedules. A pass establishes tiny TRAIN memorization only and permits preparing a later study, not confirmation or a generalization claim.

Separate **600-second family**:180conservativeQA,at most390scopedworker/controller,at least30report/controller; CPU2,sampledRSS≤3GB,5GBdiskreserve. Prepare defaults to a fresh15-minute absolutecutoff; execution needs current nonexpired window. All stage-specific inputs/source/tests/protocol freeze before activation. Count greater actual overhead. No automatic retry, capreset or oldactivationreuse. Only one heavy worker/sharedcompute lock. Current broad user authorization covers preparation and these short separately bounded stages; no repeated availability question is needed. Larger later training needs a separately priced finite protocol.

## Verification, dependencies and later research

Write processE2E before implementation: answer-independent endpoints/deduplication, known missing-original candidates repaired by the grid, real synthetic listwise training on contradictory intents, exact swaps/anchor invariance, labels/split/query/missing-pair refusals, uncovered target refusal, checkpoint reload, ledger/cleanup, replay and cached-tampering refusal. Synthetic tensor training is QA, not real-data success. Run62required regressions with bytecode disabled/two numerical threads. Freeze only after checks pass; retain all failed attempts.

Use the sibling time-series Python for supervisor `psutil`, the video Python for workers, and the [shared layout](../../SHARED-REPRODUCTION.md). Main lock bytes/environments remain unchanged. Commands from the parent implementation directory (fresh outputs only):

```sh
time-series-benchmark/.venv/bin/python -B video-clarification/tests/e2e_intent_span_study.py --output video-clarification/outputs/span-QA-NEW
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_span_study.py prepare --stage coverage --output video-clarification/outputs/span-coverage-NEW
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_span_study.py execute --prepared video-clarification/outputs/span-coverage-NEW --instruction 'Current authorized finite TRAIN lattice audit'
# Only after coverage passes; supply that completed run explicitly:
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_span_study.py prepare --stage capacity --coverage video-clarification/outputs/span-coverage-NEW --output video-clarification/outputs/span-capacity-NEW
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_span_study.py execute --prepared video-clarification/outputs/span-capacity-NEW --instruction 'Current authorized finite TRAIN-only capacity test'
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_span_study.py verify --prepared video-clarification/outputs/span-capacity-NEW
```

Saved run inputs/caches/ledgers remain ignored local evidence; source export is not an asset-complete remote reproduction. After a capacity pass, separately freeze a70/24source-group split inside the94TRAINsources, keeping the four diagnostic sources in fitting. Include original/filter/crop controls, deterministic CLIP-plus-answer selection on the same bank, answer-zeroed learning and an answer-conditioned geometry-only ablation. This is internal development. Only a fixed later model may get one declared exploratory comparison on already exposed38development sources, without repeated tuning. All120confirmation sources remain sealed; eventual confirmation needs a separate prospective protocol and explicit authorization. No such later fit or assessment is activated by this protocol.
