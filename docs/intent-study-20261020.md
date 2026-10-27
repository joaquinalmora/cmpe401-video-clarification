# Intended-occurrence clarification: prospective study — October20,2026

**Status: metadata-only prototype and synthetic checks; no new real pool, media, inference, model fit or confirmation assessment.** Astra selected the research design. The current overnight heavy slot belongs exclusively to the time-series external panel. This document proposes a future study, not another activation of the completed feedback run.

## Question and target semantics

Can one coarse correction identify an intended moment when the same video/query has two annotated moments? This is **annotation-enriched conditional simulated-intent disambiguation**, a different question and target from all-reference retrieval. Annotation windows are operational targets, not verified distinct events perceived by a person. A positive result would establish a simulated mechanism, not human usefulness or SOTA.

The [audited previous comparison](../reports/feedback-study-20261019/interpretation.md) remains negative and unchanged: learned feedback90% versus strongest ordinary90.333%, no directional clean development answers, and an unattainable fixed3pp gate because unsure bypass capped success at92%. More epochs on that recipe are not justified. The [earlier next-study prerequisites](feedback-next-research-20261019.md) motivate a prospective information/headroom audit.

## Freeze sources, queries and intents before predictions

Use only named upstream `highlight_train_release.jsonl`, retaining its hash and pinned upstream provenance. Exclude **every earlier planned source group**, including failed/unattempted selections and human/final allocations, through an independently verified source-only exclusion inventory. Do not read actual participant answers or browser state. Upstream TRAIN does not guarantee absence from foundation-model training.

The prototype takes an explicit exclusion JSON with `scope: all_prior_planned_source_groups`, `source_ids`, and hash-bound `input_sha256`. It binds that inventory but cannot establish its completeness; `exposure_exclusions_independently_verified` remains false. A complete inventory and review are prerequisites for any real activation. No such inventory or real400-source pool was created tonight.

Group every clip/query by the upstream source ID (`vid.rsplit('_',2)[0]`), retain finite positive durations at most150seconds, and draw400 source groups **before pair eligibility filtering**. Hash order uses SHA256 of canonical compact sorted-key JSON `["cmpe401-intent-v1", kind, ...values]`; ascending digest then explicit source/clip/query/coordinate ties. First200 sources train, next80development, last120reserved confirmation. Keep all queries/clips from a source together. Never redraw or replace because media are unavailable, feedback coincides or controls perform well.

Within each source, canonicalize unique sorted reference windows. Eligible pairs are nonoverlapping with the later start at least2seconds after the earlier end (one nominal feature bin). Among queries having such a pair, select by `query` hash over source/vid/qid; select a pair by `pair` hash over source/vid/qid/canonical coordinates. Both selections precede predictions. Sources with no eligible query remain in the400-source denominator. Query enrichment means eligibility is not natural-query prevalence.

Each eligible source yields two episodes with the **same video, query and displayed original rank-one interval**, and a different single intended target. Truthful categorical feedback is earlier if target end≤displayed start, later if target start≥displayed end, otherwise overlap. Include the mechanism cohort only if the pair gives different answers. Never search for a different query/pair after seeing predictions. Report every screening exclusion, missing prediction and confirmation source separately.

## Information boundary and controls

Methods receive only source/clip/query identity, query text, duration, displayed interval, original candidates and the categorical answer. Prediction inputs must carry the exact frozen `source_video_id`, `vid` and `qid`; same-source predictions from another clip/query are refused. Target coordinates, annotation pairs, intent index, IoU and correctness remain supervision/evaluation only. Episode IDs are bookkeeping and cannot enter model features. The prototype emits separated `method_inputs` values and privileged `labels`; future runners must enforce that boundary rather than passing the whole artifact to a model.

Use the strongest equally informed controls: original ranking, same-answer original-proposal filtering, frozen crop re-localization, matched ordinary adaptation, and its independently selected filtered variant. The matched learned control retains the **same displayed-window features** but zeroes answer bits, isolating the answer rather than also removing the anchor. All controls have the same categorical answer available. Preserve every selected raw/filtered/crop interval and score, not just IoUs. Exact unsure/no-answer bypass follows the original path; the existing feedback-protocol E2E covers this behavior. The new episode builder intentionally produces only truthful single-intent earlier/later/overlap episodes.

## Feasibility before fitting

