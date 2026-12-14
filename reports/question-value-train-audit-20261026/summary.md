# One-question value under imperfect replies: completed TRAIN audit

October26,2026. The [prospective protocol](../../docs/question-value-train-audit-20261026.md) completed on exactly70 existing fitting sources and both fixed intents:140 episodes. All1,890 target-free plans were locked before the separate scorer opened labels. The full243-setting grid, four triggers,972 aggregates and136,080 episode-policy rows were retained and reconstructed. There was no favorable-result completion gate, new model execution, training or setting selection.

This is a descriptive audit of reused, deliberately informative TRAIN pairs and hypothetical replies. The enrichment is400planned→200TRAIN→94informative→70fitting sources. It is not held-out evaluation, a calibrated response model, deployment asking frequency or evidence of actual human benefit. The failed readout family and its24-source internal assessment remain closed;38development and120confirmation sources were excluded.

## What the audit establishes

Original rank one succeeds on42/140intents (30%). The common no-question temporal-optimal decoder succeeds on47/140 (33.57%). That5-hit gain is reranking with a fixed prior/action set, not a clarification gain. A candidate reaches IoU≥0.5 for98/140targets;42targets are uncovered. Asking cannot recover those42targets with this unchanged action set.

Question value depends on the assumed channel and whether those assumptions match the hypothetical reply process. The table displays the **entire nine-channel diagonal at the middle frozen cost0.05**, for the temporal trigger. It is an illustration, not a selected operating point. [All27channel-matched settings](all-27-channel-matched-temporal.csv), including costs0and0.2, and the [full972-row grid](aggregate-grid.csv) are retained.

| Assumed = simulated actual rho | Unsure probability | Ask sources /70 | Predicted utility increment | Actual expected increment |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 0 | 0 |
| 0 | 0.25 | 0 | 0 | 0 |
| 0 | 1 | 0 | 0 | 0 |
| 0.5 | 0 | 66 | +0.108679 | +0.073095 |
| 0.5 | 0.25 | 63 | +0.070203 | +0.044286 |
| 0.5 | 1 | 0 | 0 | 0 |
| 1 | 0 | 67 | +0.284398 | +0.209286 |
| 1 | 0.25 | 67 | +0.201334 | +0.145000 |
| 1 | 1 | 0 | 0 | 0 |

“Channel matched” does not make the whole model correct: original candidate scores remain uncalibrated weights, intended targets need not follow those weights, and some targets are outside candidate support. Predicted versus actual increments are therefore different quantities even on this diagonal. Rho is informativeness, not accuracy; conditional categorical accuracy is `(1+2rho)/3`.

Average improvement can coexist with harmful questions. At the middle diagonal setting `(rho=.5,u=.25,c=.05)`, expected utility improves by0.044286 over never asking, while27/70sources have a negative two-intent mean increment and63/70have at least one harmed intent. These use different denominators and definitions; neither is the fraction of observed people harmed. Outcomes exactly enumerate the hypothetical reply channel. No replies were collected from people.

The temporal and identity triggers differ in only**17/1,890source/configuration decisions**, across6/70sources; all17are additional identity-triggered questions. Across the243complete cells, temporal utility exceeds identity-trigger utility in65, equals it in174and is lower in4. These are grid counts, not probabilities or a selected operating point. Thus the real-cohort finding is sensitivity to assumptions/support and explicit harmful-question accounting, rather than a large demonstrated advantage for geometry-aware asking. The synthetic overlap examples establish a possible distinction; they do not establish its practical prevalence.

![All frozen grid settings and four policies](full-grid.png)

The figure displays every setting, with a common symmetric color scale: rows within each panel are assumed rho/unsure, columns are simulated actual rho/unsure. White denotes zero incremental utility versus the common never-ask decoder, blue positive and red negative. The [render source](render_grid.py) requires Matplotlib; the decision core and simulator require only Python's standard library. The installed shared time-series Matplotlib3.11.2 generated this figure; the video environment has no Matplotlib. All12panels were visually inspected.

