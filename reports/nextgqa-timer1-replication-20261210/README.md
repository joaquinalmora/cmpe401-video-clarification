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

## Addendum: the learned heads

Run under the [protocol addendum](../../docs/nextgqa-timer1-replication-20261210.md#addendum-the-learned-heads-written-december-10-after-the-time-r1-result-above-and-before-any-head-is-run-on-this-cohort), with the November 21 head weights (file hashes match `reports/nextgqa-vlm-20261124/freeze.json`), features from the unchanged `features.py` on clips extracted locally from the pinned archive.

| 200 test questions | Third cohort | Second cohort (November) |
| --- | ---: | ---: |
| Full head mean IoU | 0.254 | 0.219 |
| Text-and-time head | 0.242 | 0.207 |
| Prior-only head | 0.223 | not reported |
| Time-R1 minus full head, 95% interval | +0.083 (+0.043 to +0.122) | +0.102 (+0.062 to +0.142) |
| Full minus text-and-time head | +0.012 (−0.020 to +0.045) | +0.008 (−0.024 to +0.039) |

Both comparisons replicate: Time-R1 beats the best learned head with the interval above zero, and the frames again add no measurable signal over question text and timing. The heads use CLIP's zero-shot answers (44.0% accuracy). [Scores](scores-with-heads.json) · [Predictions](predictions-with-heads.json)
