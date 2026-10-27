# Video resource pilot: all eight sources completed

The frozen four-training/four-development sample completed in **40.91 seconds of supervised worker time**, with one model initialization, **1.645 GB peak sampled process-tree memory** and **84.55 MB media payload**. All media, feature caches and original predictions were retained and verified. No model fitting, intended-target comparison, quality metric or confirmation inference occurred.

| Measurement | Observed |
|---|---:|
| Model/encoder initialization | 3.075 s |
| Download time, summed | 21.763 s |
| Feature preparation/encoding, summed | 14.897 s |
| Original localizer forward calls, summed | 0.030 s |
| Median source total | 4.022 s |
| Longest successful source | 7.300 s |
| Observed throughput including startup | 11.73 sources/min |
| Retained feature-cache bytes | 1,337,939 |
| Charged family time before final cached audit | 100.912 / 600 s |

The independent family keeps 60 seconds of conservative setup/QA debit, a maximum 510-second worker window and 30-second reporting reserve. Per-source 120-second, 45 MB and aggregate 360 MB limits, two numerical threads, sampled 3 GB memory and 5 GB disk reserve were respected. All owned worker, supervisor and sleep-guard identities ended. [Cached verification](verification.json) · [Exact stage data and artifact paths](summary.json) · [Frozen resource protocol](../../docs/intent-resource-pilot-20261020.md).

## Per-source resource measurements

| Frozen order | Split | Clip seconds | Payload MB | Download seconds | Feature seconds | Total seconds | Frames | Text tokens |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | train | 150 | 15.012 | 2.046 | 2.314 | 4.471 | 75 | 11 |
| 2 | train | 150 | 3.576 | 1.420 | 1.185 | 2.655 | 75 | 9 |
| 3 | train | 150 | 7.684 | 1.936 | 1.730 | 3.731 | 75 | 13 |
| 4 | train | 150 | 20.915 | 1.603 | 2.548 | 4.216 | 75 | 9 |
| 5 | development | 150 | 5.843 | 5.800 | 1.431 | 7.300 | 75 | 12 |
| 6 | development | 150 | 8.888 | 1.909 | 1.857 | 3.829 | 75 | 22 |
| 7 | development | 150 | 11.958 | 1.792 | 1.961 | 3.814 | 75 | 12 |
| 8 | development | 150 | 10.672 | 5.258 | 1.870 | 7.205 | 75 | 14 |

Source identities, original intervals/scores, hashes, frame/token counts and per-source cache paths are retained in the machine-readable result. Media and feature caches were new for this run. Pinned weights and the environment were already local; this does not price a fresh model installation, guarantee cold operating-system caches or establish timing on another machine. The thread-limited decoder matched upstream frame tensors on a generated local clip; that is not an all-codec equivalence claim.

## Meaning and next step

Fresh-media processing is feasible for these eight 150-second clips at modest local cost. Eight successful cases are a preliminary resource sample, not a reliable tail-runtime forecast or a guarantee that every selected video is available. The longer download in source five illustrates network variability. No localization accuracy, correction informativeness, headroom or learned-model benefit follows from these timings.

The next scientific stage is a separately frozen **training/development-only cheap-control and information audit**, before any new learning. The fixed metadata pool contains 145 annotation-eligible training sources and 52 development sources; different truthful answers and repairable errors remain unmeasured. Require at least 80 informative training sources, 30 development sources, all three response categories, and at least 10 development sources with errors from the strongest cheap control. Stop if those gates fail or simple controls solve the task. Preserve the 120-source confirmation allocation and all final closures.

No full cohort, training batch, new budget, confirmation assessment or participant study starts automatically. Tonight's video execution stops here. The learned comparison remains a proposal until real information/headroom checks justify it. [Prospective intent-study protocol](../../docs/intent-study-20261020.md) · [Reviewed source-plan verification](../intent-preparation-20261020/real-plan-verification.json).

No human input is needed to understand or preserve this result. Authorship review, eventual presentation recording, separately authorized publication and submission remain human steps. Actual human-benefit claims would need separate real-user validation.

Final closure adds a conservative 5-second cached audit/report debit: **105.912 / 600 seconds**, four reconciled ledger entries. Earlier worker summary and independent review retain their pre-debit values. [Final closure](completion.json) · [Astra independent acceptance](independent-review.json).
