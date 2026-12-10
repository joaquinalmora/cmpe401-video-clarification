# Both localizers in the loop on QVHighlights validation videos

Protocol: [docs/qvh-val-loop-20261210.md](../../docs/qvh-val-loop-20261210.md), frozen before any download. 70 validation videos, 2 intents each (140), scored once on December 10, 2026.

| System | Found (IoU ≥ 0.5) |
| --- | --- |
| Moment-DETR, original ranking | 24/140 |
| Moment-DETR, filter after a direction | 35/140 |
| Moment-DETR, always search | 36/140 |
| Time-R1, first result | 37/140 |
| Time-R1, search after a direction | 50/140 |
| Time-R1, search after every reply | 54/140 |

Primary: Time-R1 searching after a direction minus Moment-DETR filtering, +15 (95% CI 2 to 28, bootstrap over videos, 10,000 resamples, seed 401; exact McNemar p = 0.032; 29 rescues, 14 harms). The interval excludes zero, so the protocol's claim holds: as whole systems, Time-R1 with a direction finds more intended moments than Moment-DETR with filtering on these videos.

Secondary, descriptive: first result 37 against 24 (+13, CI 3 to 23); search after every reply against always search 54 against 36 (+18, CI 5 to 31). One reply fixed 13 Time-R1 cases and 11 Moment-DETR cases, breaking none, so most of the gap comes from the first result. `beside_always_search` in `result.json` (+14) is not in the protocol and is exploratory.

Limits: replies are simulated from the labels and depend on each localizer's own first result, so the two systems answer different replies. Moment-DETR's authors chose the released checkpoint on this validation split. Time-R1's training data was not checked for QVHighlights videos.

Files: `result.json` (scores), `episodes.json` (per-intent outcomes), `replies.json` (locked simulated replies), `moment-result.json` and `moment-episode-policy.csv` (Moment-DETR runs; `crop_calls` counts rows), `first-predictions.json` and `crop-predictions.json` (Time-R1 kernel outputs), receipts. The Kaggle receipts' `protocol` field names the earlier loop study's document because the kernel template is shared.
