# Selective Clarification for Temporal Video Search

Current synthesis: the [six-page systems paper](../output/pdf/bounded-feedback-recovery-20261027.pdf), [six recording slides](../output/pdf/studio-routing-presentation-20261027.pdf) and [370-word narration](studio-presentation-script-20261027.md) include the completed70-source/140-intent routing comparison. Filtering83hits, conditional83 and always79 constrain the heuristic. The earlier [negative-study paper](../output/pdf/selective-clarification-review-20261026-internal.pdf) and internal3/48versuscrop30/48 remain preserved; that family and its24-source assessment stay closed. This extended working report retains the detailed evidence chronology; final authorship review and recording remain.

## October19 extension — learned semantic reranking, negative result

The prespecified exploratory four-outer/three-inner source-group comparison completed104ridge fits on399historical development sources. Five score/geometry features and512candidate–query products were compared with original ordering, CLIP cosine and tuned geometry. Pooled first hits: original357/399,cosine218,geometry344,semantics346; mean first IoU0.780378original versus0.767435semantic. Semantic gains7and loses18,net−11; paired conditional bootstrap95% difference[−5.263,−0.251]percentage points. Both prespecified advancement conditions fail. Retain original first-answer ranking. Offered-three oracle coverage380→383 is secondary and is not evidence of human benefit. Historical development reuse/overlapping fitting sets limit inference; no final set or all-data deployment refit. Astra independently reconciled cached outcomes/selection/receipts. [Full report](../reports/reranker-nested-20261019/summary.md). Earlier dated paper/PDF snapshots remain unchanged.


CMPE 401 — extended working report. Historical October 23 formatted companion: [six-page paper](../output/pdf/selective-clarification-review-20261023-diagnostic.pdf). Measurement coverage includes the October 19 reranker/feedback extensions, October 20 resource pilot, and completed October 23 intent audit and negative matched-learning study; the current October26paper also includes the later mechanism and internal-assessment results; final authorship review remains.

This is an evidence/writing draft, not the final formatted submission. The core abstract/conclusion and current paper include the later negative internal assessment; detailed extension records remain below and in dated reports. October 20 intent preparation/resource feasibility is in [the resource report](../reports/intent-resource-20261020/summary.md), with no new quality/training result. The [October 17 five-page review PDF](../output/pdf/selective-clarification-review-20261017.pdf) and [editable source](paper/selective-clarification-20261017.tex) predate those extensions. Use [report requirements](report-plan.md) and [the checklist](submission-checklist.md) to prepare and verify a newly dated final version. No actual human-benefit or unseen-pretraining claim is established.

## Abstract

Temporal video search must locate the intended event as well as interpret a query. This project combines attributed pretrained CLIP/Moment-DETR components with trained clarification experiments and an owned local interaction/recovery runtime. Earlier learned policies and adapters produced mixed or negative results: a simple score-gap policy retained higher utility in the frozen comparison, raw intended-occurrence learning failed its advancement conditions, and a numerically certified readout reached3/48internal hits versus historical crop30/48. These families and exposed assessments remain closed.

The implemented studio separates selecting an existing proposal from one physical crop retrieval. It provides playable results, one categorical reply, bounded workers, immutable provenance and standard-library replay. In a fixed70-source/140-intent reused-TRAIN comparison, filtering and conditional recovery each reached83hits; always-search reached79 after5rescues and9harms. Compatible originals existed for139intents, so the conditional trigger searched only once and added no hit. This identifies an implemented heuristic's limitation rather than a positive learned-policy result.

All207cold model requests completed with1.581GBsampledpeak; the family closed at3,986.020/7,200chargedseconds. A separate1,800secondmedia family preserved originals and made41explicit common re-encodes. Main verification and independent cached arithmetic reproduced the score, and all560recorded decisions replayed without numerical libraries or model assets. Perfect simulated replies, reused fitting sources and possible upstream exposure limit interpretation. Held-out effectiveness, actual human benefit, optimal routing and SOTA remain unestablished.

## 1. Introduction

Finding a particular event inside a video requires both understanding a request and locating its temporal boundaries. Returning one interval is efficient when the first result is correct. When multiple candidate moments differ, a short interaction might help a searcher identify the intended event. However, asking every time imposes effort even when the first result already meets the request. Questions also cannot recover an event missing from all offered choices.

The initial research question asked whether a lightweight policy could identify when offering retrieved alternatives was worth the interaction. The current studio additionally asks **when should a reply rerank existing moments, and when should it trigger one bounded recovery search?** The broader project motivation includes linguistic ambiguity, but the initial training target is narrower: whether an ideal selection among fixed model candidates could correct a first-result localization failure. A clear request can produce an incorrect result, and several valid intervals do not by themselves make a request ambiguous.

The system initially supports short videos, one natural-language query, and at most one thumbnail-choice question. Its engineering objectives are reproducible local operation, small compute requirements, automatic generation of provisional training targets, and explicit separation of simulated and observed interaction outcomes. The contribution under investigation is a selective interaction policy and its evaluation, not a new video encoder or a reproduction of the full Moment-DETR benchmark. Novelty relative to the wider literature has not yet been established.

## 2. Related Work

### 2.1 Temporal localization and QVHighlights

Lei, Berg, and Bansal introduced QVHighlights for natural-language video moment retrieval and highlight detection, together with Moment-DETR, an encoder-decoder model that predicts temporal windows. This supplies the dataset, task formulation, and pretrained localizer used here. Our raw-video, CLIP-only pipeline and small samples differ from the authors' full benchmark configuration; the reported pilot metrics are not a benchmark reproduction. [Lei et al., 2021](https://proceedings.neurips.cc/paper_files/paper/2021/hash/62e0973455fd26eb03e91d5741a4a3bb-Abstract.html); [official implementation](https://github.com/jayleicn/moment_detr).

### 2.2 Frozen image and text representations

