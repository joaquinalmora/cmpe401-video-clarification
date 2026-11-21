# NExT-GQA localization diagnosis — development set (November 21, 2026)

Forty NExT-GQA **validation** videos, the first eligible ones in CSV order after the eight pilot videos. Two are Flash (FLV/VP6) files with an `.mp4` name and were rejected by the input check, leaving 38. All changes and comparisons on this page are development work; the final evaluation uses the untouched NExT-GQA test split.

| Method on 38 development videos | Mean IoU | IoU ≥ 0.5 | IoU ≥ 0.3 | Answer accuracy |
| --- | --- | --- | --- | --- |
| CLIP, current method, first search | 0.134 | 5 | — | 53% |
| CLIP, current method, after refinement | 0.101 | 1 | — | 55% |
| Best of 17 span rules over CLIP's 1 s score curves | 0.218 | 4 | 14 | 53% |
| Moment-DETR (QVHighlights checkpoint), question as query | 0.170 | 3 | 11 | — |
| Moment-DETR, question plus CLIP's answer | 0.150 | 2 | 9 | — |
| Moment-DETR, most confident of five question+choice queries | 0.172 | 1 | 11 | 13% |
| **Fixed control: middle half of the video** | **0.205** | **6** | **11** | — |

Chance answer accuracy is 20%.

## Findings

- **Refinement collapses the span.** Its median length is 1 s against a median evidence span of 5.4 s, because the contiguous-extension tolerance almost never admits a neighbour. Overlap falls after refinement.
- **No localizer beats the fixed control.** The best CLIP span rule is within noise of it, and it was the best of 17 rules on the same 38 videos, so it is optimistic. Moment-DETR, trained on descriptive QVHighlights queries, does not transfer to NExT-GQA's causal and temporal questions.
- **CLIP answers well above chance but does not ground.** That is the gap between answering and grounding that NExT-GQA was built to expose.

## Reproduce

```sh
.venv/bin/python -B evidence_qa/public/prepare.py outputs/evidence-inputs outputs/dev40 --count 40 --exclude outputs/next-cohort/manifest.json
.venv/bin/python -B evidence_qa/public/extract_media.py outputs/dev40/manifest.json outputs/dev40-clips
.venv/bin/python -B evidence_qa/public/dev_curves.py outputs/dev40 outputs/dev40-clips outputs/dev40-curves --available-until "$UNTIL"
.venv/bin/python -B evidence_qa/public/dev_moments.py outputs/dev40 outputs/dev40-clips outputs/dev40-curves outputs/dev40-moments --available-until "$UNTIL"
```

Process E2Es: `evidence_qa/public/verify_curves.py` and `evidence_qa/public/verify_moments.py`. [Current-method scores](current-method-scores.json) · [Curves receipt](curves-receipt.json) · [Moment-DETR receipt](moments-receipt.json) · [Cohort](cohort-manifest.json)
