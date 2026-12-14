# Both localizers in the loop on QVHighlights validation videos

I fixed the [comparison](../../docs/qvh-val-loop-20261210.md) before downloading the data. On December 10, 2026, I scored two intended moments per validation video, for a total of 140 across 70 videos. I scored the comparison once.

| System | Found (IoU ≥ 0.5) |
| --- | --- |
| Moment-DETR, original ranking | 24/140 |
| Moment-DETR, filter after a direction | 35/140 |
| Moment-DETR, always search | 36/140 |
| Time-R1, first result | 37/140 |
| Time-R1, search after a direction | 50/140 |
| Time-R1, search after every reply | 54/140 |

Time-R1 searching after a direction found 15 more moments than Moment-DETR with filtering. It found 29 moments Moment-DETR missed and missed 14 that Moment-DETR found. The 95% interval for the difference was 2 to 28 hits, based on 10,000 bootstrap resamples of whole videos with seed 401. The interval excludes zero, supporting the planned comparison of the two systems on these videos. The exact McNemar test gave p = 0.032.

Most of the gap was there before feedback. Time-R1 found 37 moments on the first try and Moment-DETR found 24 (+13, CI 3 to 23). One reply corrected 13 misses for Time-R1 and 11 for Moment-DETR. Neither lost a hit. Searching after every reply gave 54 hits against 36 (+18, CI 5 to 31). These secondary comparisons are descriptive. I treated `beside_always_search` in `result.json` (+14) as exploratory because it was outside the protocol.

I simulated each reply from the label and the first result shown by that system. The two systems could therefore receive different replies. The released [Moment-DETR training code](https://github.com/jayleicn/moment_detr/blob/main/moment_detr/train.py) selects checkpoints by validation performance. I did not check whether Time-R1’s training data included QVHighlights videos.

Files: `result.json` (scores), `episodes.json` (per-intent outcomes), `replies.json` (locked simulated replies), `moment-result.json` and `moment-episode-policy.csv` (Moment-DETR runs; `crop_calls` counts rows), `first-predictions.json` and `crop-predictions.json` (Time-R1 kernel outputs), receipts. The Kaggle receipts' `protocol` field names the earlier loop study's document because the kernel template is shared.