## Unsupported replies are not the same as missing targets

The grid separately reports categorical replies with no candidate in their relation, zero-evidence refusals and uncovered-but-compatible categorical misses. These rates can overlap. A structurally compatible reply can still select an incorrect interval when the intended target is absent from the candidates. An unsupported reply does not establish that an event is absent from the video. Unsure is excluded from the narrower compatible-category diagnostic, and every asked question pays its cost, including unsure/refusal.

IoU≥0.5 utility can also reward broad intervals covering multiple hypotheses, potentially with a different relation to the shown interval than the reply. This is a metric-specific decision model, not a demonstration of exact intent satisfaction. The [synthetic examples](../question-value-synthetic-20261026/summary.md) demonstrate why temporal and identity information values can differ; this audit must not be used to claim they differ usefully on every real proposal set.

## Verification, resources and reproduction

- [62 required regressions](regression.json), [10 synthetic audit process checks](e2e.json), and [full locked-row verification](verification.json) passed. The separate core/simulator passed9/5checks and isolated copied-source standard-library reproduction.
- [Independent review](independent-review.json) checked162plans/648posteriors,11,664episode-policy arithmetic cases acrossall243cells, and reconstructed all972summaries from136,080rows. It verified source/input/phase/lock/ledger bindings; parent provenance and process liveness were not independently reopened. Main verification checked selected parent hashes and all3ended process identities.
- Actual label-open attempts were refused in the planner and in the scorer before lock validation. Historical supplied responses and all identities were removed from method inputs; the scorer reconstructed target relations from fitting annotations.
- [Completion receipt](completion.json): planning0.392801s, scoring1.397968s, sampled peak53,641,216bytes, **181.790769/300charged seconds** including120QA and60verification/report reserve. Clean unforced endings, idle ledger, consumed activation and all3recorded process identities ended. Zero model calls/fits.
- Full [episode-policy evidence](episode-policy.csv.gz) decompresses to the exact worker CSV SHA. The original run remains in `outputs/question-value-train-audit-main-20261026/`, including the immutable protocol/input/source/plan locks and ledger. [Coverage receipt](coverage.json) records the exact counts.

From a compatible local checkout, `../time-series-benchmark/.venv/bin/python -B scripts/run_question_value_audit.py verify --prepared outputs/question-value-train-audit-main-20261026` reconstructs every locked row and aggregate without replanning or model calls. This command requires the hash-bound local run and selected parent metadata; a source-only remote clone does not contain those ignored inputs. Use a **fresh synthetic output** to reproduce the process without real artifacts:

```sh
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  ../time-series-benchmark/.venv/bin/python -B tests/e2e_question_value_audit.py \
  --output outputs/question-value-audit-new-QA
```

The controller requires `psutil`; the worker uses the video Python environment. Follow the shared reproduction contract (outside this repository, `../../../SHARED-REPRODUCTION.md`). A copied ordinary source archive supports synthetic reproduction and public-table inspection; it does not establish complete scientific asset reproduction. Never replay the consumed real activation.

The source exporter now preserves compressed CSV report evidence byte-for-byte; [nine synthetic packaging checks](export-e2e.json) passed after a meaningful failing compressed-table export. Arbitrary compressed formats, participant-related reports and operational data remain excluded. Historical exports remain unchanged.

## Reviewed stopping boundary

Astra recommends reporting this completed sensitivity audit, with no additional fit, revised grid or synthetic stage on its account. Another setting would recycle unvalidated assumptions rather than add evidence. A future substantive direction must introduce or validate information absent here—about target support, reply behavior or a materially different interaction—and receive a separately justified evaluation design. This is a boundary of the current evidence, not proof that the personal project cannot improve. No user decision or renewed laptop window is required to finish this stage. Personal authorship review and presentation rehearsal/recording remain unfinished human deliverables.
