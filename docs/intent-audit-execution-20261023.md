# TRAIN/development information and cheap-control audit — October 23, 2026

Prospective execution protocol. No real prediction, quality scoring or fitting has run under this protocol. The October 20 [design](intent-study-20261020.md), metadata plan and resource pilot remain unchanged. Astra reviewed the scientific construction and concrete provenance/resource issues during implementation. This protocol does not activate a laptop window.

## Fixed scientific inputs

Use only `outputs/intent-plan-20261020/manifest.json`, SHA-256 `79a518711befe5d2c119b26e075eb422e0ce7959b6b68e392e3a85a558d781f1`. Preserve all 400 source groups in order, the preselected clip/query/intent pair, original 1,281 exclusions, and 200 TRAIN / 80 development / 120 reserved confirmation allocation. Process only the 145 annotation-eligible TRAIN and 52 development rows. No redraw, replacement query, enlarged pool, or target change after predictions. Confirmation receives only the metadata disposition `confirmation_not_inspected`; never produce its predictions or outcomes.

The coordinator alone reads the privileged manifest/episode labels. The original worker receives only source/clip/query identity, query text, duration, split and pinned media URL. It produces the original ten ranked proposals using fresh run-local media/features. No pilot cache is silently reused. Reconstruct both truthful intended-occurrence responses from each original rank-one shown interval with the unchanged historical preparation script. Keep the pair only when the two answers differ. Eligibility is conditional on annotations and predictions; it is not natural-query prevalence or demonstrated human understanding.

Crop workers receive only exact `method_inputs`, cache/prediction provenance and a bookkeeping episode key. That key is never a feature. Target coordinates, reference pairs, intent indices, correctness, labels and screening counts are not method inputs. Reject unknown/privileged fields, confirmation original rows, wrong source/clip identity, changed jobs, checkpoints, runtime pins, sources or caches before method execution. The target-free API is a research information boundary, not an operating-system security sandbox.

## Controls and retained evidence

1. **Original:** retain rank one, deliberately ignoring the available answer.
2. **Same-feedback filter:** use the existing categorical filter on the same original ten proposals, shown interval and answer; highest compatible score, original rank-one fallback when none qualify.
3. **Frozen crop:** use `feedback_protocol.crop_plan`, `feedback_model.crop_inputs`, the original frozen model in evaluation/no-gradient mode, then `map_crop_candidates` and `pool_candidate`. Earlier uses `[0, shown.start]`, later `[shown.end, duration]`, overlap extends one shown width on each side. Round outward to two-second feature bins, rebuild crop temporal endpoints, retain the same text features and map normalized center/width predictions through nominal crop length. Pool response-compatible crop and original proposals; original proposals win exact score ties. A nonexistent crop returns original rank one. This is the existing original-plus-crop comparator.

Retain original media path/size/hash, feature cache path/size/hash, frame/token counts, original prediction identity/hash, initialization/worker resource receipts, per-case wall and feature/localizer times. Each crop receipt retains the same source/clip/query, original prediction/cache hashes, frame count, crop plan, raw normalized outputs, mapped proposals and selected interval/score. Offline verification reconstructs mapping/pooling and all original/filter selections; it does not rerun neural inference. Bound code, job/config and process receipts establish which implementation generated raw outputs. Preserve all paired episodes and scores, including valid no-crop/no-compatible fallbacks.

## Screening and gate

Every original allowlisted row must have a terminal disposition before a scientific gate can pass. An absent entry in the pinned mirror is recorded once as missing media/prediction, with no retry/replacement. A download, decode, model, crop, provenance or resource failure ends execution as **incomplete**; completed cases, attempted identity, unattempted remainder, partial files and maximum cumulative byte reservation remain evidence. A failed crop is never a localization miss and its source is never silently dropped. Partial support is not interpreted even if observed floors happen to pass.

