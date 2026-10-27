# Video studio: verified runtime milestone

October26,2026. The [portfolio objective](../../docs/portfolio-objective-20261026.md) targets a distinctive system for both ML and software engineering. This stage implemented a separate local studio connecting retrieval, one optional reply, bounded recovery, playback controls and replay. It preserved every closed scientific cohort and all historical negative findings. The backend is operationally verified; actual browser/TCP acceptance remains unfinished.

## Implemented behavior

The [session engine](../../src/clarify_video/studio_session.py) accepts prediction-only inputs and locks a single reply. It implements filtering, recovery only when no original is compatible, and an always-search comparison strategy. It records unsure, unresolved results, exhausted budget, failure and cancellation explicitly. Compatible-but-wrong candidates remain a limitation; this router cannot detect absent targets or estimate optimal retrieval-again value.

The new [predictor](../../src/clarify_video/studio_model.py) uses the unchanged released Moment-DETR/CLIP components through an owned initializer, with Torch intra/inter-op2 before construction. Physical crop inference has its own hash/duration/ffmpeg provenance and isolated feature cache; its endpoint seconds map once to the original timeline. This is a new runtime, not a reproduction of the historical cached-feature crop control.

The [API/runtime](../../docs/video-studio.md) adds local-only serving, asynchronous owned workers, exact request/provenance boundaries, source freezing, persistent session/operation claims, restart/concurrency refusal, resource accounting and deterministic trace replay. The new [workbench](../../web/studio/README.md) has a query, playable interval, one clarification, cancellation, explicit unresolved/error states and optional resource/replay details. It uses memory-only browser state and never opens the participant workflows.

## Real operational result

The [prospective protocol](../../docs/video-studio-runtime-20261026.md) fixed a generated12-second flash sequence, query `A light flashes in the center of the screen.`, scripted reply `overlap`, and `always_search`. No annotations, intended-target interval, participant response, quality score or training entered the run. The scripted reply was not chosen from model outcomes.

| Stage | Worker wall time | Sampled peak RSS | Feature cache | Search support |
| --- | ---: | ---: | --- | --- |
| Initial retrieval | 7.076573s | 1,159,643,136bytes | Cold | [0,12]seconds |
| Physical crop retrieval | 5.759162s | 1,307,754,496bytes | Cold | [4,12]seconds; measured crop duration8s |

The initial shown interval was[8.216783,10.569149]. The final selected interval was[8.659095,10.562383], from the recovery candidate pool. This timestamp change is **not evidence of improved retrieval quality**. The smoke demonstrates nonzero crop-offset execution, compatible selection, full pipeline completion and offline replay.

Combined worker time was12.835735seconds. The immutable charge was**312.835735/600seconds**, including180QA and120verification/report reserve. Torch used2intra/2inter threads; crop and encoder decoder/filter/output settings were1. Both workers ended cleanly without forced cleanup. Main verification recorded8ended worker/controller/descendant identities; independent review additionally checked the server owner, for9ended identities. Ledger idle, activation consumed, one persistent session and one claim per operation. No retry or extra model run followed.

There were two localizer retrieval forwards and two video/two text encoding requests. These are higher-level request counts, not a claim that every internal neural operation ran only twice. Cache-hit performance and representative latency distributions were not measured. This single generated-video execution is not a general performance benchmark.

## Verification and reproduction evidence

- **62 required regressions** and **33 grouped process checks** passed: session8, predictor5, HTTP7, lifecycle4, UI presenter7, public pipeline command2. The lifecycle suite exercised cancellation, abrupt parent death,20synthetic sessions across restart and byte-tampered result refusal. [Readiness/source bindings](readiness.json).
- The HTTP checks used real framing/handlers over socketpair/stdio, with actual subprocesses, resource supervision and MP4 byte-range serving. They do not establish actual TCP/browser behavior.
- [Asset preflight](asset-preflight.json) checked29upstream Git blobs and the pinned CLIP SHA. [Runtime metadata](runtime-versions.json) rechecked all28installed model-environment pins after the smoke, with no package changes or extra forwards. The real model Python was3.12.14; the controller Python was3.12.16.
- [Independent cached review](independent-review.json) checked61current source/asset hashes,8readiness receipt hashes,2seals/24distinct session artifacts, activation/operation/request/config/ledger bindings, both cold caches and their four finite float32 arrays, the three-event trace and compatible selection. It performed no inference or scoring.
- [Pipeline receipt](pipeline.json), [replay](replay.json) and [58-file frozen source archive index](frozen-source-index.json) preserve the execution. The original run and byte-identical source archive are local under `outputs/video-studio-operational-main-20261026/`. Original manifest/activation were not rewritten. Raw head tensors were not retained, so independent review does not claim numerical head-output remapping from saved tensors.
- The [portable replay proof](portable-replay.json) passed actual recorded-session replay and all8session checks in an empty standard-library environment with NumPy/SciPy/Torch absent. Its seven source files include the JSON helper omitted in the preserved first packaging attempt. Bundle: `outputs/video-studio-replay-bundle-complete-20261026/video-studio-replay.zip`, SHA-256 `5fe5f6156eead98f7bf2af41e5b5d57083b82d192f78e5b46b241aef8752c725`. This is decision replay, not numerical inference reproduction.
- A [six-package isolated copied controller](light-controller.json) passed the7HTTP checks without NumPy/SciPy/Torch/TensorFlow. This is not fresh public dependency installation; the main runtime and historical fresh-install receipts keep their own scopes. The complete optional controller lock and shared directory/lock layout are documented in the [studio guide](../../docs/video-studio.md).

Source export omits operational outputs, raw caches, weights, browser profiles and media. The separate ignored replay bundle intentionally contains only locally generated original/crop media; it includes no participant or third-party footage. A source-only clone has the code, tests and instructions, not those local operational assets. Hash chains verify consistency of an unsigned record, not human authentication or immunity to rewriting a whole legal history.

## Remaining acceptance task

Fresh browser launch and TCP listening were refused by the agent runtime; the CUA browser inventory was empty. Hallmark static lint reported0FAIL/0WARN with documented waivers, and UI presenter checks passed. No successful screenshots, browser interaction, rendered-layout or playback acceptance is claimed.

The prepared single-command Terminal acceptance is:

```sh
PYTHONDONTWRITEBYTECODE=1 ../time-series-benchmark/.venv/bin/python -B \
  scripts/verify_studio_browser.py --output outputs/studio-browser-terminal-check-20261026
```

Run from the video project directory in normal Terminal. It uses the installed Brave/Puppeteer tooling with a fresh isolated profile, generated fixture predictions, actual TCP, both playback intervals, desktop/phone screenshots, downloaded-trace replay and final resource closure. It loads no models and accesses no prior browser/participant state. The output path must be fresh. Its source/CLI syntax is checked; the runtime-dependent acceptance itself has not passed here.

The new supervised wrapper also owns the helper and detached browser descendants. [Two additional process checks](browser-supervision.json) passed synthetic timeout/failure cleanup with zero browser/model launches. They are separate from the33pre-smoke check groups and do not constitute visual acceptance. Both ordinary execution and the alternate Node runtime refused loopback listening; no weaker network scope was used to force a pass.

Once visual/playback acceptance is available, the next portfolio work is a representative demonstration and prospectively justified quality/cost evidence. The current functional smoke is not held-out improvement, actual-human-benefit, algorithmic novelty, SOTA or complete résumé readiness. It does not justify another fit, a revised assumption grid, a redraw or reopening closed assessments. All24internal/38development/120confirmation sources and participant/browser storage remained excluded throughout this engineering stage.
