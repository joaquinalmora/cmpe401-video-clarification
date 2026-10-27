# Local video-search studio

The studio connects a prediction, one optional reply, bounded recovery and replay. It is separate from the historical human-study pages and scientific evaluators. The existing released Moment-DETR/CLIP components supply predictions; the session logic, runtime supervision, API and interface are project code. The recovery rule is explicit and heuristic, not a learned or optimal compute policy.

For the separate fixed quality/cost comparison, follow [routing preparation and reproduction](studio-routing-reproduction.md). Its supervised media preparation and batch execution have distinct provenance, passing-evidence requirements, caps and single-use activations.

## Try the generated fixture

For a new source copy, follow the [standalone quickstart](quickstart.md). It needs six lightweight packages and no sibling scientific environment or model `.venv`. From an already configured implementation checkout, the existing [shared controller environment](../../SHARED-REPRODUCTION.md) remains usable:

```sh
PYTHONDONTWRITEBYTECODE=1 ../time-series-benchmark/.venv/bin/python -B \
  scripts/video_studio.py demo --output outputs/studio-demo-new --port 4018
```

Open the printed `http://127.0.0.1:4018` URL. Each invocation needs a fresh output directory. Search, play the shown interval, choose one reply, inspect the selected result and download its trace. Synthetic mode visibly labels generated video and fixture predictions. No model is loaded by this command. Stop with Ctrl-C; owned work is cancelled and its receipts retained.

**Five actual TCP/browser interaction, playback and layout checks passed** in the [normal-Terminal run](../reports/studio-browser-fix-20261026/summary.md); its desktop/phone screenshots were inspected. The wrapper failed afterward because the harness reserialized trace numbers. It now preserves raw response text; offline transport/replay checks passed. The original failure remains, and the reconstructed replay is not a new browser capture. No repeat Terminal action is currently required. For a future fresh browser acceptance run:

```sh
PYTHONDONTWRITEBYTECODE=1 ../time-series-benchmark/.venv/bin/python -B \
  scripts/verify_studio_browser.py --output outputs/studio-browser-acceptance-new
```

It starts a generated-fixture server on a local ephemeral port, launches the installed Brave browser with a fresh isolated profile, checks actual playback/interaction, saves desktop/390px/320px screenshots, verifies trace replay and closes the processes. It never reads existing browser profiles/storage or participant answers. The existing local Puppeteer Core25.16.0 installation is optional QA tooling. `--browser` and `--puppeteer-module` can select other explicitly installed tooling. No Node package is required for ordinary app use.

The supervised wrapper owns the acceptance helper and its detached browser descendants with PID/create-time verification, a180second limit and sampled3GBbound. Its two process checks prove cleanup on synthetic timeout and failure, without launching a browser. The underlying frozen helper remains preserved; the wrapper adds lifecycle protection around it. A passed synthetic cleanup check is not browser acceptance.

## Standalone controller option

The real smoke used the sibling time-series environment for control; the model worker used the unchanged video environment. A smaller controller can instead use the complete six-package lock under ignored outputs. The reused range helper transitively imports Requests, so the earlier psutil-only `requirements-studio-control.lock.txt` is an extra dependency pin, **not a complete standalone environment**.

```sh
python3.12 -m venv outputs/studio-controller/.venv
outputs/studio-controller/.venv/bin/python -m pip install -r requirements-studio-standalone.lock.txt
```

Use that Python in place of the sibling controller Python. The [October 27 first-use check](../reports/studio-first-use-20261027/summary.md) actually installed the six packages into a new environment from the offline wheel cache, then passed the seven API/replay checks in a fresh source copy with no model `.venv` or scientific packages. It exposed and fixed the former synthetic-worker dependency on the model interpreter. The earlier [copied-distribution proof](../reports/video-studio-20261026/light-controller.json) retains its narrower original scope. Fresh public-network installation and current TCP/browser playback are not part of the new receipt. The reused supervisor still requires the directory name `video-clarification/` under a writable parent and creates its shared coordination lock directories; no sibling project source is imported. The backend requires macOS/Darwin; no Linux/Windows supervision result is claimed. Real model workers still need `.venv`, the unchanged main lock and pinned assets described in [reproduction](reproduction.md). Restore assets in an independent checkout rather than rerunning historical scoring commands in the evidence workspace. No scientific training or asset bootstrap was performed in this first-use stage.

## Runtime contract

```mermaid
flowchart LR
    V[Configured video and query] --> W[Owned prediction worker]
    W --> S[Prediction-only session engine]
    S --> P[Playable shown moment]
    P --> R[One optional reply]
    R --> D[Explicit recovery strategy]
    D -->|Compatible original| F[Select original candidate]
    D -->|One permitted search| C[Physical crop and prediction worker]
    C --> M[Map crop seconds to video seconds]
    M --> S2[Select compatible original or new candidate]
    S --> T[Hash-bound session trace]
    S2 --> T
    T --> Q[Standard-library replay without inference]
```

