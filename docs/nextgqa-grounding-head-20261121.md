# Learned grounding head for NExT-GQA — protocol (November 21, 2026, before training)

Independent review: approved with changes, all applied below.

## Question

Can a small head trained on frozen CLIP features localize the evidence for NExT-GQA questions better than heads that see only the question text and time, or only time, on test videos it never saw? The [development diagnosis](../reports/nextgqa-dev-20261121/README.md) found that neither zero-shot CLIP span rules nor the released Moment-DETR checkpoint beat a fixed middle-half guess.

**Supervision exception (owner decision, November 21, 2026).** The head trains on NExT-GQA **validation** grounding labels. That departs from the project rule against training on validation data and from the benchmark's weakly supervised setting, so results are not comparable with published NExT-GQA numbers and are reported with that label. The NExT-GQA **test** split stays unread until the freeze below and is scored once.

## Data

| Role | Source | Use |
| --- | --- | --- |
| Train | Every eligible question in the 519 validation videos outside the pilot and development cohorts | Fit the heads; grouped 5-fold cross-validation by video for all selection |
| Development | Every eligible question in the 38 readable development videos ([cohort](../reports/nextgqa-dev-20261121/cohort-manifest.json)) | Sanity check only; no selection |
| Excluded | The 8 pilot videos | Not used |
| Final | NExT-GQA test split at the pinned commit `63772e02`: the first 200 eligible videos in `test.csv` order, first eligible question per video, prepared by `evidence_qa/grounding/dataset.py` | Scored once, after the freeze. CSV order is not a random sample. |

An eligible question has an answer among its five choices and at least one positive-duration labeled span. Splits are disjoint by video, and `dataset.py` asserts that no video ID is shared between train, development and test. The per-second target is 1 where a second's window overlaps any labeled span of that question by at least half the window; if no window qualifies, the window with the largest overlap is 1. Window count and relative time come from the decoded media duration, not label metadata.

Validation and test files that are Flash video (FLV) with an `.mp4` name are converted to H.264 MP4 with one fixed ffmpeg command before feature extraction, for every method alike, and the conversion is recorded. Any file that still cannot be decoded counts as missing for every method.

## Features (frozen, identical for all learned heads)

CLIP ViT-B/32 at the pinned checkpoint, as in `evidence_qa/live.py`: one 224-pixel center crop per 1-second window at its midpoint (capped at the last decodable frame). Text: `Question: {q}` and `Question: {q} Answer: {choice}` for each choice. The answer is CLIP's zero-shot choice (highest mean question+choice similarity over time); it is not trained.

## Heads

- **Full head.** Per second: frame embedding, question embedding, predicted-answer embedding, their two frame–text cosines, relative time `t/T` and duration; a linear projection, two 1-D temporal convolutions (kernel 5) and a per-second logit. Binary cross-entropy against the per-second target.
- **Text-and-time head (control).** Same training, with the question and predicted-answer embeddings, relative time and duration, and no frame features or frame–text cosines. A gain of the full head over this control is attributed to the video.
- **Prior-only head (control).** Same training, with relative time and duration as its only inputs.

**Training budget:** Adam, learning rate 1e-3, seed 401, 2 CPU threads. **Selection, separately for each head, by grouped 5-fold cross-validation over the training videos:** hidden width {64, 128} × weight decay {1e-4, 1e-3} × epochs {5, 10, 20, 40} × τ {0.3, 0.5, 0.7}, maximizing mean out-of-fold IoU. Each head is then refit on all training videos with its chosen setting. **Span decoding:** the contiguous run of seconds around the highest probability (earliest second on ties) whose probability is at least τ times that maximum.

## Final evaluation (once, after the freeze commit)

Methods: (1) full head; (2) text-and-time head; (3) prior-only head; (4) the current zero-shot CLIP method (pilot code, coarse span); (5) fixed middle half of the video; (6) Moment-DETR with the question as query.

- **Primary:** mean IoU of the full head minus the text-and-time head on the same questions, with a paired bootstrap 95% interval (10,000 resamples of questions, seed 401). "The video adds localization signal beyond the question text and time" is claimed only if the interval's lower bound is above zero. The same interval for the full head minus the prior-only head is reported as secondary. With a paired standard deviation near 0.15, 200 questions resolve a difference of about 0.03.
- **Secondary:** IoU ≥ 0.3 and ≥ 0.5 rates; mean IoP and IoP ≥ 0.5 (intersection over the predicted span, NExT-GQA's grounding measure); answer accuracy; grounded accuracy (correct answer and IoP ≥ 0.5). Comparisons with methods 4–6 are descriptive.
- **Multiple labeled spans:** IoU and IoP are computed against each labeled span and the maximum is taken, as in `evidence_qa/public/score.py`; training targets use their union. The frozen scorer is `evidence_qa/grounding/score.py`.
- Missing predictions count as zero overlap for the method that lacks them and are listed.

## Freeze

Before any test file is downloaded: commit the trained weights' hashes, the chosen settings, the feature-extraction, dataset and scoring code, and the test cohort rule. The test cohort is then prepared, its media extracted, and every method run once. No change after the first test prediction.
