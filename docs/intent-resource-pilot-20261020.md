# Eight-source fresh-media resource pilot — October20,2026

Astra approved this resource-only stage under the user's overnight availability. It must run only after the completed time-series controller and every worker have exited. The [intent-study design](intent-study-20261020.md) and [reviewed400-source plan](../reports/intent-preparation-20261020/real-plan-verification.json) remain fixed. No new learned comparison, target scoring or confirmation inference is authorized here.

## Frozen sample and information

Choose the **first four annotation-eligible training rows and first four annotation-eligible development rows in existing frozen manifest order**, preserving clip/query choices. No confirmation, replacement, retry or outcome-based selection. Hash-bind `outputs/intent-plan-20261020/manifest.json`, reviewed source exclusions, pinned mirror inventory, all worker/preprocessing/vendor sources, current environment lock/actual28package versions, and existing Moment-DETR/CLIP checkpoints.

Worker rows contain only source/clip/query identity, query text, duration, split and pinned media URL. Annotation windows/intended pairs/target indices/IoUs/correctness never enter worker rows. The worker may hash the bound metadata file for integrity but does not parse its references. Original predictions are retained separately for a later permitted information audit; no quality/feedback/localization score is computed tonight.

## Immutable limits

New independent **600second family** including synthetic/real-pipeline QA, initialization, every launched worker/failure and ending/reporting. Conservative60second setup/QA debit; reserve30seconds for reporting/ending. One worker, CPU numerical libraries2threads, sampled process-tree RSS≤3,000,000,000bytes, **120seconds per source including cleanup allowance**, absolute08:45October21Vancouver cutoff. The prior TS/other ledgers are not reset or reused.

45,000,000payload bytes/source,360,000,000total; require5,000,000,000bytes disk free before and throughout collection. Public pinned mirror only; no paid services or model downloads. HTTP redirects may follow the pinned public artifact URL, but no failed-request retries are configured. Persist byte reservation before each read, refund only successful unread allowance; preserve partial bytes and files after failure. Source and total ceilings use cumulative reservations. No fitting or model updates.

Load original localizer and CLIP weights once in the worker. Preserve original0.5fps/224center-crop/image normalization/77-token text settings and all prediction mathematics. The new loader sets decoder/filter/output threads to1; Torch/numerical threads2. A generated-media E2E verifies exact frame tensors against upstream; this does not prove identical behavior across all codecs. Feature caches and downloaded media live only beneath the new run, so old caches cannot make this a warm-cache resource estimate.

A per-source controller watcher signals at100seconds, leaving20seconds of the120second limit for cleanup; worker checks conservatively at95seconds between stages. Shared owned-process supervision captures descendants, samples memory, enforces aggregate/window limit and terminates owned children. Disk reserve is sampled throughout. Native calls may need forced termination; record partials. One failure, missing weights, changed identity/preprocessing, resource stop or user cancellation ends the pilot; never restart or replace a source. Unexpected controller death requires inspection, no automatic continuation.

## Retained evidence and interpretation

Keep supervisor/worker/sleep-guard PID and create-time receipts; per-source download, feature, localizer and total stage times; initialization separately; payload reservations/media size/hash; frame/token counts; cache sizes/hashes; original intervals/scores and hashes; completed/attempted/failure identities; peak sampled RSS and actual supervised wall cost. Forced worker exit must recover committed earlier cases and maximum cumulative payload watermark, not sum cumulative counters or erase successful cases.

Report completed/planned count, observed throughput and longest successful source. Eight cases are an early resource estimate, not a reliable tail-runtime forecast, statistical power result, accuracy result or human-benefit evidence. Download/init and feature/model costs remain distinct. At completion or partial stop, stop video execution. Full cheap-control/headroom analysis remains a future scientific stage with its own frozen execution plan/budget.

## Checks and commands

Synthetic local HTTP/real-process E2E covers complete8, failure without retry, payload refusal, per-source timeout/owned-child cleanup, abrupt worker exit with committed-partial accounting, and runtime mismatch before initialization, and a user stop before worker launch. No real models/data enter those fixtures. [Process contract](../tests/e2e_intent_resource.py). Generated local clip equality check uses no weights/network: [decode E2E](../tests/e2e_intent_decode.py). QA and all repeated synthetic regression rounds are conservatively covered by the60second debit; if new real-pipeline QA exceeds that allowance, debit its actual cost before launch or stop for insufficient budget.

Prepare with the VIDEO environment so actual pinned runtime versions are checked; supervise with the existing TS environment providing psutil. Worker identity uses PID/PPID plus shared supervisor create-time ownership checks; it does not require psutil in the video environment. Existing checkpoints must hash-match before preparation; no installation occurs.

```sh
.venv/bin/python -B scripts/run_intent_resource.py prepare --intent-plan outputs/intent-plan-20261020 --output outputs/intent-resource-20261020 --hard-stop 2026-10-21T15:45:00+00:00
# A fresh single-use resource-only activation binds this manifest and user window.
../time-series-benchmark/.venv/bin/python -B scripts/run_intent_resource.py run --prepared outputs/intent-resource-20261020 --activation outputs/intent-resource-20261020/activation.json
```

Sleep prevention is tied to the owned supervisor and ends with it. No new heartbeat/old queue, publication, push, PR, messaging or submission. Preserve historical finals, weather, raw models and all actual participant/browser state.
