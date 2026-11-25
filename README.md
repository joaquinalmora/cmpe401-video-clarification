# Moment: video search with clarification

A local interactive video-search system: enter a query, play a proposed moment, then use one categorical reply to filter existing candidates or request one bounded crop search. It combines attributed pretrained Moment-DETR/CLIP components with an owned session engine, model adapter, resource supervision, local API/workbench and model-free decision replay.

The research asks when feedback should rerank existing moments and when it should spend compute searching again. Source-grouped studies, small trained adapters/policies and explicit cheap controls retain mixed and negative findings. [Architecture and guarantees](docs/studio-method-and-replay.md), [portfolio description](docs/portfolio-description.md) and [walkthrough draft](docs/portfolio-walkthrough-draft.md) explain the system and evidence.

## Ask a question and play the evidence

The evidence player shows a multiple-choice answer and its clip, then lets you inspect the result of one finer search. Try the [public rabbit-footage demo](evidence_qa/reports/mdn-rabbit/answer.html) or ask [which recipe step happened out of order](reports/evidence-qa-20261118/recipe.html). The first uses an independent subtitle track. The second uses human-annotated step starts and a recipe dependency graph. It flagged two published order errors and missed nine across three recordings. On 200 untouched NExT-GQA test questions, the open video-language model Time-R1-7B found the evidence interval with 0.320 mean IoU and answered 79.5% correctly, without NExT-GQA grounding labels. That beats our best learned CLIP-feature head (0.219; +0.102, 95% CI +0.062 to +0.142) and a fixed middle-of-video guess (0.166), both pre-registered and Holm-corrected. An earlier study had shown that frame-level CLIP features carry almost no grounding signal for these questions. [Video-language model result](reports/nextgqa-vlm-20261124/test-result.md) · [CLIP grounding study](reports/nextgqa-grounding-20261121/README.md) [Evidence, limitations and reproduction](reports/evidence-qa-20261118/README.md)

## Compare two attempts at the same task

Give Moment two screen recordings and it finds lasting visual differences, even when the recordings advance at different speeds. When a screen recurs, you can choose which attempt to inspect. You can also specify a field to compare. Open a demo locally to play both recordings at the located moments. [Failed shipment demo](workflow_recordings/failed-save.html) · [Choose an attempt](workflow_compare/reports/repeated-attempt.html) · [Compare a single field](workflow_recordings/channel-field.html)

[![Two dispatch recordings at the moment one confirms a shipment and the other puts it on hold](workflow_recordings/failed-save.png)](workflow_recordings/README.md)

Across five independently designed examples, both whole-screen methods found four expected outcomes and missed a changed quantity. A separate user-selected field experiment found a number changing and ignored an unrelated status update. [Results and limits](workflow_recordings/README.md) · [Compare your own recordings](workflow_compare/README.md)

## Try one correction

The generated **second-flash fixture** lets you search, play a proposed moment, answer “Later,” and play the revised selection. Its video and predictions are fixtures that demonstrate the interaction and trace replay.

Use macOS, Python 3.12 and ffmpeg/ffprobe with `libx264` on `PATH`. Keep this directory named `video-clarification`, give its parent write access, and have at least 5 GB free for the runtime reserve. From this directory, install the six-package controller and start the fixture:

```sh
python3.12 -m venv outputs/studio-controller/.venv
outputs/studio-controller/.venv/bin/python -m pip install -r requirements-studio-standalone.lock.txt
PYTHONDONTWRITEBYTECODE=1 outputs/studio-controller/.venv/bin/python -B scripts/video_studio.py demo --output outputs/studio-demo-NEW --port 4018
```

Open the printed local URL, search for **“Find the second flash,”** and play the first selection at **4–6 seconds**. Choose **“Later,”** then play the revised selection at **8–10 seconds** and download its trace. Stop with Ctrl-C. Choose a fresh output name on each run. The standalone controller supplies the fixture workers and needs no sibling project environment.

| First selection, 4–6 seconds | After “Later,” 8–10 seconds |
| --- | --- |
| ![Generated second-flash fixture before clarification](reports/studio-browser-fix-20261026/desktop-initial.png) | ![Generated second-flash fixture after clarification](reports/studio-browser-fix-20261026/desktop-recovered.png) |

These retained browser captures use generated media and fixture predictions. The [standalone quickstart](docs/quickstart.md) shows how to replay the downloaded bytes and repeat the source-copy API check. [Browser acceptance](reports/portfolio-browser-20261027/summary.md) records the search → reply → playback → trace → replay flow on desktop and phone.