The public module [studio_session.py](../src/clarify_video/studio_session.py) owns the transitions. Initial method inputs contain query, duration, candidate intervals/scores and video/checkpoint provenance; no target labels or future replies. Exactly one reply may follow the initial prediction. Finish keeps the shown result without a question. Unsure also keeps it and records that no confirmation occurred.

`filter` selects the highest-scored compatible original; no compatible result is explicit. `recover_if_empty` searches only when no original candidate has the requested relation. `always_search` is a comparison strategy that searches once after a categorical reply. A compatible-but-wrong candidate cannot be diagnosed from relation alone. Exhausted budget, empty support, failure and cancellation are recorded rather than relabelled as successful recovery. The fixed-candidate question-value core remains separate: it does not estimate retrieval-again value or target absence.

The configured video is copied under the new workspace, limited to150seconds/100MB. Recovery uses the locked two-second-grid region, physically re-encodes it with one ffmpeg decoder/filter/output thread, and maps crop-relative endpoint seconds by adding the region offset. This differs from historical feature-slicing crop controls. Model scores are not calibrated probabilities or guaranteed comparable across crop contexts.

The [runtime](../src/clarify_video/studio_runtime.py) starts one owned worker at a time, uses the shared compute mutex and records PID/create-time identities, sampled RSS and an immutable charge ledger. Torch intra/inter-op threads are2 before initialization. Session/call claims persist across restart; the same workspace cannot have two servers. Parent death and cancellation terminate owned work. Source, query, media, checkpoint, crop and feature-cache hashes make execution reviewable. Sampled limits are not an adversarial containment guarantee.

The [local API](../src/clarify_video/studio_server.py) binds127.0.0.1, checks Host/Origin, accepts exact bounded JSON fields, serves only configured assets/media and supports byte-range seeking. Browser state is memory only. Study pages, participant storage, telemetry, accounts, uploads and external services are absent from this workflow.

## Live processing and replay

Real processing needs a separately prepared/frozen workspace and current finite activation. The [October26 protocol](video-studio-runtime-20261026.md) and [completed operational report](../reports/video-studio-20261026/summary.md) demonstrate one generated-video run; its activation is consumed. Do not reuse/reset it. A live configured video may be supplied to `video_studio.py prepare --mode live --video PATH --output FRESH_PATH`; subsequent activation is explicit. Prefer browser-compatible H264MP4 for preview; other decodable containers/codecs do not have a verified browser-playback result.

Replay an exported trace without loading models:

```sh
python3 -B scripts/video_studio_session.py replay \
  --input outputs/saved-trace.json --output outputs/replay-new.json
```

The pure CLI/core need the standard library; retain its `scripts/preflight_intent_audit.py` JSON helper when copying source. Replay checks chained hashes, typed fields, provenance, transitions and selection against recorded predictions. It does not authenticate a human, prevent rewriting an entire unsigned legal history or reproduce encoder/head numerics. Raw head tensors were not retained in the operational smoke.

The portable replay bundle in `outputs/video-studio-replay-bundle-complete-20261026/` includes seven source files, the recorded scripted session and generated original/crop media. Its empty-environment replay and eight process checks are separate from live-model reproduction. New authoring/visual/quality work must preserve the dated source archive and original consumed run rather than rewrite its evidence.


## Fixed natural-video follow-up

The [natural demonstration](../reports/video-studio-natural-20261026/summary.md) uses the predetermined first existing fitting source and a scriptedlater reply. Four policies share the same initial prediction; always-search owns the sole physical crop. Conditional recovery finds a compatible original and skips that crop.24.833worker seconds/1.207GBsampledpeak are shared execution measurements, not independent policy latency or accuracy. All12recorded process identities ended; the fresh activation is consumed. Do not reuse/reset it.

The [method explanation](studio-method-and-replay.md) describes selection/recovery/replay guarantees. The local `outputs/studio-natural-replay-bundle-20261026/studio-natural-replay.zip` contains all four traces and standard-library source with no third-party media, model weights or annotations. Its [receipt](../reports/video-studio-natural-20261026/portable-replay.json) verifies four replays and eight existing session checks in an environment without numerical libraries. The runnable generated fixture above remains the shareable visual demo.


A source clone also includes [four natural-demo traces](../reports/video-studio-natural-20261026/traces/README.md) and commands to replay them without media/weights. These prediction-only JSON artifacts are deliberately shareable; they contain no annotation target or actual human answer.


## Batch-worker identity supplement

The new routing benchmark's worker checks its own recorded PID/create-time identity. Its model environment additionally needs `psutil==7.2.2` from [requirements-studio-batch.lock.txt](../requirements-studio-batch.lock.txt):

```sh
.venv/bin/python -m pip install -r requirements-studio-batch.lock.txt
```

This is an optional supplement after the unchanged main28-pin lock. [Actual installation receipt](../reports/studio-routing-preparation-20261026/worker-environment.json): the single package was installed offline from the existing local wheel cache; native import/own process identity and all28original pins passed in Python3.12.14. This does not claim a fresh reinstall of the entire model stack or the complete standalone controller lock. Historical generated/natural runs retain their original environments and receipts. Batch execution still requires current tests, frozen inputs and a new single-use activation.
