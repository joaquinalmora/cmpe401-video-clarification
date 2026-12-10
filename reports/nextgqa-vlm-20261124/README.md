# Video-language models on NExT-GQA: development results and freeze

Development set: 271 questions from 40 NExT-GQA validation videos. [Protocol](../../docs/nextgqa-vlm-20261124.md)

| Model and configuration | Mean IoU | Mean IoP | IoU ≥ 0.5 | Answer accuracy | Grounded accuracy | Missing |
| --- | --- | --- | --- | --- | --- | --- |
| Time-R1-7B, 2 fps, prompt 1 (**chosen, primary**) | **0.310** | 0.371 | 24.7% | 79.3% | 27.7% | 0 |
| Time-R1-7B, 2 fps, prompt 2 | 0.306 | 0.373 | 24.7% | 79.0% | 28.4% | 0 |
| Time-R1-7B, 1 fps, prompt 1 | 0.289 | 0.354 | 24.4% | 77.1% | 26.6% | 0 |
| Time-R1-7B, 1 fps, prompt 2 | 0.289 | 0.356 | 23.6% | 76.0% | 25.5% | 1 |
| Qwen2.5-VL-7B, 2 fps, prompt 1 (**chosen**) | 0.281 | 0.390 | 24.4% | 79.0% | 31.7% | 1 |
| Qwen2.5-VL-7B, 2 fps, prompt 2 | 0.267 | 0.392 | 22.5% | 79.7% | 32.1% | 1 |
| Qwen2.5-VL-7B, 1 fps, prompt 1 | 0.256 | 0.363 | 21.8% | 76.4% | 29.2% | 2 |
| Qwen2.5-VL-7B, 1 fps, prompt 2 | 0.241 | 0.361 | 19.6% | 76.4% | 29.2% | 2 |

For reference on the same development questions: the learned text-and-time head scored 0.243 mean IoU and the middle-half guess 0.193 (both with CLIP's zero-shot answers, 47.2% accuracy). Across configurations, mean IoU ranges 0.241–0.281 for Qwen2.5-VL and 0.289–0.310 for Time-R1; 2 fps beat 1 fps for both.

**Invalid first run.** The first development grid ran with a bug that compressed each video's timeline about 24-fold: the processor ignored the frame rate and assumed 24 fps. Answers were unaffected (about 75–77% accuracy) but spans clustered near the start (mean IoU 0.14–0.18). It is kept for the record ([scores](dev-invalid-run-scores.json)) and was not used for selection.

[Corrected development scores](dev-scores.json) · Receipts: [Qwen2.5-VL](dev-receipt-qwen25vl7b.json), [Time-R1](dev-receipt-timer1-7b.json) · [Freeze record](freeze.json)

The paper's question-type, span-length and answer-without-evidence numbers come from `evidence_qa/vlm/failure_analysis.py` ([output](failure-analysis.json)). Run it with `--annotations` pointing at the NExT-GQA test `gsub_test.json` and `test.csv`; `--check` asserts the published values.
