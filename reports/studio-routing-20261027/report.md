# Studio routing cached report

Run outcome: complete. Sources: 70; intents: 140.

| Policy | Hits /140 | Mean IoU | Both-intent pairs /70 | Harms vs filter | Rescues vs filter | Logical calls |
|---|---:|---:|---:|---:|---:|---:|
| original | 43 | 0.271771 | 0 | 40 | 0 | 140 |
| filter | 83 | 0.508247 | 22 | 0 | 0 | 140 |
| recover_if_empty | 83 | 0.510460 | 22 | 0 | 0 | 141 |
| always_search | 79 | 0.488058 | 21 | 9 | 5 | 280 |

Failure, unresolved, fallback, compatible-but-wrong and candidate-coverage counts are retained in summary.json and policies.csv.

Actual shared requests: 70 initial + 137 crop. Charged seconds: 3986.019635 /7200.

- Reused-TRAIN engineering benchmark; no held-out, human-benefit or SOTA claim.
- Logical per-episode requests differ from actual shared calls; independent policy latency was not measured.
- Affected live clips use changed CFR30 trim/last-frame padding preprocessing; original media is preserved. Synthetic fixtures do not establish live preprocessing results.
- Tail intersections are descriptive only, retain all140 episodes, and do not imply new visual evidence.
- This report checks cached seals and ledger arithmetic; it does not reopen labels, recompute quality, inspect live processes or replace closed-batch verification.