## Project status

Ego4D approval is pending following the signed agreement; verify the existing request through the current official [Lab22 access portal](https://www.lab22.ai/ego4d) before starting the prepared natural-video study.

For continuation, start with the [course handoff](../HANDOFF.md), then the [video roadmap](docs/roadmap.md). The [dated résumé timeline](docs/portfolio-timeline-20261027.md) sets the next milestones through December 13: first-use engineering, a bounded long-video extension, fair evaluation and product refinement before final delivery. M0 and M2 are verified; M1 install/API is verified. The [generated300-second real-model operational run](reports/long-video-operational-20261027/summary.md) completed in23.84seconds with two fine-window calls; this is operation, not measured retrieval accuracy. The [offline viewer and feature/decision replay](docs/long-video-replay.md) are implemented with [current browser and visual acceptance](reports/portfolio-browser-20261027/summary.md) verified:14checks, seven screenshots and no new model calls. The next ML question is the [reviewed conditional natural-video proposal](docs/long-video-natural-study-proposal-20261027.md). The user selected Ego4D and signed the agreement; approval and confirmation of permitted uses remain pending before collection. Finishing an experiment or report does not end that sequence. Results below are completed studies; they are not instructions to rerun closed evaluations. No SOTA or actual-human-benefit claim is made.

The new [temporal question-value direction](docs/question-value-direction-20261026.md) is implemented: a standard-library decision core, [eight synthetic robustness cases](reports/question-value-synthetic-20261026/summary.md), and a [completed TRAIN-only metadata audit](reports/question-value-train-audit-20261026/summary.md). All243hypothetical channel/cost settings and four triggers are retained. Asking can help or harm depending on assumptions;42/140fitting targets have no successful candidate. These are reused training annotations and simulated replies, not a new held-out or human-performance result. The closed readout assessment remains closed.

## Local interactive studio

The new [studio](docs/video-studio.md) connects video retrieval, one optional reply, bounded recovery search and trace replay. The [real-model operational smoke](reports/video-studio-20261026/summary.md) completed initial retrieval and an8-second physical crop retrieval on locally generated media:12.836worker seconds,1.308GBsampled peak, two cold feature accesses. This establishes pipeline operation; retrieval improvement and human benefit were not measured. The [normal-Terminal browser run](reports/studio-browser-fix-20261026/summary.md) passed all five interaction/layout/playback checks. Its wrapper failed afterward on test-only JSON number coercion; raw-response preservation is fixed and independently verified offline. The failed attempt is retained.

The [fixed natural-video demonstration](reports/video-studio-natural-20261026/summary.md) now also completes all four control traces on the predetermined150secondTRAINclip:24.833worker seconds,1.207GBsampledpeak, one initial/one physical crop,12ended process identities. Conditional recovery kept a compatible original and avoided the crop; always-search selected a different interval. No quality comparison was made. Four-policy portable replay passed without numerical libraries.

The [fixed routing comparison is complete and independently verified](reports/studio-routing-20261027/summary.md): original ranking43/140hits, filtering83, conditional recovery83 and always-search79. Conditional recovery requested one crop but added no hit; always-search rescued5filtering failures and harmed9correct results. Actual shared work was70initial+137crop requests, all cold, with1.581GBsampledpeak and3,986.020/7,200chargedseconds. The70sources are reused TRAIN, replies are simulated and41clips share disclosed new preprocessing; no held-out or human-benefit claim follows. All560recorded control traces replay without numerical libraries.

Replay the complete recorded comparison with Python3.12 and no third-party packages:

```sh
mkdir -p outputs
python3.12 -I -B reports/studio-routing-20261027/replay/replay.py --output outputs/recorded-routing-replay-NEW.json
```

The self-contained bundle includes predictions, simulated replies, identities and the frozen pure engine. It omits targets, quality metrics, media and model assets. [Actual isolated replay proof](reports/studio-routing-20261027/portable-replay.json) and [reproduction](docs/studio-routing-reproduction.md). The current [six-page systems paper](output/pdf/bounded-feedback-recovery-20261027.pdf), [six recording slides](output/pdf/studio-routing-presentation-20261027.pdf) and [370-word narration](docs/studio-presentation-script-20261027.md) synthesize this result; human authorship review, timed rehearsal and recording remain. Earlier scientific candidates are preserved.

The [studio guide](docs/video-studio.md) covers setup, standalone controller dependencies, browser acceptance and replay. [Method and replay guarantees](docs/studio-method-and-replay.md) explain the owned mechanism and its limits, and the [portfolio objective](docs/portfolio-objective-20261026.md) defines the remaining delivery goals.

## Findings

| Study | Measured outcome | Interpretation/evidence |
| --- | --- | --- |
| Localizer adaptation | Fresh project-validation first-choice matches 16→17/30; mean IoU slightly lower | [Mixed result](reports/localizer-comparison-v1/summary.md); no reliable overall superiority |
| Frozen policy comparison, 100 sources | Learned 93 matches/26 questions; direct 83/0; fixed gap 96/45 with higher utility | [Ideal-answer simulation](reports/policy-followup-v2/summary.md); learned policy does not beat the simple gap rule |
| Extra CLIP-guided candidate | Pilot coverage 122→126/128; unchanged replication 123→122/128 | [Failed replication](reports/clip-fallback-replication-20261015/summary.md); retain original candidates |
| Semantic reranker, 399 reused sources/104 fits | Original 357 hits versus learned 346 | [Advancement failed](reports/reranker-nested-20261019/summary.md); branch stopped |
| Feedback comparison, six paired fits | Learned 90% versus ordinary+filter 90.333%, original 88% | [No incremental benefit](reports/feedback-study-20261019/interpretation.md); no directional development corrections and the 3-point gate was unattainable |
| Intended-occurrence audit | Fixed 400-source pool; 94 TRAIN/38 development informative sources; original23/76, filter48/76, crop45/76 hits | [Support/headroom passed](reports/intent-audit-20261023/summary.md); confirmation uninspected |
| Matched intended-occurrence learning, six fits | Raw feedback70/228 seed-episode hits (30.7%) versus filter144/228 (63.2%); swapped answers70/228 | [Valid negative result](reports/intent-learning-20261023/summary.md); all four advancement conditions failed; stop recipe |
| TRAIN-only mechanism diagnosis | One of four source pairs fully resolved after fixed 3,200 updates; answer-zeroed anchor 0/4 | [Partial training capacity](reports/intent-diagnostic-20261023/summary.md); no development/confirmation evaluation or generalization claim |
| Direct answer-conditioned span selector | Target-free grid covers188/188TRAINtargets; new model solves3/4TRAINpairs (7/8hits), zeroedanchor0/4 | [New formulation](reports/intent-span-study-20261025/summary.md); failed fixed4/4capacitygate, no development/confirmation advancement |
| Certified frozen readout, internal TRAIN assessment | Primary3/48hits versus frozen crop30/48;34required; both precisions agree | [Completed negative assessment](reports/intent-internal-assessment-20261026/summary.md); stop this family, close24-source assessment to retuning |
| Studio routing, fixed70source/140intent reused-TRAIN comparison | Filter83hits, conditional83, always79; always5rescues/9harms | [Completed system/control comparison](reports/studio-routing-20261027/summary.md); compatibility is a weak recovery trigger; no new fit/default or human-benefit claim |

The first policy pilot's never-ask outcome, nested policy diagnostic and all failed attempts remain in [the research log](docs/research-log.md) and `reports/`. Annotation-defined targets, ideal simulated answers, manual labels and real human responses are distinct evidence. Source-disjoint project splits can still overlap upstream localizer pretraining. Development reuse and small samples limit generalization.

The intended-occurrence audit, matched learned-feedback study and separate TRAIN-only diagnosis are complete. All six fits and cached independent reconstruction passed, but learned feedback failed the advancement gate. Keep this recipe stopped: no extra epochs, seeds, grid, pool redraw or confirmation scoring. The 76 development episodes repeat across three seeds; 228 seed-episodes are not independent cases. Read [the roadmap](docs/roadmap.md) for remaining reporting and human deliverables.

A new [October25 TRAIN-only candidate-headroom audit](reports/intent-candidate-headroom-20261025/summary.md) found that59of78filteringerrors have no correct interval among the originaltenproposals; another19are potentially repairable by reranking. These target-using oracle counts diagnose a coverage bottleneck, not learned improvement. Further free-form video research is active through [the roadmap](docs/roadmap.md); development and confirmation remain untouched by this new stage.

The [October 25 frozen-readout witness](reports/intent-readout-probe-20261025/summary.md) resolves all four TRAIN pairs on the new selector’s unchanged hidden features. It is separate explanatory optimization, with a disclosed solver-option deviation, and does not replace the failed 3/4 gate or establish generalization. The subsequent [original-objective convex probe](reports/intent-convex-objective-20261025/summary.md) also resolves all four pairs with a numerical objective-gap upper bound of 0.000260. The larger [70/24 internal TRAIN study](reports/intent-internal-study-20261025/summary.md) stopped at its optimization-certificate gate before holdout scoring: generalization remains unassessed. A [separate constrained Newton continuation](reports/intent-newton-20261026/summary.md) now certifies both readouts on the unchanged fitting problem. Objective changes were small; this resolved a conservative certificate obstacle. The subsequent [locked internal assessment](reports/intent-internal-assessment-20261026/summary.md) completed: primary3/48hits versus crop30/48 and34required. Accuracy and mean-IoU gates failed; this family stops and the24-source assessment is closed to retuning. Development and confirmation remain excluded.

## Setup and use

Use Python 3.12 and the pinned environment from this project directory:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
.venv/bin/python -m pip install --no-deps --no-build-isolation -e .
.venv/bin/python run.py bootstrap
.venv/bin/python run.py predict --video /absolute/path/to/clip.mp4 --query "A person picks up a bag"
```

Setup downloads public pinned sources/model assets. Local prediction supports approximately 150 seconds, sampling one frame every two seconds; longer video needs a separate design. Scores are not calibrated correctness probabilities.

[Reproduction guide](docs/reproduction.md) covers first-policy/follow-up freeze restoration and historical adaptation commands. [Phase-two reproduction](docs/phase2-reproduction.md) covers cached reports, paper builds, shared helpers and tested limits. Full fresh-install retraining has not been verified. Never run historical baseline/evaluation commands in the evidence checkout merely to resume work.

## Optional human study

The prepared `human-comparison-v3` has three practice and eighteen study cases. No actual v3 export was supplied/ingested; browser-only progress may exist. Participation is optional for current model/simulator claims and necessary for a future actual-human-benefit claim. [Human checkpoint](docs/checkpoint-human-review.md) and [review guide](docs/human-review-guide.md) apply only when that task is requested; preserve original browser/profile, payload revision and exports.

## Verification and deliverables

For affected logic changes, run `.venv/bin/python run.py test`; review-state checks use `node --test tests/*state.mjs`. Experiment-specific E2E artifacts are indexed by their reports. Reuse valid checks for unchanged code; documentation updates do not require model inference.

[Submission checklist](docs/submission-checklist.md) tracks the report, presentation and repository. The [working paper](docs/academic-report.md) and [six-page October 26 review PDF](output/pdf/selective-clarification-review-20261026-internal.pdf) include completed mechanism studies, numerical certification and the negative internal assessment; [build/visual receipt](reports/paper-review-internal-20261026.json). Historical October 17 and 23 versions are preserved. [Presentation script](docs/presentation-script.md) accompanies [six local recording slides](output/pdf/clarification-presentation-20261026.pdf) and [editable source](docs/presentation/clarification-20261026.tex); rehearsal, measured delivery time and recording remain.

| Location | Purpose |
| --- | --- |
| `src/clarify_video/`, `scripts/` | Original pipeline, experiments and reporting |
| `web/` | Local review interface |
| `reports/`, `provenance/` | Evidence, source locks and measured limits |
| `data/`, `.cache/`, `vendor/`, `outputs/` | Ignored local videos, weights, upstream sources and generated assets |

Read [THIRD_PARTY.md](THIRD_PARTY.md) for attribution/licenses. Large assets and raw human responses stay outside Git. All work remains local; publication and submission require explicit instructions.

[Fresh main-environment verification](reports/fresh-main-environments-20261023/summary.md) passed actual isolated installation of 28 exact pins, dependency consistency/import origins and copied-source acceptance. Full scientific retraining/model-asset bootstrap remain unverified.

The working report, six-page paper and six-slide recording draft include the completed internal assessment. Historical October 23 and earlier October 26 mechanism snapshots remain preserved. The optional [readout dependency lock](requirements-readout.lock.txt) adds SciPy for that diagnostic; its fresh installation is not covered by the main-environment receipt.

[Numerical reproduction](docs/intent-numerical-reproduction-20261026.md) documents dependency/layout setup, synthetic artifact-producing checks and omitted local assets. The [fresh optional install attempt](reports/intent-optional-install-20261026/summary.md) remains unverified; it does not invalidate the earlier main-lock installation receipt.
