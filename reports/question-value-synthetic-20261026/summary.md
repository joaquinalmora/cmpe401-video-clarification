# Temporal decision value: synthetic implementation check

October26,2026. A new research direction separate from the stopped learned-readout family. The [design](../../docs/question-value-direction-20261026.md) studies when one temporal clarification is useful under imperfect replies and overlapping candidate intervals. This report verifies decision logic and constructed counterexamples; it measures no real-user or held-out model performance.

The standard-library core takes only candidate geometry/weights, the shown interval, assumed channel and question cost. It compares asking with the best no-question action using the same fixed action set and IoU≥0.5 utility. Unknown fields, targets and identities are rejected. Zero-evidence replies explicitly refuse. Rho denotes informativeness; conditional categorical accuracy is `(1+2rho)/3`. Scores used as weights are not calibrated intent probabilities.

| Constructed case | Temporal-value policy net utility | Never ask | What it checks |
| --- | ---: | ---: | --- |
| Matched balanced channel | 0.6 | 0.5 | Known analytical information gain |
| Overlapping hypotheses | 0.6 | 0.6 | Identity-triggered asking yields0.5; reducing identity uncertainty need not justify temporal cost |
| One action covers every hypothesis | 1.0 | 1.0 | Identity-triggered asking pays cost and yields0.8 |
| Assumed informative, actually random reply | 0.4 | 0.5 | Incorrect channel assumptions can harm utility |
| Wrong prior | 0.1 | 0.1 | Policy skips; always asking yields0.8 in this constructed case |
| Uncovered but compatible target | −0.1 | 0 | A compatible reply can silently miss; it does not prove target coverage |
| Uncovered conflicting target | −0.1 | 0 | Unsupported perfect-channel reply refuses with probability1 |
| Unexpected unsure reply | −0.1 | 0.5 | Zero assumed evidence causes explicit refusal |

These are deliberately constructed examples, not estimates of how often these situations occur. Threshold IoU utility may reward broad intervals covering several hypotheses; this does not establish exact intent satisfaction or that a real person would not benefit from clarification. Generic value-of-information and cost-aware asking are established ideas; no algorithmic novelty or SOTA claim is made.

Verification: **9 core process checks**, including nine independently enumerated rational-oracle fixtures, and **5 simulator process checks** passed. An isolated copied-source archive passed both suites in an empty Python3.12 environment with NumPy/SciPy/Torch absent. Inputs/truth are separate; fresh-output refusal and source-byte stability passed. No real data, models or training were used. The archive covers only this core and simulator, not the full scientific stack or subsequent real metadata audit.

Reproduce from the video checkout with a standard-library Python3.12 interpreter and fresh output paths:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B tests/e2e_question_value.py --output outputs/question-value-core-new-QA
PYTHONDONTWRITEBYTECODE=1 python3 -B tests/e2e_question_value_simulator.py --output outputs/question-value-simulator-new-QA
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/simulate_question_value.py --output outputs/question-value-simulator-new
```

The portable archive and full receipts remain local under `outputs/question-value-portable-20261026/`; its SHA-256 is `ed471af40ad357765e7fc9daf8c4e5bd42f904db3d792637590ffc12a55f5553`. Public receipts and the full32-row synthetic table accompany this report. The [prospective TRAIN-only audit](../../docs/question-value-train-audit-20261026.md) is a separate finite descriptive stage, excludes all closed assessment/development/confirmation rows, and has no favorable-outcome gate.
