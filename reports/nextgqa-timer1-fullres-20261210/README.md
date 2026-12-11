# Time-R1 with larger frames

Protocol: [docs/nextgqa-timer1-fullres-20261210.md](../../docs/nextgqa-timer1-fullres-20261210.md). The same 200 third-cohort questions as [the replication](../nextgqa-timer1-replication-20261210/README.md), rerun with 448×336 frames and at most 256 frames per video instead of 224×168 and 128, on one rented A100 40 GB. Descriptive: the paper's claims stay on the reduced-frame runs.

| | Reduced frames (T4) | Larger frames (A100) | Fixed guess |
| --- | --- | --- | --- |
| Mean IoU | 0.337 | 0.370 | 0.204 |
| IoU ≥ 0.5 | 27.5% | 32.0% | 11.5% |
| Answer accuracy | 86.5% | 84.5% | 22.5% |
| Grounded accuracy | 29.5% | 31.0% | 3.0% |
| Median predicted span | 10.0 s | 10.0 s | 15.7 s |
| Missing | 0 | 0 | 0 |

Larger minus reduced frames: +0.033 mean IoU (95% CI −0.003 to +0.068, paired bootstrap over questions, 10,000 resamples, seed 401). The interval includes zero, so the reduction cost at most a few hundredths of mean IoU on this cohort, and the larger frames did not narrow the spans. Most videos are under 64 s (median 62 frames sampled), so the frame cap rarely bound; the change is mostly the pixel size. The GPU and library versions also differ from the November runs.

Files: `predictions.json`, `scores.json` (scored with the reduced-frame run and the fixed guess from the replication), `receipt.json`.
