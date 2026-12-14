# Four ways to handle a search result

I compared four rules on 140 intended moments from 70 reused training videos. The comparison was fixed before the run. The run finished without failed stages, resampling or tuning. The simulator always returned the correct label for each prediction (earlier, later or overlap). Filtering and conditional search both found 83 of 140 moments. The conditional rule searched again only once and gained no additional hit. Always searching found 79 moments. It corrected five mistakes that filtering made but lost nine hits.

| Policy | Hits /140 | Mean IoU | Both-intent pairs /70 | Harms / rescues vs filter | Logical retrievals |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original ranking | 43 | 0.271771 | 0 | 40 / 0 | 140 |
| Categorical filter | 83 | 0.508247 | 22 | 0 / 0 | 140 |
| Conditional recovery | 83 | 0.510460 | 22 | 0 / 0 | 141 |
| Always-search | 79 | 0.488058 | 21 | 9 / 5 | 280 |

Original ranking receives no reply. The three feedback controls receive the same reply for each intent and share the same initial prediction and configured media. A hit requires temporal IoU at least 0.5. The 140 intents repeat 70 source videos; they are not 140 independent videos. [Full aggregate and diagnostic counts](summary.json), [policy CSV](policies.csv), [generated report](report.md), [closed verification](verification.json) and [independent reconstruction](independent-review.json) retain the evidence.

![All four policies, matches and logical retrieval requests](quality-and-requests.png)

## What the trigger missed

Compatible originals existed for 139/140 intents. Conditional recovery therefore exactly matched filtering on those 139. Its single search replaced an unresolved outcome with an interval of IoU 0.309886, below the hit threshold. Its mean-IoU increase is confined to that case. Zero harms relative to this filter follows from the rule: when compatible originals exist the methods agree, and otherwise filtering returns no interval. It does not establish learned reliability, optimal routing or safety for other interactions.

Filtering left 56 wrong selections despite nonempty compatible support, plus one unresolved result. This trigger cannot address the 56 nonempty-support errors. Target-using diagnostics found 99/140 targets covered by any initial proposal, 97 by compatible originals, 95 by any crop proposal and 91 by compatible crop proposals. These overlapping oracle counts are diagnostics, not predictions or additive coverage totals. Compatible-original coverage exceeding filtering hits also shows ranking errors within available support.

Always-search selected a crop candidate in all nine harms. Additional proposals can displace useful originals under raw scores that are uncalibrated across retrieval contexts. Its five rescues and nine harms establish the observed paired tradeoff on this cohort; they do not show that calibration alone would fix the errors. Eight source pairs lost total hits, four gained, and the complete-pair count fell from 22 to 21.

## Runtime and resource use

| Scope | Observed result |
| --- | ---: |
| Actual shared initial / crop requests | 70 / 137 |
| Localizer calls | 207 |
| Cold feature accesses / cache hits | 207 / 0 |
| Video / text encoding requests | 207 / 207 |
| Supervised prediction-stage wall time | 2,640.947 seconds |
| Full execution elapsed, including controllers and privileged stages | 2,786.020 seconds |
| Full family charge | 3,986.020 / 7,200 seconds |
| Conservative QA / reporting reserves included in charge | 900 / 300 seconds |
| Sampled prediction-tree peak | 1,580,597,248 bytes |
| Clean, unforced stages | 209 |
| Recorded PID/create-time identities ended | 1,065 |

The 140 logical recovery requests shared three identical source/query/media/checkpoint/ROI requests across intent pairs, leaving 137 distinct crops. Logical per-policy requests do not sum to actual shared work and do not measure independently observed policy latency. Encoding-request counts are not a count of every internal encoder forward. Numerical threads were two, sampled tree RSS was capped at 3 GB, and physical crop encoding used one ffmpeg thread. No new fitting occurred.

The system locked all 70 initial predictions before a separate process read the 140 training annotations. It simulated 42 “earlier,” 35 “later” and 63 “overlap” replies. I kept both intended moments even when they produced the same reply. It locked the replies and crop plans before searching again, then locked all crop predictions before scoring.

The run had a fresh three-hour window. No expired stage or previous run allocation was reused. The run log closed with no active tasks. The model and controller processes and both sleep-prevention helpers exited.

The separate [media family](../studio-media-20261027/summary.md) retained 29 originals and made 41 disclosed whole-clip CFR30 trim/pad derivatives, closing at 1,281.592/1,800 charged seconds. All originals, source/query choices, targets and the historical 400-source screening/failure accounting remain preserved. No target interval intersects the three locked synthetic tails; one always-search selection does. No episode was excluded. These counts do not establish that re-encoding or padding is neutral.

## Reproduction and limits

The main verifier checked all frozen source/input/cache/crop bytes, reconstructed the four-policy score and established current process closure. The independent review separately reproduced 560 selected intervals and IoUs, 280 source-policy pairs, 1,261 trace events, all newly truthful replies, diagnostics and resource arithmetic. It rechecked 72 text sources and 1,656 nonbinary locked artifacts while reusing the main verifier's bound binary-byte and liveness proof. Raw pre-mapping tensors were not retained; numerical encoder output reproduction is outside these checks.

The [nine-file portable replay](replay/README.txt) includes only recorded predictions, simulated replies, target-free identities, hashes and the frozen pure engine. It replayed all 560 policy traces in an isolated Python where NumPy, SciPy, Torch and TensorFlow were absent. [Replay proof](portable-replay.json) and [export seals](replay-export.json). From that directory:

```sh
python -I -B replay.py --output fresh-receipt.json
```

It checks recorded decisions and identity/provenance joins without models, media, targets or quality metrics. It does not reproduce encoder tensors, authenticate authorship or establish accuracy. [Preparation/reporting instructions](../../docs/studio-routing-reproduction.md) describe local asset and current-source/path requirements for full verification.

I kept this comparison separate from the earlier learned models, the internal assessment, development and the reserved confirmation data. The run ended without further fitting, threshold selection, additional sampling or reuse of closed datasets. It accessed no participant data or browser storage. The results cannot establish how well the rules generalize to unseen videos, whether real users benefit, or whether the routing strategy is optimal or outperforms the best published systems.
