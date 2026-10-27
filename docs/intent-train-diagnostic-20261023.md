# Fixed TRAIN-only answer-conditioned capacity diagnostic — October 23, 2026

This is a prospective explanatory study after the completed intended-occurrence comparison failed all advancement conditions. It does not continue that recipe, select a new development candidate or reopen confirmation. Astra reviewed the question and finite design before implementation/activation. User authorization: October 23 laptop availability and worthwhile separately bounded reviewed stages, reaffirmed by the instruction to start now.

## Question and cohort

Can the existing response-conditioned architecture fit different intended intervals when video, query and shown interval are identical and only the categorical answer changes?

Use the first **four informative TRAIN sources in the original frozen 400-source order**, preserving both original intended targets, clip/query identities, shown interval and responses. Membership comes from the completed audit's informative dispositions, not correctness, loss, control success or category balancing. No replacements or redraw if a required artifact is missing/invalid. Report the resulting response categories without claiming coverage of any absent category. The original 400-source denominator, 1,281 exclusions and all failure accounting remain historical provenance, not a newly sampled cohort.

Preparation checks the original plan SHA-256 `79a518711befe5d2c119b26e075eb422e0ce7959b6b68e392e3a85a558d781f1`. It selects the four TRAIN IDs before loading predictions. The original audit stores per-file hashes in one mixed TRAIN/development receipt. The parent verifies that receipt against the completed audit's ending hash, then copies only the four selected provenance records; it computes no development metrics or selections. It reconstructs paired inputs/targets from the original TRAIN plan and individual selected TRAIN prediction files. Separate `method-inputs.json` and `training-supervision.json`, cache descriptors and exact hashes form the derivative. The worker receives neither the mixed receipt nor development labels/predictions/controls.

## Fixed architecture and optimization

- Original frozen Moment-DETR base; fresh copied heads and the unchanged `IntentLocalizer` adapter: **182,596 trainable parameters**. No previously trained adapter state.
- Two arms: truthful-answer feedback and an exactly matched anchor with **only the three answer bits zeroed**. Shown-window, temporal and query/video features remain identical.
- One paired seed **641**, batch one, **200 fixed epochs**, eight episodes every epoch, **3,200 total updates** across both arms. Identical initial parameter bytes and epoch permutations; shuffle namespace `cmpe401-intent-train-diagnostic|{seed}|{epoch}`.
- Existing single-intent Hungarian objective: 10 L1 + GIoU + 4 classification; AdamW learning rate `1e-4`, weight decay `1e-4`, gradient clipping `0.1`.
- No alternative seed, subset, schedule, learning rate, loss, architecture, early stopping, warm start or extension. No development/confirmation evaluation.

## Endpoint and retained diagnostics

The **final epoch 200** is the sole endpoint. Save raw predictions at epochs **0, 1, 10, 25, 50, 100, 200** for both arms under truthful and paired-swapped answers. These are learning curves, not checkpoint-selection opportunities. Save every epoch's loss/order, final trainable states and exact reload predictions. No external categorical filtering is applied to the primary predictions.

Primary endpoint: count **0–4** of source pairs with both truthful raw top-one intervals reaching temporal IoU ≥0.5 against their respective targets. Four fully solved pairs establish complete memorization of this tiny cohort; one to three establish partial answer-conditioned capacity; zero means capacity was not established under this fixed schedule. At least one resolved pair is constructive evidence on that training pair only. None authorizes development advancement or changes the October 23 negative comparison.

Retain eight-episode hit counts, per-target IoUs, selected intervals/scores, within-pair start/end displacement and truthful-minus-swapped results. Targets have at least a two-second gap, so one answer-invariant interval cannot correctly solve both members. Swapping answers must exactly reproduce the other member's truthful prediction because other inputs are identical. This is an integrity/response-use check, not independent statistical evidence. No significance test or bootstrap.

## Information and execution integrity

Targets enter only the training objective/scorer. IDs and intent indices remain bookkeeping. Reject non-TRAIN labels, extra/missing episodes, source/clip/query mismatch, changed prediction/cache hashes, privileged method/candidate fields or inconsistent answers. The worker explicitly denies network and unselected audit/prior-development-learning file access. Each source uses one verified feature tensor object for both intents; projected features must match except answer bits. The anchor must be answer/swap invariant. Record adapter/head/answer-column gradients, parameter changes, finite losses, unchanged base state and evaluation mode, matched initialization/order and exact final checkpoint reloads. Answer-column weight changes in the anchor can reflect weight decay and do not establish answer use.

Synthetic tiny-random-tensor process E2E checks precede activation: matched updates and final-epoch endpoint, answer-feature isolation, swaps, target/split/identity refusals, cached endpoint reconstruction/tampering, overwrite refusal and interruption classification. Reuse accepted scoped-supervisor process checks for unchanged supervisor code. A timeout, integrity failure or unfinished arm is **incomplete execution**, with no scientific capacity endpoint. Parent rechecks frozen source/input/provenance hashes after the worker and verifies cached metrics/orders/artifacts before accepting completion.

## New resource family

Fresh output identity, source/input/protocol freeze and single-use activation; no old ledger/activation reuse. **600 seconds total**, including **180 seconds conservative setup/QA**, at least **30 seconds controller/reporting**, and at most **390 seconds** supervised execution/controller allowance. Charge greater measured overhead when necessary; never raise/reset a failed cap. CPU two, sampled process-tree RSS ≤3,000,000,000 bytes, minimum 5 GB free disk. Use the accepted Darwin parent-scoped supervisor, global compute lock, source-bound numerical environment and owned sleep guard; no concurrent heavy job. Set a current timezone-aware absolute cutoff immediately before activation within today's authorized window. No media/encoder work or network; original caches/checkpoint only.

The stage ends after reporting its fixed endpoint, regardless of direction. A positive result establishes training capacity only; a negative result does not prove architectural impossibility. Preserve the failed development recipe, all historical protocols and every closed final/confirmation assessment.
