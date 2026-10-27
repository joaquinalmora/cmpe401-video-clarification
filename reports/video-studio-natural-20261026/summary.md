# Fixed natural-video studio demonstration — October26,2026

The complete target-free pipeline ran on the predetermined first source in the existing70-fitting-source order:150seconds, query “A lady talking while she walks on the street,” one prospectively scripted **later** reply. [Frozen protocol](../../docs/video-studio-natural-20261026.md), [results/resources](result.json), [archived verification](archive.json). No target annotation, quality scoring, training, actual human answer or alternative clip was used.

| Policy | Selected seconds | Logical localizer requests | Recorded reason |
| --- | --- | --- | --- |
| original | 90.438–122.330 | 1 | finished_without_question |
| filter | 128.699–138.594 | 1 | compatible_original |
| recover_if_empty | 128.699–138.594 | 1 | compatible_original |
| always_search | 130.664–138.802 | 2 | recovery_selected_compatible |

![Recorded selections, without target annotations](recorded-selections.png)

All four traces replay. Filtering and conditional recovery kept the same compatible original; conditional recovery therefore requested no crop. Always-search requested one physical crop[122,150] and selected a different compatible interval. **Which interval is better was not assessed.** Compatibility and a changed timestamp do not imply accuracy. Model scores across crop contexts are uncalibrated.

The actual shared execution consisted of one initial and one crop retrieval: **24.833257worker seconds**, sampled peak **1,207,451,648bytes** (1.207GB). Both feature accesses were cold; two localizer head forwards and two video/text encoding requests each. The28secondcrop was physically re-encoded, not sliced from historical features. Measured costs are shared operational observations, not independently timed per-policy interactive latency.

The ledger is idle and consumed at324.833257/600chargedseconds, including180QA and120reportreserve. The closed verifier checked58archived workspace sources,4additional outer-contract sources,3pinned assets,12opaque input bindings, sealed requests/results/caches and **12ended process identities**. No source drift at closure; original manifests/activations remain immutable. Bridge transport exercised the real API handler; this was not a new natural-video browser capture. The separately completed browser fixture checks remain their own evidence.

Synthetic prerequisites: [selector5](selection-checks.json), [coordinator5](coordinator-checks.json), [outer archive8](outer-archive-checks.json), [existing archive10](archive-regressions.json), [fit-only normalization9](normalization-checks.json), [routing/simulation/scoring5](routing-checks.json). Required62regressions passed before this stage. The new files do not alter the historical science or legacy code paths.

A separate provenance preparation now verifies all70fitting videos,762,671,415bytes, against historical per-case hashes. Its decoder receives only the70prelocked TRAIN row indices; other outcome rows are skipped as opaque bytes. No feature arrays or targets are opened. This prepares the [distinct reused-TRAIN routing benchmark](../../docs/studio-routing-benchmark-design-20261026.md); it supplies no quality score by itself.

The result is a natural-media operational illustration, not held-out evaluation, human benefit, an optimal policy or SOTA. Third-party natural video remains under ignored outputs and is omitted from source exports. A local portable replay bundle contains prediction-only traces/source and no media or weights. Complete résumé readiness still requires a concise author-defensible walkthrough and appropriately bounded quality/cost evidence; existing paper/slides remain dated scientific candidates.


Recreate the selection figure without inference, using the controller/reporting environment:

```sh
MPLBACKEND=Agg MPLCONFIGDIR=outputs/studio-plot-config ../time-series-benchmark/.venv/bin/python -B scripts/plot_studio_selections.py --input reports/video-studio-natural-20261026/result.json --output outputs/studio-selections-new.png
```

The figure was visually checked after correcting an overlapping footer; the first render is retained under ignored outputs. It contains timestamps only, no third-party frame or target annotation.


The [four prediction-only traces and replay instructions](traces/README.md) are included in the source candidate. They permit actual recorded-session replay without ignored media/weights or local experimental outputs; [byte-copy hashes](trace-copies.json) match the verified portable bundle.