1. Independently verify exclusion completeness and pinned annotations, then freeze the400-source metadata plan. Metadata counts alone do not establish informative feedback.
2. Prepare a separately supervised **eight-source** media/encoder/cache pilot from permitted training/development sources. Measure actual fresh-media download/encoder/localizer costs; old cached training times do not price these operations. Freeze its source selection and immutable resource budget before launch. No video worker belongs in the current TS queue.
3. With permitted train/development predictions, freeze the eligible cohort and run every cheap control. Require at least80eligible training sources,30development sources, all three answer categories in development, and at least10development sources with any error from the strongest cheap control. Keep the original400-source screening denominator. If support fails or controls reach the ceiling, stop without pool enlargement or eligibility changes. Floors are not a power guarantee.

The new `audit` CLI computes cached control IoUs against the precommitted targets, source-pairs the two episodes, and retains every supplied control interval/score. It reports a prospective20%remaining-error target and refuses to mark a perfect cheap comparator as needing learning. Passing these checks only permits preparing/reviewing a fitting protocol; it never starts training. Execution/information parity of controls must still be independently checked.

## Proposed learned comparison after feasibility

Start from the original frozen localizer, not yesterday's trained models. Reuse the small post-projection adapter and copied span/classification heads only. Single-intent Hungarian supervision, existing10L1+GIoU+4classification objective, AdamW learning rate1e-4/weight decay1e-4, gradient clip0.1, batch1,12epochs, paired seeds551/552/553. Match initialized trainable parameters and shuffled paired episodes across learned/control arms; both intents occur each epoch. Keep frozen base state unchanged. No hyperparameter grid.

Select each raw/filtered method independently by development hits atIoU≥0.5, then meanIoU, then earliest epoch. Primary outcome averages the two intent episodes within source and the three paired seeds. Require at least20%reduction in the strongest comparator's remaining errors, no meanIoU decrease, and nonnegative paired-seed differences against matched adaptation. If comparator success is `c<1`, target is `c+0.2*(1-c)`, always attainable below1; if `c=1`, report ceiling reached and no incremental model need.

Also require at least5percentagepoints success advantage for correct answers over **swapped answers on the identical paired episodes**, using clean-selected checkpoints. This tests actual answer use. Report initially correct-case harm separately. Freeze all endpoint/gate/tie/uncertainty details before fitting; do not promote secondary endpoints after failure.

A legitimate development pass permits one frozen confirmation assessment; it is not success itself. Require at least50eligible confirmation sources from the reserved120, source-bootstrap uncertainty and honest inconclusive reporting for inadequate support/overlapping uncertainty. Do not resample favorable confirmation sources, inspect outcomes during development or retune after scoring. A later human-benefit claim requires separate real-user validation.

## Implementation, verification and remaining work

New metadata-only CLI: [prepare_intent_study.py](../scripts/prepare_intent_study.py). [Synthetic CLI E2E](../tests/e2e_intent_prepare.py) proves source grouping/exclusions, canonical pre-prediction target selection, fixed split counts, input-order invariance, no-redraw prediction changes, answer-only paired inputs, target-bearing input refusal, confirmation closure, screening denominators, cheap-control ceiling, attainable gate arithmetic and retained control evidence.

```sh
.venv/bin/python -B tests/e2e_intent_prepare.py reports/intent-preparation-20261020/metadata-e2e.json
# Future use after verified exclusion inventory; new output paths only:
.venv/bin/python -B scripts/prepare_intent_study.py plan --annotations vendor/moment_detr/data/highlight_train_release.jsonl --exclusions SOURCE_ONLY_EXCLUSIONS.json --output outputs/intent-plan-NEW
.venv/bin/python -B scripts/prepare_intent_study.py episodes --prepared outputs/intent-plan-NEW --predictions PERMITTED_ORIGINAL_PREDICTIONS.json --output outputs/intent-episodes-NEW
.venv/bin/python -B scripts/prepare_intent_study.py audit --episodes outputs/intent-episodes-NEW/episodes.json --controls CHEAP_CONTROL_INTERVALS.json --output outputs/intent-audit-NEW
```

No collection/inference/fitting executor or fresh confirmation activation exists for this proposal. Remaining: exposure inventory; real metadata freeze; eight-source resource pilot/executor and its E2E; full cheap-control/headroom audit; then, only if useful, implemented/tested/frozen learned comparison and immutable budget. No consequential human choice blocks preparation; laptop availability is already authorized for this overnight window, but one-heavy-worker and budget constraints still apply. Real-user participation/publication/submission remain later human steps. All historical final/weather/model/participant evidence stays intact.