CLIP learns aligned image and text representations from paired supervision. The project uses a frozen ViT-B/32 CLIP encoder to avoid training a video representation model from scratch. Frame features and token-level text features feed the released localizer; the small adaptation experiment updates the temporal localizer while retaining the encoder. CLIP itself is not fine-tuned in these pilots. [Radford et al., 2021](https://proceedings.mlr.press/v139/radford21a.html); [official CLIP implementation](https://github.com/openai/CLIP).

### 2.3 Clarification in information retrieval

Aliannejadi et al. studied clarifying questions for open-domain conversational information seeking and introduced Qulac. Their work motivates separating the opportunity provided by a question from the ability to select a useful question. An oracle outcome is an upper-bound-style diagnostic under its assumptions, rather than evidence of actual human benefit. That work concerns conversational retrieval rather than this project's video interval selection. [Aliannejadi et al., 2019](https://doi.org/10.1145/3331184.3331265).

Mass et al. studied clarification question selection backed by passage retrieval. This is adjacent evidence for grounding interaction in retrieval results, but does not establish novelty for video clarification. The closer video-specific work below defines important limits on the novelty claim. [Mass et al., 2022](https://aclanthology.org/2022.dialdoc-1.7/).

### 2.4 Interactive video retrieval and query refinement

Ma and Ngo use reinforcement learning to navigate video-corpus moment results using feedback over multiple interactions, evaluated on TVR and DiDeMo. Their work establishes relevant prior art for learned interactive moment retrieval. Our current experiment is restricted to one ask/skip decision among fixed candidates within a short video. [Ma and Ngo, 2022](https://arxiv.org/abs/2302.09522).

FuzzySeek supports multimodal refinement of imprecise video queries, including proactive clarification suggestions and query rollback, and reports an 11-participant study. Interactive clarification for video retrieval is therefore already an established research direction. Our intended contribution is a reproducible, modest-compute comparison of selective asking, explicit interaction cost, and ideal-versus-observed answers; distinct novelty within that narrower scope remains unverified. [Mishra et al., 2026](https://doi.org/10.1145/3742413.3789095).

Dong et al.'s similarly named temporal grounding with relevance feedback addresses whether a query-related segment exists, including queries with no relevant segment. It is not equivalent to user clarification. This motivates distinguishing absence of a target from failure to retrieve it; our unrepairable category means no offered interval reaches the annotated IoU threshold; it does not establish that relevant content is absent from the video. A negative policy label also includes first-correct cases. [Dong et al., 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/4b96695d9885f038110b8b16ef50e882-Abstract-Conference.html).

## 3. Methodology

### 3.1 Data, partitions, and provenance

QVHighlights annotations are pinned to upstream revision `b7e553ac3b0c898ee6b85e03ee507c064eab89ca`. Local video files come from the community mirror `ayushsdev/qvhighlights-videos`, revision `085b603a6b9fdf3db7508398614307c24ba5600d`. Local integrity and duration checks do not independently authenticate equivalence to the original video archive.

All experimental partitions group by original source video, so different clips or queries derived from one source cannot cross a new experiment's train/development boundary. Selection occurs before inference, uses a recorded seed, and retains failures without replacement. These precautions prevent leakage across our own partitions. They do not remove exposure during the released localizer's original training or checkpoint selection.

| Stage | Selection | Purpose and evaluation status |
| --- | --- | --- |
| Baseline | 30 distinct official-validation sources; seed 401 | Exploratory validation; released checkpoint already selected using validation |
| Localizer adaptation | 16 training and 8 development sources from official training; seed 401 | Pipeline feasibility; development selects the epoch and may have been seen during original pretraining |
| Drafted reviews | Manually designed cases from adaptation training sources | Protocol feedback; neither retrieved-candidate evaluation nor accepted training labels |
| Fresh human pilot | 6 new official-training sources; seed 402 | Workflow evaluation; excludes earlier sources, but possible original-pretraining exposure |
| Automatic policy pilot | 200 training and 50 development sources selected from official training; seed 403; one training download failed | Oracle-supervised ask/skip fitting; development selects thresholds, not an independent test |
| Frozen policy follow-up | 150 development and 100 evaluation sources from official training; seed 404; all completed | Existing policy weights/scaler fixed; evaluation sources excluded from this project’s fitting and threshold selection, but potentially seen in upstream localizer training |

The policy batch excludes every official-validation source, all earlier adaptation and review sources, and the initial pizza demonstration. Original human exports remain unchanged in ignored local storage. QA records are explicitly synthetic and kept separate. Manifest and dataset hashes link derived artifacts to their exact inputs.

### 3.2 Video localization and candidate construction

The initial localizer is the unchanged released CLIP-only Moment-DETR checkpoint with 4,228,873 parameters. Videos are sampled at one frame every two seconds, supporting approximately 150 seconds per clip. Frozen CLIP ViT-B/32 features are cached. Processing uses an Apple M4 CPU with four PyTorch threads.

For interactive experiments, candidate windows are processed in model-score order. A candidate is suppressed if its temporal IoU with any retained candidate is at least 0.7; at most three remain. This keeps the first result while removing near-duplicate windows. No target annotations are used to choose displayed alternatives. The choice question is a fixed template: “Which of these moments matches the event you are looking for?” There is no trained language generator. Short midpoint previews help navigation, and the full predicted intervals remain available in the human interface.

### 3.3 Metrics

For intervals A and B, temporal IoU is the duration of their intersection divided by the duration of their union. Each candidate is scored against the best-overlapping reference interval for that query. A threshold match has IoU at least 0.5. First-candidate recall counts queries whose first candidate matches; candidate coverage counts queries with at least one matching candidate in the stated set. The baseline/localizer comparison uses raw ranked top-three predictions before suppression; policy/candidate experiments use retained offered choices after NMS. These metrics are distinct. Candidate coverage assumes access to the best candidate and does not measure the system's ability to select it.

For the policy simulator, define utility as `(number of threshold matches − 0.05 × number of questions) / number of completed queries`. The question penalty is a prespecified engineering preference, not a measured human cost. Report recall and question counts alongside utility so the tradeoff remains visible. Failures and incomplete queries are reported separately. This project does not currently report benchmark mAP.

### 3.4 Small localizer adaptation

The feasibility adaptation uses 16 training clips, batch size one, AdamW at 1e-5, five epochs, and the upstream configured localization, matching, classification, saliency, and auxiliary losses. The frozen encoder provides cached features. Text encoding retains up to 77 tokens to match the raw-video inference path. The eight development clips select the saved epoch; no final test result is available. Original baseline predictions are retained independently of adapted weights.

### 3.5 Human workflow pilots

The first drafted review presented manually curated A/B clips, elicited an initial interpretation, and then revealed a question and an invented target. Eleven of twelve cases were completed; the participant reported only understanding the task partway through. A retry added explicit practice and distinguished a single intended moment from all matching moments. Six reviews and two practices were completed, using repeated footage. These rounds inform protocol design, not retrieval effectiveness.

The fresh pilot uses real retrieved candidates on six different videos. The participant first judges the clarity of the prompted goal and whether the first result matches, then sees alternatives and chooses A/B/C, neither, or uncertain. First-result exposure can anchor the later choice. Direct-answer, always-ask, and fixed score-gap policies are replayed on the same answers; participants were not randomized across policies. The participant was told the aggregate first-result success before review, so this was not blinded.

### 3.6 Automatic oracle-opportunity supervision

The released encoder and localizer are frozen for policy collection. The same fixed candidate selection rule is applied to all sampled queries. Reference annotations then assign one of three categories:

1. **First correct:** the first offered candidate already meets IoU 0.5.
2. **Repairable:** the first candidate misses, but an offered alternative meets IoU 0.5.
3. **Unrepairable:** no offered candidate meets IoU 0.5.

Only repairable cases receive a positive ask/skip training label. The simulator assumes an ideal answer chooses a threshold-valid offered candidate whenever one exists. Thus asking preserves first-correct successes, rescues repairable cases, and cannot rescue unrepairable ones. It has no model of misunderstanding, user effort variation, uncertainty, or preference among multiple valid targets. These labels represent annotation-defined opportunity, not human ambiguity or question usefulness.

Collection is capped at 4,000,000,000 downloaded media payload bytes, 45,000,000 bytes per clip, and 2,700 active seconds, with a 5 GB free-space reserve. The time and disk guards are checked between cases; an in-progress operation can exceed the time boundary. Network bytes from failed partial downloads count toward the recorded budget. Interrupted raw reads are conservatively charged their full requested allowance when the returned byte count is unavailable; recorded payload is then an upper bound. Existing cached media do not consume this run's network budget. Per-case progress is saved for resumption. There are no paid services or GPU requirements.

Before fitting, a structural audit checks partition identities, exclusions, hashes, interval validity, and derived labels/features. A small, category-stratified sample of training cases receives a frame-based plausibility inspection. This is a limited inspection with reference exposure; it is not full-video human verification. The nine inspected training cases included misleading midpoint previews, a broad subjective caption, multiple disjoint references, and a near-threshold candidate (IoU 0.4948). Original labels were retained for the explicitly annotation-defined experiment; these observations do not certify semantic or human usefulness. Fitting requires at least 90% completed queries in each split and at least five training cases in each binary class.

The information flow separates supervision from inference:

```mermaid
flowchart LR
    V[Video and query] --> E[Frozen CLIP features]
    E --> L[Frozen temporal localizer]
    L --> C[Up to three retrieved intervals]
    C --> F[Prediction-only features]
    F --> P[Ask or answer policy]
    R[Training reference intervals] --> T[Oracle opportunity targets]
    C --> T
    T -. Training only .-> P
    P --> O[First result or candidate choice]
```

References generate training targets and evaluation outcomes; they do not enter the decision features or the public choice prompt. The final paper can render this as a compact pipeline figure.

### 3.7 Learned ask/skip policy

The policy is class-weighted logistic regression with eight input features: top score, first-to-second and first-to-third score gaps, mean candidate score, top and minimum normalized interval widths, maximum overlap with the top candidate, and retained choice count divided by three. These depend only on model candidates and video duration. Reference windows and future user answers are excluded from the inference interface.

Features are standardized using training means and standard deviations only. Optimization is deterministic full-batch gradient descent from zero initialization: 1,000 steps, learning rate 0.05, and L2 weight penalty 0.01. The model has eight coefficients and one intercept. Class weighting addresses label imbalance during fitting; reported evaluation retains the original sample prevalence. The resulting sigmoid score is not assumed calibrated.

The learned decision threshold is selected on development utility from 0 to 1 in increments of 0.025, plus a never-ask setting. Ties favor fewer questions and then a higher threshold. Comparisons include direct answer, always ask, the earlier fixed gap threshold of 0.08, and a development-tuned gap rule from a prespecified grid. Both tuned policies use the same development set for selection and reporting; their metrics are selection results, not independent test estimates. Saved-model reload must reproduce predictions.

### 3.8 Preregistered frozen-policy follow-up

The first fitted policy is retained without changing its coefficients, standardization, or localizer. A second deterministic sample (seed 404) allocates 150 new source groups to development and 100 to evaluation. It excludes every source planned in earlier policy, adaptation, and review work, including failed downloads, and all official-validation sources. Each source contributes one original query. The sample remains drawn from official training annotations, so this is a holdout for our policy workflow rather than a test of an unseen-pretraining localizer.

The development partition must complete at least 90% of its planned queries and contain at least five repairable and five non-repairable cases. Otherwise the run stops before evaluation without replacement or expansion. With adequate support, the existing learned score and gap baseline are thresholded using the original grids and question cost. A saved freeze binds the selected thresholds to the model, original annotations, development evidence, and implementation. Evaluation cannot start before that freeze. Both partitions share one additional 4 GB media and 45 active-minute collection limit with a 5 GB free-space reserve.

The frozen comparison includes direct, always ask, fixed gap, development-tuned gap, the original never-ask policy, and the newly thresholded policy. Completed-query metrics and hits per planned query preserve failure visibility. Paired source bootstrap differences from direct answer use 2,000 resamples and seed 405; 95% percentile intervals describe sampling uncertainty under the ideal-answer simulator only. Fewer than five repairable evaluation cases or under 90% evaluation completion makes the rescue comparison inconclusive regardless of its point estimate. No human answers, new coefficient fitting, or outcome-dependent sample enrichment enter this experiment. Protocol: `docs/followup-evaluation-plan.md`.

### 3.9 Phase2: value prediction and candidate availability

The nested policy diagnostic reused399historical official-TRAIN sources, with only23repairable events, four source-disjoint outer folds and three inner folds. This diagnostic uses converged L-BFGS-B logistic fits and exact inner out-of-fold threshold search, separately from the historical fixed-step gradient-descent/grid recipe. Prediction-only regularized logistic objectives were compared with a tuned gap baseline under the same prespecified simulator utility. This is exploratory reuse of exposed development data, not a new final evaluation.

The candidate experiment preserves the released checkpoint, first two choices and direct answer. It replaces only a third interval, keeping its duration fixed. The last valid cached text token is projected through the released CLIP text-projection matrix into the frame embedding space and normalized. A fixed feature-bin-start window bank, original third window and final legal start are ranked by fractional-overlap-weighted frame/query cosine similarity, excluding windows with IoU≥0.7 with A/B. Original C wins exact ties. No target annotations choose a window, and its CLIP score never substitutes for the localizer's frozen policy score.

A seed417manifest selected128distinct fresh official-TRAIN source groups before inference, excluding all previously planned/failed/review sources and officialvalidation. The unchanged-method replication used seed420and128further disjoint sources. Shared method hashes and execution-function ASTs were checked against the archived pilot. Each collection had a fixed1800s,CPU 2/3GB,2GBmedia cap and an outcome-blind eight-case timing gate. Source bootstrap10000replicates used seeds418/421; exact paired testing was prospectively secondary only for replication. A gate required at least3percentagepoints net IoU.5coverage gain,90%completion, no more than1point IoU.7loss and10%addedlocal processing. Failures remain in the planned denominator. No final or human outcomes were reopened. The initial baseline/policy collection used four PyTorchthreads; the frozen localizer comparison and new candidate studies used two predictionthreads. Comparisons are paired within each run.

## 4. Results

### 4.1 Baseline and compute feasibility

All 30 baseline queries completed. First-candidate threshold recall was 14/30 (46.7%), raw-ranked top-three candidate coverage was 19/30 (63.3%), and mean first-candidate IoU was 0.454. Across all ten retained candidates, coverage was 23/30. Thus five top-three cases and nine all-candidate cases had an annotation-defined match outside first place; this does not demonstrate that a useful clarification question exists for them.

Baseline inference including feature loading/extraction took 44.96 seconds, of which feature extraction took 34.63 seconds. Installation and downloads are excluded. These are local pilot measurements, not a throughput or memory benchmark. Evidence: `reports/baseline_validation.json`, `reports/baseline-summary.md`, and `reports/baseline_diagnostics.json`.

### 4.2 Localizer adaptation

The adaptation completed 80 optimizer updates. Development first-candidate recall changed from 6/8 to 8/8, and mean IoU from 0.699 to 0.785; epoch five was selected. Training with per-epoch development evaluation took 1.48 seconds using cached features, with model loading and cached-feature preparation measured separately at 2.90 seconds. The 24 videos occupy 289.7 MB. Checkpoint reload and a standalone prediction were verified. Loss was non-monotonic. The small, selected and potentially pretrained-on development set precludes a generalization claim. Evidence: `reports/cpu-adaptation-v1/`.

### 4.2.1 Frozen localizer comparison (October 10)

The original and already selected adapted checkpoints were frozen before a new 30-source official-validation sample was evaluated. Seed 410 selected one query per source, excluding all official-training sources, the previous validation sample, adaptation train/development sources, and the original demo. Both models used identical media, queries, frozen CLIP features, and preprocessing. No training or checkpoint selection occurred during this comparison.

| Metric | Original | Fine-tuned |
| --- | ---: | ---: |
| First-choice matches, IoU ≥ 0.5 | 16/30 | 17/30 |
| First-three candidate coverage | 19/30 | 21/30 |
| Mean first-candidate IoU | 0.502748 | 0.499165 |

All 30 pairs completed without failures. One miss became a match and no match became a miss; average overlap nevertheless declined slightly. The recall difference was +3.33 percentage points (paired bootstrap 95% percentile interval 0 to +10 points; exact two-sided McNemar p = 1.0). The mean-IoU difference was −0.003583 (interval −0.026988 to +0.013500). These small, mixed changes do not establish reliable superiority. The sources were fresh to this project's evaluation, but the broader validation split informed upstream checkpoint selection, so this is not an independent untouched test set.

The capped local CPU evaluation took 149.38 seconds, with peak sampled worker-tree RSS 1.713 GB. No resource limit was hit. Checkpoints were unchanged; independent auditing reproduced the metrics and verified annotations, source exclusions, and media hashes. Evidence: [full results and resource accounting](../reports/localizer-comparison-v1/summary.md), [fixed protocol](localizer-comparison-plan.md), and `reports/localizer-comparison-v1/verification.json`.

### 4.3 Human feedback

The initial drafted review was incomplete and affected by task misunderstanding. In the retry, four single-target cases produced internally coherent ask/grounded/helpful judgments; the child example favored answering directly. The all-beach-views example remained unresolved because a question was judged useful even though all matching views were requested. The original judgments were preserved rather than converted into definitive training labels.

All six fresh-pilot first candidates already met the reference threshold, and the participant marked every goal clear and every first result matching. Four final selections retained A and two were uncertain; no B/C was selected.

| Replayed policy | Questions | Reference matches | Unresolved final outcomes |
| --- | ---: | ---: | ---: |
| Direct | 0 | 6 | 0 |
| Always ask | 6 | 4 | 2 |
| Fixed gap | 1 | 5 | 1 |

Unresolved outcomes are not incorrect intervals. This descriptive replay provides no causal evidence that asking harms performance. There was no observed improvement, and the sample supplied no threshold-level repair opportunities. Evidence: `reports/fresh-retrieval-v1/human-review-2026-09-22.md` and `human-comparison-a0d3ccbf82ca.json`.

### 4.4 Automatic policy experiment

Collection completed **249/250 selected queries**: 199 training and all 50 development cases. One training download timed out and was retained as a failure without replacement or retry. Complete structural checks verified source grouping/exclusions, original annotations, fixed candidate construction, prediction-only features, checkpoint consistency, and all 249 media hashes. The nine-case training-frame inspection remained a limited reference-exposed plausibility check.

| Partition | First result correct | Repairable by an offered choice | No offered threshold match |
| --- | ---: | ---: | ---: |
| Training | 178 | 12 | 9 |
| Development | 47 | 0 | 3 |

The nine-parameter logistic model completed 1,000 steps. Weighted regularized training loss decreased from 0.6931 to 0.3806. Fitting, threshold selection, and model save/reload took **0.0195 seconds** after candidates were cached. Collection took **23.38 active minutes** and conservatively accounted for **2.875 GB** of downloaded payload. None of the 249 feature extractions was a cache hit. Collection timing includes loading, downloads, encoding, inference, timeout, and progress writes, but excludes pauses between runs and sample inspection. Peak memory was not measured.

| Policy | Development matches | Questions | Rescued misses | Utility |
| --- | ---: | ---: | ---: | ---: |
| Direct answer | 47/50 | 0 | 0 | 0.940 |
| Always ask | 47/50 | 50 | 0 | 0.890 |
| Fixed gap 0.08 | 47/50 | 27 | 0 | 0.913 |
| Development-tuned gap | 47/50 | 0 | 0 | 0.940 |
| Learned logistic policy | 47/50 | 0 | 0 | 0.940 |

**The development partition contains zero repairable cases. Threshold selection therefore favors never asking (learned threshold 1.01, tuned gap 0). The learned decision ties direct answer and provides no evidence of learned rescue ability. The coefficients were fitted, but the selected operating point disables questions for every input. The first split and outcome are retained; no replacement split or threshold was substituted to manufacture gains.** Its apparent advantage over always asking comes entirely from avoiding questions in a set where no question can improve reference recall.

The saved model reproduced development scores after reload. The standalone `decide-policy` command reproduced one recorded decision with only candidate intervals/scores, duration, and checkpoint identity supplied; no reference interval was supplied. A separate reproduction command reconstructed the model with an identical SHA-256 from the retained training data and selected threshold, without new video downloads or retuning. These are execution checks, not additional evaluations.

Evidence: `reports/policy-oracle-v1/manifest.json`, `dataset.json`, `audit.json`, `inspection-notes.json`, `results.json`, `environment.json`, `inference-verification.json`, and `summary.md`. All **42 Python regression tests passed** at that historical checkpoint. No UI behavior changed in this stage.

### 4.5 Frozen policy follow-up

The fixed follow-up completed all **150 development and 100 evaluation queries** without failures. Development contained 132 first-correct, 11 repairable, and seven unrepairable cases, passing the preregistered coverage and binary-category gates. With the original policy coefficients and scaler unchanged, development selected learned-score threshold **0.75** and gap threshold **0.02**. The thresholds were saved before any evaluation inference; neither was changed after seeing evaluation outcomes.

Evaluation contained 83 first-correct, 13 repairable, and four unrepairable cases, meeting the minimum support criterion. The table reports ideal-answer simulation on the same fixed candidates:

| Frozen policy | Evaluation matches | Questions | Rescued misses | Utility |
| --- | ---: | ---: | ---: | ---: |
| Direct answer | 83/100 | 0 | 0 | 0.8300 |
| Always ask | 96/100 | 100 | 13 | 0.9100 |
| Fixed gap 0.08 | 96/100 | 45 | 13 | 0.9375 |
| Development-tuned gap 0.02 | 95/100 | 34 | 12 | 0.9330 |
| Original learned threshold 1.01 | 83/100 | 0 | 0 | 0.8300 |
| Learned threshold 0.75 | 93/100 | 26 | 10 | 0.9170 |

The learned policy recovered 10 of 13 repairable misses with 26 questions, improving recall by 10 percentage points relative to direct answer. The paired source-bootstrap 95% percentile interval for that difference was **5–16 percentage points**. Utility improved by 0.087, with interval **0.0375–0.1445**, under the prespecified question cost 0.05 and ideal-answer assumptions. These intervals describe source sampling, not uncertainty in human responses. Because every query completed, completed-query and planned-query denominators coincide.

The fixed gap rule achieved the strongest point-estimate utility, 0.9375 versus 0.9170 for the learned rule. The learned model asked fewer questions but missed three additional rescue opportunities. This does not establish superiority of the learned model over a simpler heuristic. The development-tuned gap also failed to outperform the original fixed threshold on this held-out batch; these outcomes were retained without retuning.

The additional run consumed **2,792,110,954 bytes (2.792 GB)** of media payload and **1,404.12 active seconds (23.40 minutes)** across both partitions, within its fixed 4 GB/45-minute guards. All 250 feature extractions were new. Source identities, original annotations, fixed candidates, recomputed features/labels, and all 250 media hashes passed validation. The implementation completed without abnormal interruptions; known recovery limits are retained separately. All **51 Python checks passed**, including an offline end-to-end run and exact local freeze reconstruction without committing weights. The recorded evaluation reproduced exactly without new downloads, coefficient fitting, or threshold changes; reference-free standalone inference matched a saved asking decision.

Evidence: `reports/policy-followup-v2/manifest.json`, `dev.json`, `freeze-record.json`, `evaluation.json`, `results.json`, `reproduction-verification.json`, `inference-verification.json`, and `summary.md`. The frozen model remains local and ignored. The original no-rescue pilot is unchanged. The follow-up is held out from this project's policy work, not from the upstream localizer's original training, and does not demonstrate actual human clarification benefit.

### 4.6 Phase2 diagnostic and exact-method replication

On399historical development sources, tuned-gap utility0.9299499 slightly exceeded weighted logistic0.9296992 and unweighted0.9293233. Both learned objectives failed their advancement gate; the23repairable events provide sparse support. [Cached nested analysis](../reports/policy-nested-20261015/summary.md).

| Prospective candidate experiment | Completed | Original three hit | CLIP third hit | Gains / losses | Net coverage | Source bootstrap95% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Pilot, seed417 |128/128|122|126|4/0|+3.125pp|+0.781 to+6.250pp|
| Exact-method replication, seed420 |128/128|123|122|1/2|−0.781pp|−3.906 to+1.563pp|

The pilot passed its gate, but only four discordant pairs gave a post-hoc exact two-sided p=.125. BestIoU improved11cases and worsened9, with127third intervals changed. Replication failed: exact paired p=1, bestIoU improved9and worsened7,125third intervals changed, and no net IoU.7change. The method rescued two original-ten-proposal misses in the pilot and none in replication. A/B and direct answers stayed identical in all256cases. All cases completed without download failure; local added processing ratios were0.104%/0.106%, excluding network and model initialization. Supervised runtimes were423.86/427.63s, sampled peaks1.398/1.390GB.

The replication is reported separately; pooling cannot rescue its failed predeclared gate. Retain original candidates and stop this variant without another seed or threshold change. A cheap heuristic can change many third intervals while rarely changing operational coverage, and can remove a useful original alternative. High baseline coverage and possible upstream TRAIN exposure limit headroom and generalization. These results do not measure answerability, switching harm, participant effort or actual human benefit. [Pilot](../reports/clip-fallback-20261015/summary.md) · [Replication](../reports/clip-fallback-replication-20261015/summary.md) · [Fixed replication plan](clip-candidate-fallback-replication-plan.md).

### 4.7 Intended-occurrence study: support, cheap controls and matched learning

A new prospective question separates intended-occurrence disambiguation from the earlier all-reference retrieval task: can a coarse earlier/later/overlap correction distinguish two preselected annotated moments for the same video and query? A fixed 400-source metadata plan excludes 1,281 earlier planned source groups and allocates 200 sources to training, 80 to development and 120 to reserved confirmation before pair eligibility. Annotation-eligible counts are 145, 52 and 91 respectively. These are metadata counts, not measured informative-feedback support; annotations do not establish that a person perceives two distinct intended events.

The fixed first four eligible training and four development sources completed an eight-source resource pilot in 40.91 supervised worker seconds, with peak sampled process-tree memory of 1.645 GB and 84.55 MB media payload. Full charged family time was 105.912 seconds under a 600-second cap, including setup/QA and cached verification. Weights and the environment were already local. No quality scoring, fitting or confirmation processing occurred, so these measurements establish preliminary local processing feasibility only.

The completed October 23 audit retained the original 400-source denominator and source/query/intent choices. All 197 permitted original predictions and 264 paired crop episodes completed: 132 sources were informative (94 TRAIN, 38 development), 65 gave coincident answers, 83 had no separated pair, and 120 confirmation sources remained uninspected. Development responses included 25 earlier, 18 later and 33 overlap answers; 22 development sources retained an error under the strongest cheap control. All prespecified support floors passed without redraw. These annotation-conditioned episodes measure intended-occurrence disambiguation, a different endpoint from the earlier all-reference retrieval studies.

| Development control | Hits /76 paired episodes | Success | Mean IoU |
| --- | ---: | ---: | ---: |
| Original ranking |23|30.263%|0.281977|
| Same-answer categorical filtering |48|63.158%|0.587091|
| Frozen crop re-localization and pooling |45|59.211%|0.547512|

The original agent-worker attempt stopped at DNS readiness before activation. A fresh normal-Terminal activation then completed the audit within its immutable 2,400-second family: 1,528.120 charged seconds, peak sampled process-tree RSS 1.547 GB and 2.243 GB media payload. Original ranking, filtering and crop controls received equal answer availability; targets remained outside method inputs. Source/clip/query identity, crop mapping and prediction/cache provenance were verified. All 379 recorded process identities had ended. [Audit summary](../reports/intent-audit-20261023/summary.md) · [Independent reconstruction](../reports/intent-audit-20261023/independent-review.json).

A separately frozen, Astra-reviewed cached-only comparison then fit an answer-conditioned adapter against a matched answer-zeroed control. Both retained identical shown-window, temporal and query features; only the three answer bits differed. The original localizer stayed frozen. Six fits used paired seeds 551–553, 12 epochs, batch one, 182,596 trainable parameters and 13,536 updates. Raw feedback was primary; filtering was secondary. Each checkpoint was selected independently from epochs 0–12 by development hits, then mean IoU, then earliest epoch. The gate required 20% reduction in remaining errors against the strongest cheap or fitted control, no mean-IoU decline, no negative paired-seed comparison and at least five percentage points of raw truthful-versus-swapped answer benefit.

The primary obtained **70/228 seed-episode hits (30.702%, mean IoU 0.275333)** against **144/228 (63.158%, mean IoU 0.587091)** for categorical filtering, which remained strongest. These are the same 76 development episodes across three seeds, not 228 independent cases. The attainable target was 70.526% (at least 161 hits). All four conditions failed; paired differences against each seed's stronger anchor variant were −24, −25 and −25 hits. Swapping answers retained 70 hits, with slightly different mean IoU (0.275337); equal hit counts alone do not establish complete answer insensitivity. Secondary filtered feedback tied the cheap filter and cannot rescue the failed primary.

The conditional 10,000-resample source bootstrap (seed 557, 38 source clusters, no refitting of checkpoint selection) gave feedback-minus-control 95% intervals of −41.23 to −23.68 percentage points for success and −0.3763 to −0.2478 for mean IoU. Seven of 69 initially correct seed-episode trials were harmed (23 distinct initially correct episodes). Raw feedback selected epochs 2/0/0; every raw anchor and filtered selection chose epoch zero despite all six fits completing 12 epochs with decreasing training losses. Optimization completed, but development generalization did not improve.

The learning worker used 107.371 seconds and peak sampled RSS 415.826 MB; full charge was 452.371/1,800 seconds including 300 setup/QA and 45 reporting seconds. Source/input/output/checkpoint bindings, 78 epoch artifacts, initialization/order receipts, selected-checkpoint reloads, gate arithmetic and clean cleanup passed cached checks and independent Astra reconstruction. Process E2E covered target/identity/confirmation refusals and exact gate boundaries before execution. No confirmation or participant processing occurred. This recipe stops without extra epochs, seeds, grid, pool enlargement or outcome substitution. [Prospective learning protocol](intent-learning-execution-20261023.md) · [Learning summary](../reports/intent-learning-20261023/summary.md) · [Independent review](../reports/intent-learning-20261023/independent-review.json).

### 4.8 TRAIN-only answer-conditioned capacity diagnosis

A separate prospective probe used the first four informative TRAIN sources in original pool order, both unchanged intents, seed 641 and 200 fixed epochs, with truthful-answer and answer-zeroed arms. All 3,200 updates completed with matched initialization/order and unchanged original base. Final epoch 200 was the sole endpoint; no development/confirmation inference or checkpoint selection occurred.

Feedback fully resolved 1/4 source pairs, compared with 0/4 for the anchor. Truthful TRAIN hits were 5/8 (mean IoU 0.606336), swapped hits 3/8; anchor hits were 4/8 (mean IoU 0.495523) and exactly answer-invariant. Swaps reproduced the other member's truthful prediction. Nonzero answer-column gradients and one fully resolved separated pair establish partial answer-conditioned capacity on training examples; the model did not memorize all four pairs. The anchor achieved lower final aggregate training loss despite resolving no pair, showing why loss reduction alone does not establish answer-conditioned top-one behavior. This does not demonstrate generalization or reverse the failed development result. Worker 24.513seconds/peak 391.873MB, full 234.513/600seconds charged; clean cleanup and cached verification passed. [Diagnostic summary](../reports/intent-diagnostic-20261023/summary.md) · [Frozen protocol](intent-train-diagnostic-20261023.md).

## 5. Discussion and Limitations

**What is feasible.** Short-video localization, cached-feature CPU adaptation, and an exportable human review workflow operate locally. Automatic labeling, compact policy fitting, and saved-policy inference also operate locally. The first development partition offered no rescue opportunities. The preregistered follow-up supplied them and demonstrated an ideal-answer gain over direct answering on separate policy-evaluation sources. A fixed gap heuristic nevertheless achieved higher prespecified utility than the learned policy. Usefulness to a person remains an empirical question.

**Selection and prior exposure.** The baseline uses official validation already involved in released-checkpoint selection. The adaptation, fresh review, and policy data come from the original training split. Source separation within this project cannot remove exposure in upstream pretraining. Development-based epoch and threshold selection further limits claims.

**Oracle assumptions.** IoU against annotations measures temporal agreement. It does not fully capture semantic satisfaction, user intent, question comprehensibility, or whether an alternative is distinguishable from a short preview. An ideal-answer simulator cannot represent the uncertainty observed in the human pilot. A learned oracle-opportunity policy should not be described as learning natural-language ambiguity.

**Human evidence.** Reviews involve a single project participant, prompted tasks, repeated or reference-exposed material in earlier rounds, and no randomized policy assignment. The fresh pilot was primed by aggregate results and contained no first-result failures. It establishes workflow usability only in a limited sense. Broader user claims require a separately designed study and applicable course requirements.

**Compute and reproduction.** Timing uses a single local CPU environment; installation, cache state, and download boundaries differ across stages and are stated explicitly. Peak memory was measured for the October 10 localizer comparison; earlier stages and broad hardware portability have not been measured. Video availability and community-mirror provenance may affect reproduction. A later normal-Terminal verification installed the three main dependency locks in isolated Python 3.12 environments, with 122/41/28 exact pins, dependency consistency and import-origin checks. Six additional copied-source acceptance commands passed, including 62 video regressions, 17 preflight cases, YOLO config/plot/cached-AP tests and synthetic time-series preparation. No real-model or original-data processing occurred in these setup checks; full scientific retraining and optional environments remain unverified. [Fresh environment receipt](../reports/fresh-main-environments-20261023/summary.md).

**Remaining work.** The localizer comparison and later matched intended-occurrence study retain mixed and negative results rather than retuning them away. The model-focused project can report these outcomes without treating human review as mandatory. The prepared three-practice/eighteen-study human comparison remains an optional separate route for actual-human-benefit claims; no v3 export has been supplied. Existing materials and any browser progress are preserved. A six-page double-column paper, three-minute narration/storyboard and reproduction notes are prepared for review. Actual presentation rehearsal/recording, final authorship, publication and submission remain human actions.

## 6. Conclusion

A modest-compute pipeline can combine temporal localization with selective retrieved choices. The first automatic policy pilot had no repairable development cases. A later frozen-model comparison improved ideal-answer matches from 83/100 to 93/100 with 26 questions, but a fixed gap rule reached 96/100 with 45 questions and higher prespecified utility. The small localizer adaptation added one first-choice match on 30 project-validation sources while slightly reducing mean overlap. These results support local feasibility and conditional simulator gains over direct answering; they do not establish learned-policy superiority or actual human benefit.

Later controls reinforced that limitation. The positive extra-candidate pilot failed unchanged-method replication. Semantic reranking produced 346 hits against the original 357 on 399 reused development sources. Learned feedback reached 90% against 90.333% for ordinary adaptation plus filtering. That feedback study also lacked directional development corrections and had an unattainable advancement gate under its unsure bypass, limiting what its failure can establish. These branches remain negative rather than being retuned after their outcomes. [Reranker result](../reports/reranker-nested-20261019/summary.md) · [Feedback interpretation](../reports/feedback-study-20261019/interpretation.md).

The intended-occurrence audit established informative support and remaining cheap-control errors. A subsequent matched learned-feedback comparison nevertheless reached only 30.7% against 63.2% for filtering and failed every advancement condition, including answer-swap benefit. This limits the particular frozen adapter/training recipe; it does not establish a performance ceiling or rule out all feedback methods. Confirmation stays closed. Source-disjoint project partitions do not remove possible upstream localizer exposure, and actual human-benefit claims require separate real-user evidence.

The subsequent October 26 mechanism study obtained valid numerical fitting certificates but failed its locked internal comparison: primary3/48hits versus crop30/48, with34required. Both precisions agree; the narrow3–0answer-swap diagnostic passed, while accuracy and mean-IoU advancement failed. This frozen family stops, and the24-source internal assessment is closed to retuning. These previously coverage-audited TRAIN annotations are not pristine confirmation; no measured training–holdout accuracy gap or overfitting claim is made. [Completed assessment](../reports/intent-internal-assessment-20261026/summary.md).

A materially different [question-value audit](../reports/question-value-train-audit-20261026/summary.md) examines the decision to ask under imperfect hypothetical replies. The same temporal action set is used before and after asking, separating no-question reranking from clarification gains. Constructed examples show that identity uncertainty and temporal utility need not agree. The full243-setting audit on70reused fitting sources shows useful and harmful asking under different assumptions, with42/140targets outside candidate support. It provides conditional diagnostics, not a new held-out/human result, calibrated intent probabilities or a generic value-of-information novelty claim. All closed assessments remain closed.

## References

1. Lei, J., Berg, T. L., and Bansal, M. (2021). *QVHighlights: Detecting Moments and Highlights in Videos via Natural Language Queries*. Advances in Neural Information Processing Systems 34. [Paper](https://proceedings.neurips.cc/paper_files/paper/2021/hash/62e0973455fd26eb03e91d5741a4a3bb-Abstract.html).
2. Radford, A., Kim, J. W., Hallacy, C., Ramesh, A., Goh, G., Agarwal, S., Sastry, G., Askell, A., Mishkin, P., Clark, J., Krueger, G., and Sutskever, I. (2021). *Learning Transferable Visual Models From Natural Language Supervision*. Proceedings of ICML, PMLR 139, 8748–8763. [Paper](https://proceedings.mlr.press/v139/radford21a.html).
3. Aliannejadi, M., Zamani, H., Crestani, F., and Croft, W. B. (2019). *Asking Clarifying Questions in Open-Domain Information-Seeking Conversations*. Proceedings of SIGIR, 475–484. [Paper](https://doi.org/10.1145/3331184.3331265).
4. Mass, Y., Cohen, D., Yehudai, A., and Konopnicki, D. (2022). *Conversational Search with Mixed-Initiative – Asking Good Clarification Questions backed-up by Passage Retrieval*. Proceedings of DialDoc, 65–71. [Paper](https://aclanthology.org/2022.dialdoc-1.7/).

5. Ma, Z., and Ngo, C.-W. (2022). *Interactive Video Corpus Moment Retrieval using Reinforcement Learning*. Proceedings of ACM Multimedia, 296–306. [Author preprint, posted 2023](https://arxiv.org/abs/2302.09522); [publication DOI](https://doi.org/10.1145/3503161.3548277).
6. Mishra, A., Niinuma, K., and Gupta, A. (2026). *FuzzySeek: Multimodal Refinement of Imprecise Video Queries for Moment Retrieval*. Proceedings of IUI, 1658–1674. [Paper](https://doi.org/10.1145/3742413.3789095).
7. Dong, J., Peng, X., Liu, D., Qu, X., Yang, X., Bao, C., and Wang, M. (2024). *Temporal Sentence Grounding with Relevance Feedback in Videos*. Advances in Neural Information Processing Systems 37. [Paper](https://proceedings.neurips.cc/paper_files/paper/2024/hash/4b96695d9885f038110b8b16ef50e882-Abstract-Conference.html).

## Appendix: Evidence and maintenance

The primary experiment index is `docs/research-log.md`. Every completed run should record its question, source groups, fixed settings, raw artifact paths, checks, result, and limitations. Update this report when a result changes the interpretation, while preserving earlier run files. Do not overwrite a historical result with a later trial or merge synthetic answers into human evidence.


## October19 exploratory feedback extension

A new frozen299training/100development source split of399historical caches compared feedback adaptation with matched ordinary adaptation, original proposals, categorical filtering and crop re-localization. Sixpaired12epoch fits (three seeds/family),17352updates,134.7seconds/471MBsampledpeakCPU 2 completed. Learned feedback mean90%firsthits/mIoU.792327 versus original88%/.782153 and strongest ordinary+filter90.33%/.788679; preset≥3pp/noIoUdrop/pairedseed gatefailed. Stop this recipe and retain the original baseline. Nine selected trainable-state checkpoints and all histories retained.

All100development sources are reused exploratory material; checkpoint/comparator selection uses development and upstream exposure remains possible. No fresh confirmation or human outcome is claimed. Clean responses were71overlap/29unsure, zeroearlier/later, so useful directional correction was not tested. More informative feedback is a research question, not a measured result. [Full results, runtime and limits](../reports/feedback-study-20261019/summary.md).


Astra cached audit reproduced this comparison and identified a protocol headroom problem:8original misses were frozen by unsure bypass, giving a92%ceiling versus93.333%required. Preserve the failed gate, but do not generalize it against feedback models; raw ordinary adaptation still outperformed learned feedback. Training had substantial earlier/later episodes, while clean development had none. [Independent interpretation and audit limits](../reports/feedback-study-20261019/interpretation.md) · [Next prospective study prerequisites](feedback-next-research-20261019.md). No additional experiment was activated.

## October25 TRAIN-only proposal-coverage diagnosis

A separately frozen [fixed-candidate audit](../reports/intent-candidate-headroom-20261025/summary.md) retained all94informativeTRAINsources/188paired episodes from the original400-source plan. Filtering reached110/188hits; a target-using oracle over the originaltenproposals reached129/188, or127/188under strict answer compatibility. Of78filtererrors,59have no correct originalproposal, so ranking alone cannot repair most observedTRAINerrors. These are privileged training diagnostics, not learned or held-out performance. NineteenprocessE2E and62requiredregressions passed; an independent implementation reconstructed all752episode-method selections/IoUs and resource/provenance closure. No new model was fitted and no development/confirmation outcomes were scored. This motivates reviewing a different response-conditioned interval-generation/refinement mechanism while retaining the failed adapter result. The dated six-page October23 paper remains the earlier evidence snapshot.

## October25 direct answer-conditioned span formulation

The [new span study](../reports/intent-span-study-20261025/summary.md) expanded a fixed target-free two-second intervalbank, giving privilegedoraclecoverage188/188TRAINtargets and94/94pairs. This is exhaustive candidate support, not predictive accuracy. A separately frozen32unitdirectresponseMLP with49,764parameters andlistwisepairedtraining solved3/4oftheoriginalfourTRAINpairs (7/8targets,meanIoU0.758144),versus0/4forthematchedanswer-zeroedcontrol(3/8,0.298422). The declared4/4capacitygate failed; no extraepochs,developmentcomparisonorconfirmationfollowed. SixteenprocessE2E and62regressionspassed; independentall-bank/14snapshot/224intervalreconstructionandprocessclosurepassed. Broader learning/generalizationremainsunfinished;historicalpapersandfailedadapterevidenceareunchanged.

## October 25 objective and representation diagnosis

The [no-update checkpoint audit](../reports/intent-loss-diagnostic-20261025/summary.md) exactly reproduced all 16 final arm-episode predictions. The remaining failed case assigns only 48.1% probability to acceptable candidates, with cross-entropy excess 0.8315 and exact-target rank 16. The mathematical high-positive-mass/wrong-argmax counterexample therefore does not establish this failure's cause.

A separate [frozen-hidden linear readout optimization](../reports/intent-readout-probe-20261025/summary.md) found a verified 8/8-target, 4/4-pair TRAIN witness. All 20,646 inequalities pass independent float64/float32 checks. The hidden representation can support complete separation on these examples, while optimization versus objective remains unresolved. The original 3/4 gate stays failed. SciPy's ignored parallel-mode option is a disclosed execution deviation; a new native bridge was fixed and synthetically verified without a real rerun. No development or confirmation assessment followed. The subsequent original-objective convex probe and larger numerical checkpoint are documented below; this earlier witness remains separate evidence.


## October 25 original-objective fit and internal numerical checkpoint

A [separate convex fit of the original uniform-positive objective](../reports/intent-convex-objective-20261025/summary.md), on the unchanged four-source frozen representation, obtained 8/8 hits and 4/4 complete pairs in both precisions. Its numerical objective-gap upper bound was 0.000259974, below 0.001. This supports fitting capacity and an optimization explanation on those examples; it does not prove a unique optimal argmax or held-out benefit. The earlier fixed-epoch 3/4 gate remains failed.

The [70/24 internal TRAIN study](../reports/intent-internal-study-20261025/summary.md) preserved all 94 sources and used a deterministic source hash split with the four representation-training sources forced into fitting. It froze the hidden representation and fit primary (96 coefficients), common answer-blind (32), and geometry/proposal (60) readouts with the same original objective and ±1000 bounds. The blind control inherits answer-aware representation training, while geometry includes query-conditioned proposals; neither is a parameter-matched causal ablation.

Primary and blind reached their fixed 2000-iteration limits without adequate numerical certificates (gap upper bounds 0.475535 and 0.142864); geometry certified at 0.000081151. An upper bound above the threshold does not prove actual suboptimality exceeds it. Execution ended `optimization_incomplete`, before any holdout prediction lock, label release or scoring. Generalization remains unassessed. The internal holdout previously contributed to aggregate coverage audits and is not pristine confirmation; the exposed development and reserved confirmation cohorts remain excluded. Clean closure recorded 102.178 worker seconds, sampled peak 1.195 GB and 522.178/1800 charged seconds.

The separately reviewed [October 26 numerical continuation](intent-internal-newton-20261026.md) prepares a deterministic box-constrained exact-Hessian solver using the two fitting endpoints, with geometry reused. It preserves objective, features, bounds, source split and certificate criterion. Its runner cannot score holdout outcomes even if fitting certifies. The [October 26 paper source](paper/selective-clarification-20261026-mechanism.tex) integrates completed evidence; earlier dated sources and papers remain preserved.


## October 26 numerical continuation

The [separately frozen constrained Newton stage](../reports/intent-newton-20261026/summary.md) certified both fixed readouts: primary gap upper bound 0.000381033 after five accepted steps; answer-blind 0.000056951 after two. Geometry was reused unchanged and recertified at 0.000081151. The objective, features, positive sets, equal 140-episode weighting, ±1000 coefficient box and source split stayed fixed. Clean closure recorded 70.051 worker seconds, 830.620 MB sampled peak and 490.051/1200 charged seconds. No holdout prediction or label release occurred.

This resolved a conservative certification obstacle rather than demonstrated substantial underoptimization: objective changes were approximately 0.000359/0.00000722. The new certified lower bounds also retrospectively bound the old points' actual objective gaps by 0.000739755/0.000064172. Their failed prespecified gradient certificates and original outcome remain preserved; assessment must use the unique fixed Newton endpoints rather than select old/new coefficients. These constrained fitting certificates establish neither a unique optimal argmax nor generalization.

Astra approved a [separate locked internal assessment](intent-internal-assessment-20261026.md) conditionally on complete synthetic QA and source/input freezing. All predictions must lock before a model-free worker can receive the 48 internal labels. No new fitting is justified or needed for that stage.


## October 26 completed locked internal assessment

The [single no-fit assessment](../reports/intent-internal-assessment-20261026/summary.md) completed validly after all predictions, models, source/query identities and compact inputs locked. A separate model-free worker then received the48internal labels. Primary3/48hits(meanIoU0.073656), original18, filter28, crop30(0.514737), properCLIP12, blind0 and geometry24 were identical across both numerical precisions. Primary swapped replies gave0hits. Crop was strongest under the hit-first comparator rule;34primaryhits were required. All response categories and16remaining-error sources passed support/headroom. Accuracy and IoU failed; the3-hit swap condition passed.

Primary harmed all18originallycorrect episodes and29crop-correct episodes. The descriptive source-paired interval for primary-minus-crop success was[−70.83,−41.67]percentage points, conditional on the comparator and selected models. The24sources, previouslyused in aggregatecoverageaudits, are the uncertainty clusters. The140fittingepisodes' argmaxaccuracy was not measured, so the supported conclusion is poor internal-assessment performance of this family rather than established overfitting or a training–holdout accuracy gap.

Fourteen synthetic process checks and62regressions passed before sourcefreeze. Astra independently reconstructed768cachedintervalevaluations, all gates/harms/bootstrap intervals, bindings and lock-before-exposure. Actual prediction used384readoutscoreevaluations, zero fits/hidden/encoderforwards. Prediction/scoring workers used0.678seconds combined; charged300.678/600seconds. Allthreeidentities ended, ledgeridle, activationconsumed, permanentexposureclaim retained. No additional fitting, retuning, comparator substitution, pool enlargement or confirmation follows.

The [six-page current paper](../output/pdf/selective-clarification-review-20261026-internal.pdf), [six recording slides](../output/pdf/clarification-presentation-20261026.pdf) and [352-word narration](presentation-script.md) reconcile the evidence. Historical papers/protocols/narration remain preserved. Human authorship review, timed rehearsal and recording remain.

## October26 temporal question-value direction

The [reviewed design](question-value-direction-20261026.md) introduces a target-free finite-hypothesis decision core with IoU≥0.5utility, identical pre/post-question candidate actions, noisy categorical replies, unsure, explicit zero-evidence refusal and question cost. Rho is informativeness; conditional categorical accuracy is `(1+2rho)/3`. The [synthetic report](../reports/question-value-synthetic-20261026/summary.md) covers eight constructed cases and nine independently enumerated rational-oracle fixtures. Core9/simulator5process checks and copied-source standard-library reproduction passed. Generic cost-aware value-of-information planning is established prior work, linked in the design; no novelty claim is made for that machinery.

The separately frozen [70-source TRAIN audit](../reports/question-value-train-audit-20261026/summary.md) preserved the400-source screening history and all140fitting intents, with no closed24-source, development, confirmation or participant inputs. Original rank one hits42/140, common no-question temporal reranking47/140, and privileged fixed-candidate coverage98/140. The5-hit reranking gain is not a clarification effect. Every one of243assumed/actual-channel/cost settings and all four triggers is retained. Channel-matched assumptions can yield positive aggregate utility while harming some source pairs; mismatches can reverse benefits. Actual target weights remain uncalibrated and42targets are uncovered, so even channel matching does not make the complete hypothesis model correct.

All1,890plans locked before separate scoring; actual pre-lock label-open attempts were refused. Full972aggregate/136,080episode-policy row reconstruction,10audit process checks and62required regressions passed. Planning/scoring used1.791worker seconds combined,53.641MBsampled peak and181.791/300charged seconds. All3owned identities ended cleanly; activation remains consumed. The full-grid figure and compressed episode table are retained. This is exact hypothetical-channel expectation on enriched reused TRAIN cases, not observed-user behavior, generalization or SOTA evidence. Dated papers/slides remain unchanged snapshots of the completed negative learned-model study; this working report records the additional diagnostic direction.

Independent arithmetic found that temporal and identity triggers differ in only17/1,890source/configuration decisions, across6/70sources, all additional identity-triggered asks. Across243cells, temporal utility is higher in65, equal in174and lower in4. Grid counts are not a probability distribution or an operating-point selection. The strongest supported new result concerns sensitivity to assumptions and candidate support, not a large practical advantage for temporal over identity information value.

## October26 interactive studio engineering

The user's résumé objective prompted an end-to-end [local studio](video-studio.md) with prediction-only session transitions, one reply, an explicit rerank/recovery heuristic, bounded owned workers and replay. A separate [operational smoke](../reports/video-studio-20261026/summary.md) used only generated12secondmedia, one prospectively fixed query and scriptedoverlap reply, with the released pretrained components unchanged. Initial retrieval and a physically re-encoded[4,12]crop completed in12.835735worker seconds with1.308GBsampledpeak, both feature accesses cold. The selected interval changed; no target annotation, quality metric, human response or improvement claim followed.

All62regressions and33grouped process checks passed. Independent review checked source/assets, caches, claims, requests, ledger, replay and all9recorded process identities. The stage is idle/consumed at312.835735/600chargedseconds. Portable standard-library replay and isolated copied-controller checks passed. The [normal-Terminal browser run](../reports/studio-browser-fix-20261026/summary.md) passed five actual TCP/browser checks, including playback and phone layouts. Its subsequent replay failed because the harness reserialized typed numbers; raw-response preservation is fixed and offline replay verified, with the original failed wrapper retained. The working report records engineering progress separately from scientific results. Dated papers/slides, failed recipes and every closed evaluation remain preserved; the later fixed natural illustration and routing comparison supply representative operational and quality/cost evidence; author review and recording remain.


## October26 fixed natural-video operational illustration

The [prospectively fixed first fitting source](video-studio-natural-20261026.md) completed the current studio path on150seconds of already-local natural video, with one scriptedlater reply and no targets or quality scoring. [Four-policy report](../reports/video-studio-natural-20261026/summary.md): original90.438–122.330s; filter/conditional128.699–138.594s; always-search130.664–138.802s after one physical[122,150]crop. This records selections, not accuracy. Conditional recovery avoided the crop because a compatible original existed; compatible-but-wrong risk remains unassessed on this example.

Actual shared execution cost24.833257worker seconds, sampledpeak1,207,451,648bytes, two cold feature accesses and two localizer forwards. The600secondledger closed idle/consumed at324.833257chargedseconds; archived verification checked58workspace+4outer sources,3assets and12ended process identities. Four traces replay in a standard-library-only environment. No natural-video browser capture or independent per-policy latency is claimed.

A separate [routing-benchmark design](studio-routing-benchmark-design-20261026.md) freezes exactly the existing70fitting sources/140intents to evaluate the new physical-crop backend and conditional routing, with newly simulated replies relative to locked current predictions. Fit-only provenance, media preparation and the current backend comparison are now complete; [verified result](../reports/studio-routing-20261027/summary.md). This is a distinct reused-TRAIN engineering question, not a reopening of the stopped readout family or a future held-out/human-benefit result.

## October 26 routing media preparation

Target-free metadata checks found 29 conforming originals, 38 video-stream overruns shorter than one original frame period and three short clips whose declared endpoints follow the existing two-second ceiling convention. The unchanged backend would refuse 41 files. The [reviewed preparation protocol](studio-media-canonicalization-20261026.md) preserves all originals and all 70 sources/140 targets, applying one explicit CFR30 H.264 trim/pad recipe to affected clips. This changes preprocessing for all compared policies equally; it is neither lossless repair nor recovered visual evidence.

The canonicalizer now passes 11 generated-media process groups, including exact B-frame presentation timing, a known visual transition without time stretching, immutable provenance, full failure dispositions and owned-process cleanup. [Resumed preparation evidence](../reports/studio-routing-preparation-20261026/resumed-summary.md). Its production family completed all70outputs at1,281.592/1,800chargedseconds and95.011MBsampledpeak, with132ended process identities and no model/target use. [Actual preparation](../reports/studio-media-20261027/summary.md). The media family is separately capped at 1,800 charged seconds and does not enlarge the later 7,200-second benchmark. [Reproduction instructions](studio-routing-reproduction.md) distinguish source-only replay, synthetic acceptance and the local assets/current availability needed for real execution.


## October 27 UTC completed routing comparison

The [fixed benchmark](../reports/studio-routing-20261027/summary.md) retained every existing70fitting source and140intents, with new initials locked before privileged reply simulation and shared crops locked before scoring. Original43/140hits (meanIoU0.271771), filter83(0.508247), conditional83(0.510460), always79(0.488058); both-intent pairs0/22/22/21. Logical retrieval counts140/140/141/280 are separate from actual shared70initial+137crop requests.

Compatible originals existed in139episodes. Conditional recovery exactly matched filtering there; its only search replaced an unresolved outcome withIoU0.309886, still below0.5. Zero harms is structural, not learned reliability. The56wrong filtering outputs with nonempty support never trigger this router. Always-search rescued5and harmed9through crop-candidate replacements. Initial-any/compatible-original/crop-any/compatible-crop oracle coverage99/97/95/91 are overlapping target-using diagnostics, not inference inputs or additive totals. No target intersected a synthetic tail; one always-search output did, with no episode exclusion or neutrality claim.

All207feature accesses were cold,209stages clean/unforced,1,065recorded identities ended. Prediction-stage wall2,640.947s; total execution2,786.020s; full charge3,986.020/7,200s; sampledpeak1,580,597,248bytes. Independent arithmetic reproduced560policy selections/IoUs,280source-policy pairs,1,261trace events, all140truthful replies, diagnostics and resource arithmetic. Binary checks/current liveness reuse the bound main verification; [independent scope](../reports/studio-routing-20261027/independent-review.json).

The [portable nine-file snapshot](../reports/studio-routing-20261027/replay/README.txt) replays all560traces under isolated Python with NumPy/SciPy/Torch/TensorFlow absent, using recorded predictions and simulated replies only. It includes no targets, quality metrics, media or models. Astra recommends closing this fixed benchmark and completing the walkthrough and systems/ML synthesis, without automatic further compute, tuning or closed-set reuse. The new six-page paper and six-slide/370-word recording draft are rendered and visually verified; human authorship review, timed delivery and recording remain. Historical papers and protocols stay preserved.


## October 27 generated long-video operation and evidence boundary

The separate bounded300-second path now completed real coarse CLIP encoding and two Moment-DETR window requests on an owned generated video. Full execution23.841598seconds; gross443.841598/900seconds including420reserved QA/report seconds; sampled owned-worker-tree peak1,388,986,368bytes. All four stages ended cleanly/unforced and all26recorded identities ended. The activation is consumed. [Operational result](../reports/long-video-operational-20261027/summary.md), [independent arithmetic/provenance reconstruction](../reports/long-video-operational-20261027/independent-review.json).

The encoder scanned150global frames over300seconds. Mean cosine selected windows[0,150] and[240,300], yielding210seconds of fine localization and a[150,240]fine-localization gap. A scripted later reply changed the recorded interval; no target-overlap quality scoring was performed. Coarse image forwards, text forwards, fine-localizer calls and encoding requests are distinct units, not an additive total-forward count. Generated operational completion does not establish natural-video accuracy, successful event retrieval, generalization or human benefit.

The [offline workbench and portable replay](long-video-replay.md) expose source timing, origins, coverage and work without new inference. Saved global vectors reproduce all150cosines/three means and five coordinator events using isolated standard-library Python. Export/process checks pass. The later [normal-Terminal acceptance](../reports/portfolio-browser-20261027/summary.md) passed5studio and9recorded-view checks in15.440810seconds with0newmodelcalls; all seven screenshots were inspected, both downloaded traces replayed, and all36recorded process identities ended. Current-workspace browser acceptance and the earlier fresh-copy install/API proof are separate. Earlier agent loopback/attachment failures remain preserved. The preceding six-page paper and slides remain dated M0 candidates and do not contain this new result.

The next [conditional natural-video proposal](long-video-natural-study-proposal-20261027.md) evaluates proposal-pool retention atIoU0.5 versus full cost. Under frozen window-first ordering, rank1 always comes from the first selected window, so it cannot measure the complete two-window pool's value. The reviewed design fixes100source identities before screening, no replacements, first300seconds, a30eligible support floor and a mandatory exhaustive-three reference. Actual licensing/access, metadata, cohort support and a separately frozen finite runtime scout remain prerequisites. No new collection or quality/model execution is claimed. Earlier negative results and every closed cohort remain unchanged.
