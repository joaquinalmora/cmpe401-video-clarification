# Frozen-proposal semantic reranker — full development comparison, October19

**COMPLETE:399 sources,104 fits, eight saved outer models. Advancement gate FAILED.** The original ordering remains the preferred first-answer method. This is the prespecified exploratory nested comparison, not an independent final assessment or SOTA claim.

User authorized the full comparison within the original laptop window. Supervised scientific execution completed in **4.702 seconds** at **564.1MB** peak sampled process-tree RSS, two numerical threads. Charge including conservative setup:9.702seconds. All owned worker/supervisor/sleep-guard processes ended; completion/verification occurred before10:53:20America/Vancouver. No job or automatic follow-up remains.

## Primary and secondary outcomes

| Method | First hit at IoU0.5 | Recall | Mean first IoU | First hit at IoU0.7 | Oracle offered-three coverage |
| --- | ---: | ---: | ---: | ---: | ---: |
|Original ranking|357/399|89.47%|0.780378|300/399|380/399|
|Fixed CLIP cosine|218/399|54.64%|0.528286|171/399|355/399|
|Learned score/geometry|344/399|86.22%|0.759486|292/399|380/399|
|Learned semantic products|346/399|86.72%|0.767435|296/399|383/399|

The strongest control selected by the frozen pooled rule is **original**. Semantics gains7 first hits and loses18, net **-11 /399 (-2.757percentage points)**. Its mean first-IoU change is-0.012942. The gate required at least8additional hits and no decrease in unrounded mean IoU; both conditions fail. Keep original first-answer ranking; do not retune this branch after seeing the results.

Paired source percentile95% bootstrap intervals (10000resamples,seed447, same draws for both differences, comparator fixed): hit-rate difference **[-5.263,-0.251]percentage points**; mean-IoU difference **[-0.028162,+0.001494]**. These intervals are descriptive and conditional on historical development exposure, overlapping fitting sets and selected comparator. The hit interval lies below zero under this procedure; it is not a confirmatory generalization test. The mean-IoU interval crosses zero.

All ten proposal intervals are unchanged. Raw-ten annotation-oracle coverage is386/399; original offered-three coverage380/399 versus semantic383/399. The three extra covered sources are a secondary observation, not success on first-answer ranking, evidence of human answerability, or permission to promote/redefine the endpoint. No actual human benefit was measured.

## Fixed design and selected models

The same399 distinct historical development sources and frozen proposals/features are used for every method. Four source-group outer folds and three inner folds, with fixed hash assignments. Each source has equal weight. Fitting-only weighted standardization, source-average candidate-IoU ridge objective, four fixed alphas. Each family chooses alpha on pooled inner out-of-fold first-hit count, then mean first IoU, then larger alpha. All399 outer predictions are pooled equally. No outer outcome informs its fitting/scaling/tuning. Eight actual JSON model save/reload checks passed; no final all399 deployment refit.

| Outer fold | Held-out sources | Geometry alpha | Semantic alpha | Original first hits | Semantic first hits |
| --- | ---: | ---: | ---: | ---: | ---: |
|0|100|0.001|1.0|85|81|
|1|100|1.0|1.0|90|88|
|2|100|1.0|1.0|91|90|
|3|99|1.0|1.0|91|87|

## Scope and limitations

These are reused development sources from upstream official TRAIN. Local adaptation training/development sources are disjoint, but upstream exposure is unestablished. Inner tuning and outer evaluation use source groups; historical development reuse and dependent fitting sets still limit generalization claims. This does not show a globally optimal method or rule out all semantic models. It does support rejecting this particular prespecified reranker as a first-answer replacement on the available development evidence.

The CLIP projection was extracted from the existing pinned checkpoint. Cached frame/text features were reused; no encoder or Localizer inference, media work, download or paid compute. Original scores/intervals, NMS, alpha grid and gates were fixed before outcome computation. No official validation, old100 evaluation, fallback replication/human results, final assessment or participant browser state were used. Original checkpoints/results, weather, old ledgers/STOP and publication snapshots remain preserved. Source/input/config hashes and model/fold membership checks passed.

Astra reviewed the fixed research design/executor before launch and independently reproduced all rankings/NMS choices, pooled/fold metrics, inner selections, gate and both exact bootstrap intervals after completion. All104 fit memberships, eight model configurations,22 source hashes and receipt/ledger bindings passed the [read-only cached audit](independent-review.json). No model fitting/inference or feature-NPZ loading occurred during that audit. Stop this branch; retain original first-answer ranking. No further training or new experiment is scheduled.

## Evidence and reproduction

- [Fixed research protocol](../../docs/reranker-pilot-20261019.md) and [scientific execution freeze](../../docs/reranker-nested-execution-20261019.md).
- [Verification and immutable evidence hashes](verification.json); [synthetic nested CLI E2E](synthetic-e2e.json).
- [Result](../../outputs/reranker-nested-20261019/experiment/result.json), [all paired predictions](../../outputs/reranker-nested-20261019/experiment/predictions.json), [alpha selection](../../outputs/reranker-nested-20261019/experiment/selection.json), [all104 fit memberships](../../outputs/reranker-nested-20261019/experiment/fit-trace.json), [folds](../../outputs/reranker-nested-20261019/experiment/folds.json).
- [Eight outer models](../../outputs/reranker-nested-20261019/experiment/models/), [frozen source snapshots](../../outputs/reranker-nested-20261019/source-snapshot/), [runtime versions](../../outputs/reranker-nested-20261019/experiment/runtime.json).
- [Scientific resource receipt](../../outputs/reranker-nested-20261019/experiment/control.json), [combined ending](../../outputs/reranker-nested-20261019/scientific-ending.json), [new ledger](../../outputs/reranker-nested-20261019/ledger/state.json).

Engineering reproduction: `.venv/bin/python -B tests/e2e_reranker_nested.py` uses only tiny synthetic sources and recreates all104 fits/eight models and held-out-independence/negative-gate/serialization checks. All62 required project checks passed. The real scientific activation is consumed: do not rerun the historical command, overwrite outputs or reset budgets. An independently authorized future reproduction needs a fresh output/activation while preserving the same frozen scientific recipe and excluding all closed final sets.
