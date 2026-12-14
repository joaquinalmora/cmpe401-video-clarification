# Finding the Moment

CMPE 401 self-defined project, December 2026 · Joaquin Almora

[Five-page paper](../output/pdf/finding-the-moment.pdf) · [Paper source](../paper/main.tex) · [Reproduction guide](reproduction.md) · [Setup and results](../README.md)

## Interactive search

I used a [generated example](quickstart.md) to show how a reply changes which clip plays. The [decision engine](studio-method-and-replay.md) can replay those choices without loading the model weights.

| Comparison | Results and limits |
| --- | --- |
| [Four rules for handling replies](../reports/studio-routing-20261027/summary.md) | I simulated replies for 140 search intents from 70 training videos [selected for distinct replies in an earlier experiment](../reports/intent-audit-20261023/summary.md). The original ranking found 43 moments, filtering and conditional search each found 83, and always searching found 79. The [candidate counts](../reports/studio-routing-20261027/summary.json) distinguish 14 ranking errors from 43 targets with no compatible hit. |
| [Time-R1 on the same videos](../reports/timer1-loop-20261210/result.json) | Time-R1 went from 28 to 36 hits after a direction. Moment-DETR had trained on the videos. |
| [Two systems on validation videos](../reports/qvh-val-loop-20261210/README.md) | Base Time-R1 went from 37 to 50 hits. Moment-DETR went from 24 to 35. Simulated replies depended on each system's first result. |

## Evidence grounding

- I tested whether [adding per-frame features](../reports/nextgqa-grounding-20261121/README.md) helped locate the evidence. The [full and text-and-time heads](../reports/nextgqa-grounding-20261121/freeze.json) already used the question, timing and a video-based answer from CLIP.
- I chose the model after [correcting a timing error on the development data](../reports/nextgqa-vlm-20261124/README.md). The [second cohort](../reports/nextgqa-vlm-20261124/test-result.md) shows the paired comparisons and [failure analysis](../reports/nextgqa-vlm-20261124/failure-analysis.json).
- I [repeated the comparison with a fixed guess](../reports/nextgqa-timer1-replication-20261210/README.md) on a third cohort. I reused that cohort for the [comparison with the learned heads](../reports/nextgqa-timer1-replication-20261210/scores-with-heads.json) and the [larger-frame experiment](../reports/nextgqa-timer1-fullres-20261210/README.md). Time-R1 exceeded the full head by 0.083 mean IoU (95% CI 0.043 to 0.122).
- I [compared base and fine-tuned Time-R1](../reports/nextgqa-timer1-lora-20261210/README.md) on a fourth cohort. The [training protocol](nextgqa-timer1-lora-20261210.md) specifies an 80 GB A100 in its amendment. The [training record](../reports/nextgqa-timer1-lora-20261210/train-receipt.json) shows a 40 GB A100. The [paired results](../reports/nextgqa-timer1-lora-20261210/scores.json) show a gain of 0.069 mean IoU using unrounded scores. The adapter was deleted with the rented machine. Retraining requires a separate GPU environment. The [GPU job script](../evidence_qa/vlm/pod_jobs.sh) assumes a disposable Linux workspace and replaces existing training directories.

<details>
<summary>October versions</summary>

[Earlier paper](../output/pdf/bounded-feedback-recovery-20261027.pdf) · [Earlier slides](../output/pdf/studio-routing-presentation-20261027.pdf)

</details>
