# Fixed media preparation completed

All 70 existing fitting videos passed the separately frozen, target-free preparation. The 29 conforming originals remain byte-identical at their original paths. The 38 slight overhangs and three short extents produced separate CFR30 H.264 derivatives under one fixed whole-clip trim/pad recipe. Source/query identities, declared durations, fitting membership and all 140 intended intervals remain unchanged. No source was dropped, replaced or retried.

This changes preprocessing for 41 clips. Re-encoding is lossy, and holding a final frame does not recover missing visual evidence. All four benchmark policies receive the same configured media. Original bytes and hashes remain preserved as a separate provenance layer.

| Measured scope | Result |
| --- | ---: |
| Original source files | 70, totaling 762,671,415 bytes |
| Configured media, including unchanged originals | 858,271,827 bytes |
| Transformation classes | 29 identity, 38 overhang, 3 padding |
| Supervised worker wall time | 861.592 seconds |
| Full charge | 1,281.592 / 1,800 seconds |
| Conservative QA and verification/report reserves | 300 + 120 seconds |
| Sampled process-tree peak | 95,010,816 bytes |
| Independent closed verification | 5.680 seconds, within its 120-second ceiling |
| Recorded process identities ended | 132 |
| Model calls / annotation scoring | 0 / 0 |

[Result and frozen bindings](result.json) and [independent verification](verification.json) retain exact values. The external sleep-prevention helper also ended with its identity-verified controller. The ledger is closed and the activation consumed; never reset or rerun that family.

Classification of all 70 files occurred inside the charged worker and was locked before the first encode. Each derivative passed dimension/origin/rate checks, exact frame count and endpoint checks, sorted presentation-timestamp verification on the 30-fps clock, and media hashing. The original input graph was rehashed afterward. The complete 70-source dispositions, transform plan, worker result, config, launch, activation, ledger and final manifest are bound together. The earlier synthetic tests additionally checked a known visual transition without time stretching, malformed metadata, tampering, timeout and parent-death cleanup. These checks establish this preparation's integrity and completion, not retrieval quality.

The local run is `outputs/studio-media-main-20261026-resumed/`. The [reproduction guide](../../docs/studio-routing-reproduction.md) documents current-source/path requirements and deliberately omitted assets. Real routing evaluation uses a separate 7,200-second family after this verification; preparation does not enlarge that cap or reopen development, internal assessment, confirmation or participant data. The [frozen protocol](../../docs/studio-media-canonicalization-20261026.md) remains unchanged.