On complete execution, reconstruct all 400 historical screening rows and use the unchanged source-paired scorer. Select one strongest cheap control globally on development by source-averaged success at IoU≥0.5, then mean IoU, then fixed order original/filter/crop. This is not a per-source oracle. Require ≥80 informative TRAIN sources, ≥30 development sources, earlier/later/overlap represented in development, and ≥10 development sources where the strongest comparator misses at least one of the two episodes. A ceiling or failed support ends the extension without redraw. A pass permits preparing a separate reviewed fitting protocol; fitting remains false. The attainable descriptive next target is `c + 0.2*(1-c)` for strongest-control success `c<1`; support floors are not a power guarantee.

## Runtime authority and immutable accounting

`freeze` binds this protocol, all implementation/vendor sources, historical metadata dependencies, pinned local model/CLIP hashes, mirror inventory and exact installed video package versions. It does not establish runtime authority. `prepare` subsequently requires a new absolute timezone-aware cutoff, a 420–14,400-second family cap and a passing current **non-model process-tree supervision receipt**. A new single-use activation must bind that manifest, current user instruction, same cap/two threads/3 GB bound, authorization within one hour and an unexpired expiry no later than the cutoff. No historical activation, cutoff or ledger is reused/reset.

Charge a conservative 300-second setup/synthetic-QA debit, both workers/initializations and failures, coordinator work, and at least 45 seconds for ending/reporting. The same cap and absolute cutoff cover both original and crop stages; crop has no fresh budget. Use one shared heavy slot, two numerical threads, sampled process-tree RSS≤3,000,000,000 bytes, 120 seconds/source with cleanup allowance, 45,000,000 bytes/source, 9,000,000,000 cumulative payload bytes and 5,000,000,000 bytes free disk. Persist byte reservations before reads; preserve partials. These are safety limits, not a promise that the cohort will complete. A hard limit yields incomplete execution and no automatic restart.

The shared historical supervisor supplies owned PID/create-time receipts, descendant capture, memory sampling and termination. Sleep prevention is bound to the owned supervisor and ends with it. Current sandbox runtime denies `psutil.children` via macOS `sysctl`. Production therefore refuses **before consuming authority or spawning models** here. Synthetic direct-child fixtures verify the scientific pipeline, provenance/refusals and ledger arithmetic, but do not verify descendant cleanup/memory enforcement. The non-model supervision acceptance command must pass in a capable runtime before any production preparation/activation. Preserve its refusal receipt; never waive this prerequisite or claim the direct-child fixtures proved it. Unexpected supervisor exceptions require inspection, never an automatic rerun.

## Reproducible preparation

From the video project root, with bytecode writes disabled and numerical threads set to two:

```sh
../time-series-benchmark/.venv/bin/python -B tests/e2e_intent_audit.py --output outputs/intent-audit-qa-NEW
.venv/bin/python -B tests/e2e_intent_preflight.py
.venv/bin/python -B tests/e2e_feedback_model.py
# Non-model lifecycle acceptance; refuses safely in a restricted runtime:
../time-series-benchmark/.venv/bin/python -B scripts/run_intent_audit.py supervision-check --output outputs/intent-supervision-NEW
# Metadata/source/model-byte hashing only; no model initialization:
.venv/bin/python -B scripts/run_intent_audit.py freeze --output outputs/intent-audit-freeze-NEW
```

Only after the missing current availability and budget are supplied, use `prepare --freeze ... --output ... --hard-stop ISO8601 --seconds-cap N --supervision-receipt .../supervision.json`. Inspect/bind its new manifest in the activation JSON; `run --prepared ... --activation ...` supervises execution. `verify --prepared ...` checks retained complete-run provenance without neural inference. Use fresh paths on every invocation. The shared dependency layout follows [SHARED-REPRODUCTION.md](../../SHARED-REPRODUCTION.md).

No real model run, new quality score, learned comparison, confirmation assessment, participant/browser access or publication is authorized by this file. The only user inputs needed for real execution are current laptop availability and maximum runtime; a capable runtime and passing supervision check are additional technical prerequisites.
