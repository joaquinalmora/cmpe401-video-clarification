# Video-language models localize NExT-GQA evidence: test result (November 24, 2026)

Two open video-language models, used without NExT-GQA grounding labels, were scored once on 200 untouched NExT-GQA **test** questions: the first eligible question of each of the next 200 eligible test videos, disjoint from every earlier cohort. Settings were chosen on development data and [frozen](freeze.json) before the cohort was built. [Protocol](../../docs/nextgqa-vlm-20261124.md) · [Development results](README.md)

| Method (200 test questions) | Mean IoU | IoU ≥ 0.3 | IoU ≥ 0.5 | Mean IoP | IoP ≥ 0.5 | Answer accuracy | Grounded accuracy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Time-R1-7B** (primary) | **0.320** | **45.0%** | **30.0%** | **0.365** | **33.0%** | **79.5%** | **28.5%** |
| Qwen2.5-VL-7B | 0.270 | 37.5% | 25.0% | 0.339 | 30.5% | 79.0% | 24.5% |
| Learned full head (CLIP features, trained on validation labels) | 0.219 | 30.0% | 14.5% | 0.262 | 19.5% | 40.0% | 9.0% |
| Learned text-and-time head | 0.207 | 27.5% | 11.5% | 0.240 | 16.0% | 40.0% | 9.5% |
| Learned prior-only head | 0.190 | 16.0% | 6.5% | 0.192 | 6.5% | 40.0% | 5.0% |
| Moment-DETR, question as query | 0.188 | 25.0% | 13.5% | 0.239 | 21.0% | 40.0% | 8.0% |
| Fixed middle half of the video | 0.166 | 19.5% | 10.0% | 0.198 | 12.0% | 40.0% | 9.0% |
| Zero-shot CLIP (pilot method, 4 s span) | 0.154 | 24.5% | 14.5% | 0.266 | 29.0% | 43.5% | 16.0% |

Chance answer accuracy is 20%. The video-language models choose their own answers; every other row uses CLIP's zero-shot answer (the pilot pipeline its own), so grounded accuracy compares different answer sources.

## Pre-registered comparisons

| Comparison (mean IoU) | Difference | Paired bootstrap 95% CI | One-sided p | Holm |
| --- | --- | --- | --- | --- |
| Time-R1 minus learned full head | **+0.102** | [+0.062, +0.142] | < 0.0001 | significant |
| Time-R1 minus fixed middle half | **+0.154** | [+0.110, +0.200] | < 0.0001 | significant |
| Time-R1 minus text-and-time head (secondary) | +0.113 | [+0.071, +0.156] | < 0.0001 | — |

Both co-primary comparisons survive Holm correction with lower bounds above zero. The study supports both claims: **Time-R1-7B localizes NExT-GQA evidence better than our best learned head, and better than a fixed guess.** As a descriptive comparison, Qwen2.5-VL-7B also exceeds the full head (+0.051, 95% CI +0.009 to +0.096). It is the non-primary arm and is not cited as a result.

## What this means

The earlier studies showed that frame-level CLIP features carry almost no grounding signal for NExT-GQA's causal and temporal questions, zero-shot or trained. A video-language model that sees frames in order with their real timestamps changes that. Time-R1 nearly doubles the fixed guess's mean IoU and triples its share of spans with IoU ≥ 0.5. It also answers twice as many questions correctly as CLIP (79.5% vs 40.0%). The grounding-trained Time-R1 beat its own base model, Qwen2.5-VL, on development and on test, consistent with its temporal-grounding fine-tuning.

## Deviations, all before scoring

1. **First development run invalid.** A processor bug compressed each video's timeline about 24-fold. It was found from the recorded time step, fixed, and the development grid was rerun in full before selection ([development page](README.md)).
2. **Qwen2.5-VL test session resumed.** Its first test session failed while downloading clips (HTTP 503 from the dataset mirror) before any prediction. The identical build was resubmitted, as the protocol allows, and logged ([resume log](test-resume-log.txt)).
3. **Moment-DETR and long videos.** The released Moment-DETR checkpoint refuses clips over 150 s, which stopped the baselines run before the middle-half predictions were written. That clip now counts as missing for Moment-DETR only, and the run was repeated, reusing the zero-shot CLIP outputs instead of rerunning them. Moment-DETR is not a pre-registered method.

## Limits

- One greedy run per model, on 200 questions taken in CSV order, not at random.
- The learned heads were trained on validation labels; the video-language models were not trained on NExT-GQA grounding labels, but their general training data may include NExT-QA or VidOR videos, so this is not a clean zero-shot claim.
- Frames were limited to 224×168 pixels and at most 128 per video to fit a free T4; published NExT-GQA results use other settings and are not directly comparable.

[Test scores](test-scores.json) · [All predictions](test-predictions.json) · Raw replies: [Time-R1](test-raw-replies-timer1-7b.json), [Qwen2.5-VL](test-raw-replies-qwen25vl7b.json) · Receipts: [Time-R1](test-receipt-timer1-7b.json), [Qwen2.5-VL](test-receipt-qwen25vl7b.json) · [Test cohort](test-cohort-manifest.json) · [Feature receipt](test-features-receipt.json)
