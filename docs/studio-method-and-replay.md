# How the video studio makes and records a decision

I built the player around three decisions. When should it ask a question, when can it select another clip from the original results, and when should it search again? The released Moment-DETR and CLIP models supply the intervals and scores. I implemented the decision rules, the model adapter with a fixed search budget, the local service and interface, the process controls and the replay system. The separate question-value analysis uses a fixed list of candidates, so it cannot tell whether another search would find a missing moment.

```mermaid
flowchart TD
    A[Video SHA + query + checkpoint SHA] --> B[Initial localizer: ranked intervals]
    B --> C[Show original top interval]
    C -->|Finish or unsure| D[Keep shown interval]
    C -->|One categorical reply| E[Find compatible originals]
    E --> F{Frozen strategy}
    F -->|Filter| G[Best compatible original or unresolved]
    F -->|Conditional: originals exist| G
    F -->|Conditional: empty; or always-search| H[Lock one physical crop region]
    H --> I[Owned crop/localizer worker]
    I --> J[Map crop seconds to original seconds]
    J --> K[Best compatible original or new interval; otherwise unresolved]
    B --> L[Append prediction/provenance event]
    D --> L
    G --> L
    H --> L
    K --> L
    L --> M[Hash-bound trace; pure replay without a model]
```

## How the player uses a reply

The engine's input is exactly query, duration, video/checkpoint SHA, backend, region and up to ten ranked interval/score objects. Initial support covers the configured clip; recovery support must equal the already recorded request. Extra fields, foreign provenance and edited stored state are refused. No target interval or future reply is accepted. The reply becomes available only after the initial result.

An interval is compatible with a reply according to the shared categorical temporal rule. Filtering takes the compatible interval with highest model score. Conditional recovery requests one crop only if that set is empty. Always-search requests one whenever the scripted or actual categorical reply has nonempty crop support. The region comes from the fixed two-second-grid rule. Both recovery variants combine compatible original/new candidates; ties keep original order. This is an explicit heuristic. Scores across contexts are uncalibrated, and a compatible interval can still be wrong.

A recovery attempt is charged when requested, even if it fails. The engine records failure, cancellation, exhausted budget, unsure and unresolved results. Unresolved means the permitted process did not select an interval; it does not mean the event is absent from the video.

## Reproducible systems behavior

The interface sends one configured query and strategy to a same-origin local API. The service persists the session/call claim before starting work, so restarting the service does not restore a consumed call. A workspace has one server owner; stages share the course compute mutex. The controller owns worker/descendant PID and creation-time identities, samples their memory and terminates matching owned work on cancellation or parent death. These are measured cooperative process controls, not adversarial containment.

The real adapter initializes Torch with two intra/inter-op threads before model construction. Physical crop decoding/filtering/output uses one ffmpeg thread. Original media, crop, checkpoint, feature recipe and cached feature bytes have separate hashes. The source freeze binds executable code and protocol. A finite ledger accounts for setup/report reserves and model-stage wall time; failed attempts remain in that history.

See the [generated real-model report](../reports/video-studio-20261026/summary.md), [actual browser checks and export correction](../reports/studio-browser-fix-20261026/summary.md), and [prospective natural demonstration](video-studio-natural-20261026.md). The browser checks use generated fixtures; they are separate from model operation and quality evaluation.

## What replay proves

Replay verifies the event chain, exact target-free fields, provenance, legal transition order and recalculated selected state using only the Python standard library. It does not rerun the encoder/localizer, authenticate a human, sign an artifact or prevent someone creating a different entire legal unsigned history. The version1 format preserves typed JSON numbers: save the server response bytes rather than parsing and reserializing it through JavaScript.

Closed-run verification uses the exact archived engine and source hashes. It checks seals, cache bytes, ledger and process closure and reports any subsequent working-tree changes. It never updates an old manifest or weakens the active runtime's source check. Integrity can pass for a failed operational run; operational completion itself says nothing about accuracy.

## Why search again?

A ranking rule can only pick from the clips the model found. If none of them contains the right moment, changing their order won’t help. In [earlier experiments](related-experiments.md#earlier-studies), simple rules beat several learned alternatives. The [routing comparison](../reports/studio-routing-20261027/summary.md) records which searches helped, which failed and what each cost. The decisions can be replayed without a model. The results do not establish an optimal strategy, a lead over the best published systems or a benefit for real users.
