# Fine-tuning Time-R1 on NExT-GQA grounding labels

I used the [protocol fixed before training](../../docs/nextgqa-timer1-lora-20261210.md) to fine-tune Time-R1-7B’s language model with rank-16 LoRA. I trained for one pass over 3,033 questions from 519 NExT-GQA validation videos. I then tested both models once on a fourth cohort of 200 questions. None of those videos appeared in the training set, development data or earlier test cohorts.

| | Base Time-R1 | Fine-tuned |
| --- | --- | --- |
| Mean IoU | 0.323 | 0.391 |
| IoU ≥ 0.5 | 27.0% | 37.5% |
| Answer accuracy | 78.0% | 80.5% |
| Grounded accuracy | 27.0% | 44.5% |
| Median predicted span (labels 4.35 s) | 7.1 s | 4.6 s |
| Missing replies | 0 | 0 |

Fine-tuning improved mean IoU on this cohort by 0.069. The 95% confidence interval was +0.033 to +0.106, using 10,000 paired bootstrap resamples over questions with seed 401. The interval excludes zero, meeting the criterion I used for the primary comparison. The remaining measures are descriptive.

Much of the gain matches a change in span length: the fine-tuned spans are close to the labels' length, where the base model's were wider. The fine-tuned model has seen NExT-GQA's annotation style, so it is no longer a result "without NExT-GQA grounding labels" and is not comparable with weakly supervised NExT-GQA results. One configuration, one seed, one pass.

Training: 3,033 examples, 0 skipped, 379 optimizer steps, 0 skipped steps, 3.26 s per example, 2.8 hours, peak memory 19.4 GiB. The loss fell from 0.82 over the first 40 examples to about 0.39 and stayed there (`train-receipt.json`).

## Deviations

- The GPU was one A100 SXM 40 GB, not the 80 GB named in the amendment. Peak memory was 19.4 GiB, so memory did not limit anything. Both test arms ran on it.
- No A100 smoke test preceded training; N was set to all 3,033 as the amendment expected. The measured 3.26 s per example (2.75 hours for all examples, against the 9-hour budget) satisfies the N rule.
- The last example fell in an incomplete accumulation group, so 379 of the 380 scheduled optimizer steps ran and the learning rate did not reach zero.
- The first test launch stopped during the clip download, before any generation, because the pod's network failed. It was rerun unchanged, with each archive range request retried on network errors. Nothing was changed between training and test.
- The test finished at 22:27 Eastern, after the 22:00 build window in the protocol and before the paper cutoff.

Files: `predictions.json` (both arms), `scores.json`, `train-receipt.json`, `test-receipt.json`, `test-questions.json`, `test-cohort-manifest.json`, `train-manifest.json`.

The adapter weights stayed on the rented machine and were deleted with it on December 11; rerunning the test needs a new training run from `lora_build.py`.
