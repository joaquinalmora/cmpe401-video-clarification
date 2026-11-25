# Moment: finding the moment in a video

A local video-search system: describe a moment, watch what it found, and correct it with one reply. Behind it, a set of held-out studies asks a harder question: can the retrieval features locate the *evidence* for an answer at all? CMPE 401 self-defined project.

## At a glance

- **A video-language model locates evidence that CLIP features cannot.** On 200 untouched NExT-GQA test questions, Time-R1-7B found the evidence interval with 0.320 mean IoU and answered 79.5% correctly, without NExT-GQA grounding labels. That beats our best CLIP-feature head (0.219; +0.102, 95% CI +0.062 to +0.142) and a fixed middle-of-video guess (0.166). Both comparisons were pre-registered and survive Holm correction. [Result](reports/nextgqa-vlm-20261124/test-result.md)
- **Frame-level CLIP features carry almost no grounding signal.** Heads trained on them gained nothing measurable from the frames over question text and timing (+0.008, 95% CI −0.024 to +0.039). [Study](reports/nextgqa-grounding-20261121/README.md)
- **One reply nearly doubles correct results** (43 → 83 of 140), and a cheap rule for when to search again rarely fires and cannot catch wrong compatible moments. [Routing study](reports/studio-routing-20261027/summary.md)
- **Every decision is replayable** in plain Python without loading a model, and every test set was scored once after its method was frozen.

## Try it

**Ask a question and play the evidence.** Open the [public rabbit-footage demo](evidence_qa/reports/mdn-rabbit/answer.html) or ask [which recipe step happened out of order](reports/evidence-qa-20261118/recipe.html). [Evidence player details](reports/evidence-qa-20261118/README.md)

**Compare two attempts at the same task.** Give it two screen recordings and it finds the lasting differences, even when they run at different speeds. [Failed shipment demo](workflow_recordings/failed-save.html) · [Choose an attempt](workflow_compare/reports/repeated-attempt.html) · [Compare one field](workflow_recordings/channel-field.html) · [Results and limits](workflow_recordings/README.md)

[![Two dispatch recordings at the moment one confirms a shipment and the other puts it on hold](workflow_recordings/failed-save.png)](workflow_recordings/README.md)

**Make one correction.** A generated fixture lets you search, play a proposed moment, reply "Later" and play the revised selection. It needs macOS, Python 3.12 and ffmpeg with `libx264`. From this directory:

```sh
python3.12 -m venv outputs/studio-controller/.venv
outputs/studio-controller/.venv/bin/python -m pip install -r requirements-studio-standalone.lock.txt
PYTHONDONTWRITEBYTECODE=1 outputs/studio-controller/.venv/bin/python -B scripts/video_studio.py demo --output outputs/studio-demo-NEW --port 4018
```

Open the printed URL, search for **"Find the second flash,"** play the first selection (4–6 s), choose **"Later,"** then play the revision (8–10 s) and download its trace. Use a new output name on each run. [Quickstart](docs/quickstart.md) · [Studio guide](docs/video-studio.md)

| First selection, 4–6 seconds | After "Later," 8–10 seconds |
| --- | --- |
| ![Generated second-flash fixture before clarification](reports/studio-browser-fix-20261026/desktop-initial.png) | ![Generated second-flash fixture after clarification](reports/studio-browser-fix-20261026/desktop-recovered.png) |

## How the system works

A pure decision engine records every legal transition; a model adapter decodes video and runs the released Moment-DETR and CLIP models. After the first result, one reply either filters the moments already retrieved or triggers one bounded crop search. Workers run under time and memory limits, every request is bound to hashes of its video, checkpoint and region, and a failed search is recorded as failed. [Method and guarantees](docs/studio-method-and-replay.md)

Replay all 560 recorded routing decisions with Python 3.12 and no third-party packages:

```sh
mkdir -p outputs
python3.12 -I -B reports/studio-routing-20261027/replay/replay.py --output outputs/recorded-routing-replay-NEW.json
```

## Earlier studies

These came before the grounding work. Each kept its negative or mixed result.

| Study | Outcome | Report |
| --- | --- | --- |
| Localizer adaptation | First-choice matches 16 → 17 of 30; mean IoU slightly lower | [Mixed](reports/localizer-comparison-v1/summary.md) |
| Learned question policy, 100 sources | Learned 93 matches with 26 questions; a fixed gap rule 96 with 45 | [Simple rule wins](reports/policy-followup-v2/summary.md) |
| Extra CLIP-guided candidate | Coverage 122 → 126 of 128, then 123 → 122 on replication | [Did not replicate](reports/clip-fallback-replication-20261015/summary.md) |
| Semantic reranker, 399 sources | Original 357 hits, learned 346 | [Stopped](reports/reranker-nested-20261019/summary.md) |
| Learned feedback, six paired fits | 90% vs 90.3% for ordinary filtering | [No benefit](reports/feedback-study-20261019/interpretation.md) |
| Intended-occurrence learning, six fits | 30.7% vs 63.2% for filtering | [Negative](reports/intent-learning-20261023/summary.md) |
| Certified readout, internal assessment | 3 of 48 hits vs 30 of 48 for the crop control | [Negative, family stopped](reports/intent-internal-assessment-20261026/summary.md) |

The [research log](docs/research-log.md) and [working report](docs/academic-report.md) record every attempt, including the failed ones.

## Course deliverables

The paper is on [Overleaf](https://www.overleaf.com/project/6b06003134d533e229601a6f), mirrored from [`paper/`](paper/README.md). The talk uses these [slides](output/pdf/finding-the-moment-presentation-20261124.pdf) and this [script](docs/presentation-script-20261124.md). The [checklist](docs/submission-checklist.md) tracks what remains. Earlier paper and slide versions stay in `docs/paper/`, `docs/presentation/` and `output/pdf/`.

## Setup

Python 3.12, from this directory:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
.venv/bin/python -m pip install --no-deps --no-build-isolation -e .
.venv/bin/python run.py bootstrap
.venv/bin/python run.py predict --video /absolute/path/to/clip.mp4 --query "A person picks up a bag"
```

Setup downloads pinned public sources and model assets. Prediction supports clips up to about 150 seconds at one frame every two seconds; scores are not calibrated probabilities. Run `.venv/bin/python run.py test` after logic changes. [Reproduction guide](docs/reproduction.md) · [Phase-two reproduction](docs/phase2-reproduction.md) · [Fresh-environment check](reports/fresh-main-environments-20261023/summary.md). Full retraining from a fresh install has not been verified.

| Location | Contents |
| --- | --- |
| `src/clarify_video/`, `scripts/` | Pipeline, experiments and reporting |
| `evidence_qa/` | Evidence player, NExT-GQA tools, grounding heads and the video-language-model kernel |
| `workflow_compare/`, `workflow_recordings/` | Two-recording comparison |
| `web/` | Local interface |
| `reports/`, `provenance/` | Evidence and source locks |
| `paper/`, `docs/` | Paper source, protocols and guides |
| `data/`, `.cache/`, `vendor/`, `outputs/` | Ignored local videos, weights, upstream code and generated files |

An optional human study is prepared but was not run; it is needed only for a claim about real users ([checkpoint](docs/checkpoint-human-review.md)). Attribution and licenses are in [THIRD_PARTY.md](THIRD_PARTY.md). Large assets and raw human responses stay outside Git.
