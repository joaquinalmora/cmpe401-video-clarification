# Frozen-proposal semantic reranker — October 19, 2026

Protocol `cmpe401-reranker-v1`, research decisions by Astra. Status: **setup only**. The user is working on the laptop. Real feature processing, checkpoint loading, timing and fitting wait for a fresh instruction that the laptop is free for the 30-minute feasibility pilot. Nothing is scheduled. This is not evidence of improvement or SOTA.

The question is whether learned query–candidate semantic interactions improve first-choice localization among the **same ten frozen proposals**, beyond score/geometry recalibration and plain CLIP cosine. Preserve proposal intervals, original scores/order, encoder/localizer and preprocessing. Rerank then apply original `select_choices` NMS (IoU >=0.7, maximum three). Exact ties retain original order. Never reuse the historical score-gap0.08 policy on ridge scores. Human participation is optional for this model question; human-benefit claims require actual responses. Preserve all existing study/browser materials.

## Fixed model

Geometry features: original score, (original rank-1)/9, center/D, width/D, D/150. Semantics adds512 elementwise products of normalized candidate and query embeddings:517 total. No standalone query/video vectors. Normalize cached frames individually, average with fractional overlaps against uniform bins [jD/n,(j+1)D/n], then normalize the pooled vector. Query = normalize(last cached unpadded EOT token × pinned CLIP text projection). Production video/text dimensions512, projection512×512. Invalid dimensions, nonfinite values and zero norms fail. Keep the historical cache-name max_text=32 tag.

Target = candidate maximum temporal IoU against valid reference windows. References enter training/evaluation only, never inference. Each source has total weight one across its ten candidates. Fit weighted training-partition means/scales (scale<1e-8 becomes1) and an unpenalized intercept. Minimize source-averaged weighted MSE + alpha times squared coefficient norm, float64, alpha in [0.001,0.01,0.1,1]. No score clipping or probability interpretation. JSON records feature order, objective, alpha, scaler, coefficients/intercept, training membership and provenance; verify actual saved/reloaded predictions.

## Subsequent exploratory development experiment — not activated

Exactly399 distinct historical sources:249 rows in `reports/policy-oracle-v1/dataset.json` (199 original train/50 original dev) plus150 in `reports/policy-followup-v2/dev.json`. Preserve the one historical failed download, no replacement. Astra checked zero overlap with16 local adaptation training/eight development sources. Upstream exposure is unestablished. These are reused historical development examples drawn from official TRAIN, conditional on the frozen pipeline; not independent confirmation. Keep official validation, old100 evaluation, human cases, fallback pilot/replication outcomes and other finals closed.

Four outer source folds: sort by (SHA256('cmpe401-reranker-v1|outer|'+source),source), assign index modulo4. Within each outer fitting set, prefix 'cmpe401-reranker-v1|inner|'+str(outer)+'|', modulo3. No label stratification. No outer target affects fitting/scaling/inner selection. Each family independently chooses alpha by pooled inner-OOF first-hit rate at IoU>=0.5, then mean first IoU, then larger alpha.96 inner fits +8 outer refits =104. Export eight outer models; full399 deployment refit is a later step.

Controls: original ordering, fixed cosine-only ordering of all ten, independently tuned learned geometry. Strongest control is selected by first-hit rate, mean first IoU, then original/cosine/geometry tie preference. Advance semantics only with **at least eight additional hits/399** and no mean-IoU decline versus strongest control. Primary: pooled outer first-hit rate. Secondary: mean first IoU, offered-NMS-three coverage, raw-ten oracle coverage, paired gains/losses and IoU0.7 hits. Paired source bootstrap10,000 resamples, seed447; crossing zero means uncertain evidence even if the practical gate passes. Reused development and overlapping fitting sets prevent a confirmatory claim. Failure stops this branch; no posthoc feature/grid expansion. Freeze a separate independent-source protocol before any future confirmation outcomes are opened.

## Later timing pilot — at most1,800 seconds inclusive

Freeze32 sources now: first32 in SHA order with prefix 'cmpe401-reranker-v1|timing|'. Later load the existing pinned local CLIP checkpoint **only to extract text_projection**; no Localizer, encoder forward pass, media, network or downloads. Verify/read only those32 caches, construct and retain inference-only features. No reference targets, real CV fits or quality metrics. Missing/corrupt inputs stop; no replacements/retries.

Three independent synthetic fits: seeds448,449,450;3,000 train rows,517 features,1,000 prediction rows, alpha0.001, ten candidates/source. No tiling of real rows. Each timed fit includes weighted scaling, fitting and prediction. Measure one JSON save/reload/prediction-equivalence cycle separately. Record wall times and cache warmth. Conservative full-study projection:

`P = 2 * (Tload + (399/32)*Tfeatures32 + 104*max(Tfit1,Tfit2,Tfit3) + 8*Tjson) + 90 seconds`.

Tload includes setup/checkpoint hash/projection extraction; Tfeatures32 includes cache hashes/reads/features. Every fit is charged at the largest semantic shape. Future1,800-second scientific-window feasibility passes only if P<=1800 and all pilot measurements complete within memory/time limits. Otherwise report the projected requirement without changing the recipe/safety factor. **Both outcomes require separate explicit authorization for scientific fitting.** Timing never starts nested fitting automatically.

## Activation and execution

Preparation is standard-library-only metadata/file hashes/NPZ ZIP directories. The manifest binds source IDs, queries, ten intervals/scores/order, original annotation-containing file hashes, video/cache/checkpoint identities, implementation, folds and fixed timing sample. It contains inference-only rows and creates no activation/job.

A fresh single-use receipt written by the main agent **after corresponding human authorization** binds feasibility scope, manifest hash,1,800-second cap, CPU2, sampled3GB and start/expiry window. A CLI flag cannot create approval. Missing/expired/mismatched/consumed receipts refuse. Scientific fitting needs a different future authorization. Preserve failed/interrupted evidence without automatic restart.

Use the existing owned-process supervisor with a **new** immutable1,800-second ledger, global single-heavy lock/training locks, PID/create-time receipts, progress and bounded cleanup. Tie idle-sleep prevention to supervisor PID. Preserve historical ledgers/STOP/finals/negative results/weather/human materials/publication snapshots. No paid compute, publication, push, PR, messages or submission.
