# Learned grounding heads on NExT-GQA — final result (November 21, 2026)

Three small heads trained on frozen CLIP features were scored once on 200 untouched NExT-GQA **test** questions (the first eligible question of the first 200 eligible test videos, in CSV order). [Reviewed protocol](../../docs/nextgqa-grounding-head-20261121.md) · [Freeze record, committed before the test download](freeze.json)

I trained the three heads using grounding labels for 3,033 questions from 519 NExT-GQA validation videos. Published weakly supervised results use different supervision, so the scores are not directly comparable.

| Method (200 test questions) | Mean IoU | IoU ≥ 0.3 | IoU ≥ 0.5 | Mean IoP | IoP ≥ 0.5 | Answer accuracy | Grounded accuracy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Full head (frames, text, time) | **0.237** | 31.5% | 16.5% | 0.294 | 23.5% | 38.0% | 10.0% |
| Text-and-time head | 0.230 | 29.5% | 13.5% | 0.281 | 17.0% | 38.0% | 8.5% |
| Prior-only head (time) | 0.214 | 20.0% | 9.0% | 0.216 | 9.0% | 38.0% | 5.0% |
| Fixed middle half of the video | 0.186 | 26.0% | 12.5% | 0.228 | 14.0% | 38.0% | 6.5% |
| Moment-DETR, question as query | 0.158 | 21.5% | 9.0% | 0.226 | 18.0% | 38.0% | 11.0% |
| Zero-shot CLIP (pilot method, 4 s span) | 0.145 | 22.5% | 10.5% | 0.303 | 30.5% | 39.5% | 15.5% |

Answers come from CLIP's zero-shot choice for every method except the pilot pipeline's own; chance is 20%. Grounded accuracy requires a correct answer and IoP ≥ 0.5.

## Primary comparison

**Full head minus text-and-time head: +0.008 mean IoU, paired bootstrap 95% interval [−0.024, +0.039].** The pre-registered rule required the lower bound to be above zero, so this study does **not** show that the video frames add localization signal beyond the question, the answer CLIP selected from the video and timing. Secondary: full head minus prior-only head +0.024 [−0.002, +0.051]; text-and-time minus prior-only +0.016 [−0.010, +0.043].

## Interpretation

- **The learned heads beat every non-learned method on mean IoU** (0.21–0.24 against 0.15–0.19). That comparison is descriptive and was not a pre-registered test. Most of the gain is consistent with learning *when* evidence tends to occur, from time and question wording, rather than from what the frames show. Cross-validation (text 0.246, full 0.242, prior 0.217) and the development check pointed the same way.
- Both heads receive an answer embedding chosen using video-wide CLIP similarities. The full head adds frame embeddings and frame–text similarities. The experiment tests the incremental value of those features. It cannot rule out useful visual information in the shared answer.
- **IoP favors short spans.** The zero-shot method's fixed 4-second span has the highest IoP and grounded accuracy because a short span inside a longer labeled interval scores IoP 1, while its IoU is the lowest. I reported both measures because they reward different aspects of the prediction.
- One seed, 200 questions, and CSV order rather than a random sample.

## Deviations from the protocol (all before any test score was computed)

1. **Feature extraction crashed** on test video 6118838509: its last packet timestamp (46.046 s) is not a decodable frame after reordering. Predictions for the first 75 questions had been written, but nothing was scored. The extractor was changed only to record such a source as missing, as the protocol already required, and was rerun from scratch. That video counts as zero overlap for every method. The crashed run is kept locally.
2. **Zero-shot pipeline.** In the crashed run, six Flash sources had not been converted yet, so the pilot pipeline rejected them before any prediction. They were run once on their converted copies, and the first run's other outputs were reused rather than rerun ([coverage](test-zero-shot-coverage.json)). One further question has duplicate answer choices, which that pipeline's input check rejects; it counts as missing for zero-shot only.

## Padding check

The [implementation](../../evidence_qa/grounding/train.py) masks the loss on padded windows and trims the output. The two temporal convolutions can still pass information from padding into neighbouring windows. In a synthetic check with a fresh width-64 head and seed 401, predictions for a nine-window sequence changed in its final four windows when batched beside a 20-window sequence. The maximum absolute probability changes were 0.00854 for prior, 0.00424 for text and 0.00550 for full. This check used constant four-dimensional inputs and untrained weights. The effect on test IoU is unknown.

## Evidence

[Scores](test-scores.json) · [All predictions](test-predictions.json) · [Test cohort](test-cohort-manifest.json) · [Feature receipt](test-features-receipt.json) · [Annotation hashes](test-annotation-sha256.txt) · Cross-validation: [full](cv-full.json), [text](cv-text.json), [prior](cv-prior.json) · [Development check](dev-sanity-scores.json). Tools and process E2Es: `evidence_qa/grounding/`.
