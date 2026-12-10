# Time-R1 on a third NExT-GQA test cohort

December 10, 2026, under the [frozen protocol](../../docs/nextgqa-timer1-replication-20261210.md). Time-R1-7B ran once, unchanged from November 24 (same kernel template, configuration 2 frames per second with prompt P1, model revision `9cdff40f`, torch 2.11.0, transformers 5.20.2, two T4 GPUs), on the first eligible question of 200 test videos that appear in neither earlier test cohort.

| 200 test questions | Third cohort | Second cohort (November) |
| --- | ---: | ---: |
| Time-R1 mean IoU | 0.337 | 0.320 |
| Fixed middle half, mean IoU | 0.204 | 0.166 |
| Difference, 95% interval | +0.132 (+0.092 to +0.173) | +0.154 (+0.110 to +0.200) |
| Time-R1 IoU ≥ 0.5 | 27.5% | 30.0% |
| Time-R1 answer accuracy | 86.5% | 79.5% |
| Time-R1 grounded accuracy | 29.5% | 28.5% |

The lower bound of the primary interval is above zero, so the result replicates. No prediction was missing; six clips were converted to MP4 before decoding, as in November. The guess's answer and grounded accuracy are not reported.

[Scores](scores.json) · [Predictions](predictions.json) · [Cohort](test-cohort-manifest.json) · [Receipt](receipt.json). The score-file step is `evidence_qa/vlm/replication_methods.py`; scoring is the frozen `evidence_qa/grounding/score.py`.
