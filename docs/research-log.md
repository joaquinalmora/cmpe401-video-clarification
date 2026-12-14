# Research log and evidence index

## October20 — fresh-media resource pilot completed

The reviewed fixed4train/4development sample completed8/8 in40.911seconds, one3.075second model initialization,1.645GBsampledpeak and84.547MBpayload. Median per-source4.022seconds, longest7.300seconds; all clips150seconds/75frames. New600second ledger charges100.912seconds including60conservativeQA/setup. Every saved cache/media/prediction identity/hash and owned process exit verified. No target comparisons, quality metrics, learning or confirmation inference. [Resource evidence and limits](../reports/intent-resource-20261020/summary.md).

The real400-source metadata plan and1281source exclusion inventory are frozen and independently reviewed. Metadata-eligible145train/52development/91reserved confirmation is not informative-feedback support. Next is a prospective source-paired cheap-control/headroom audit with the80/30/category/error floors; no fullcohort or training automatically follows this resource result. Execution stops after this report; actual participant/browser state and all historical finals/weather/models remain untouched.

## October20 — intended-occurrence mechanism preparation

The audited feedback comparison remains negative; its clean development feedback had no directional responses and its3ppgate exceeded attainable headroom. Astra selected a different prospective task: identify one precommitted intended window from two annotated moments for the same video/query using one coarse correction. This is conditional annotation-enriched simulated intent, not natural retrieval prevalence or human benefit.

New metadata-only CLI and synthetic E2E fix the400source draw/splits before annotation eligibility, then query/pair before predictions. Two intent episodes share all method inputs except the answer; labels/coordinates are separate. Same-source wrong clip/query predictions and confirmation outcomes are refused. The cached feasibility auditor retains intervals/scores and checks80train/30development, all response categories and10control-error sources; a perfect cheap comparator stops learning. Isolated no-site-packages CLI verification passed. Astra found the source-only prediction identity gap; it was reproduced then fixed and verified before any real preparation.

[Prospective design](intent-study-20261020.md) · [Final synthetic verification](../reports/intent-preparation-20261020/metadata-e2e-final.json) · [Preparation evidence](../reports/intent-preparation-20261020/verification-final.json) · [Astra review](../reports/intent-preparation-20261020/research-review.json). No media/encoder/model run or learned comparison exists for this task yet. A source-only historical exclusion inventory is being checked before any real400source freeze. All older checkpoints, finals, weather and actual participant/browser state remain intact. This preparation does not imply the three projects are SOTA or ready for unreviewed submission.

## October19 — frozen-proposal semantic comparison completed

399distinct historical development sources,104nested ridge fits,eight outer model exports. Original357first hits versussemantic346; geometry344,cosine218. Gate failed (7gains/18losses; meanIoUalso lower). Retain original ranking and stop branch without outcome-driven retuning. Source-paired bootstrap and selection independently reproduced by Astra. Supervised scientific run4.702seconds, sampled564.1MBpeak; all processes ended within original laptop window. Synthetic104-fit E2E/all62checks pass. [Results/receipts](../reports/reranker-nested-20261019/summary.md). Original finals/weather/human materials preserved.


Working record for the CMPE 401 academic report. Main draft: `docs/academic-report.md`. Numbers below are linked to retained experiment artifacts; this is not a substitute for those records.

## September 19–21 — baseline feasibility

- Question: can the released CLIP-only localizer retrieve temporal intervals locally at modest compute?
- Design: fixed 30-query official-validation sample, distinct original sources, seed 401, unchanged released weights.
- Evidence: `reports/baseline_validation.json`, `reports/baseline-summary.md`, `reports/baseline_diagnostics.json`, `reports/diagnostic-review.md`.
- Result: first candidate 14/30 threshold matches, first three coverage 19/30, all ten coverage 23/30; mean first IoU 0.454. CPU inference/feature work 44.96 seconds, excluding downloads/setup.
- Interpretation: local feasibility and ranking headroom, not independent benchmark accuracy or demonstrated clarification benefit. Six frame-based inspections were reference-exposed diagnostics, not human semantic labels.

## September 21 — localizer adaptation

- Question: can a small adaptation run fit and reload on CPU with frozen CLIP features?
- Design: 16 training/8 development sources from official training, all official-validation sources excluded; five epochs, 80 updates; development selects epoch.
- Evidence: `reports/cpu-adaptation-v1/{manifest,config,history,results,inference-verification}.json`; ignored checkpoints under `outputs/cpu-adaptation-v1/`.
- Result: development recall 6/8 to 8/8; mean IoU 0.699 to 0.785. Warm-cache train/development loop 1.48 seconds; loading/preparing cached features 2.90 seconds separately.
- Interpretation: successful training plumbing, with tiny selected development sample and possible original-pretraining exposure. Non-monotonic loss and initial dependency failure are retained in the records.

## September 21 — drafted human review and retry

- Question: are proposed distinctions and review instructions interpretable?
- Design: manually curated candidates; first round 11/12 completed with reported partial misunderstanding. Retry used two practice cases and six reviews on repeated footage.
- Evidence: `reports/human-review-v1-2026-09-21.md`, `reports/human-review-v2-2026-09-21.md`, protocol JSON files, unchanged exports in ignored `outputs/human-reviews/`.
- Result: four coherent single-target retry cases, one clear no-question control, one unresolved all-matches response. No automatic conversion to training labels.
- Interpretation: protocol feedback. Repeated footage, disclosed invented targets, and manual candidates prevent fresh retrieval or causal-effect claims. New footage requested for subsequent review.

## September 21–22 — fresh retrieved-candidate human pilot

- Question: does the real-candidate review workflow operate, and do choices repair first-result errors in this fixed sample?
- Design: six sources, seed 402, excluding earlier sources and all official-validation sources. Frozen released localizer, at most three choices after IoU 0.7 suppression. Generic thumbnail-choice question.
- Evidence: `reports/fresh-retrieval-v1/{manifest,predictions}.json`, `summary.md`, `human-review-2026-09-22.md`, `human-comparison-a0d3ccbf82ca.json`.
- Result: all six top results were reference matches and judged matching. Four retained A, two uncertain, no alternative selected. Descriptive replay direct 0 questions/6 matches; always 6 questions/4 matches/2 unresolved; fixed gap 1 question/5 matches/1 unresolved.
- Interpretation: no observed gain and no repair opportunities. Unresolved is not incorrect. One participant, first-result exposure, and prior disclosure of aggregate 6/6 prevent blinded or causal claims. Reserve all six sources from later fitting/tuning.
- Checkpoint before automatic-policy implementation: `f1f1f62` on `codex/video-pilot`.

## September 22 — automatic policy pilot, protocol fixed and collection started

- Question: can a small model learn an annotation-defined opportunity for an ideal choice to repair localization, using only pre-answer prediction features?
- Fixed before inference: 200 training/50 development original sources, seed 403; exclusion of all prior pilot and official-validation sources. At most three candidates, IoU 0.7 suppression, match IoU 0.5. Released localizer and CLIP frozen.
- Budget: 4 GB downloaded media payload, 45 MB per clip, 45 active minutes checked between cases, 5 GB free disk reserve; CPU only and no paid services. Failure bytes count; failed cases are not replaced.
- Label: positive only if first candidate misses and a retained alternative matches. First-correct and all-candidate-miss cases remain separate negative categories. Ideal answers are simulated, not human responses.
- Fit: eight features, nine-parameter class-weighted logistic model, training-only standardization, 1,000 deterministic full-batch steps, learning rate 0.05, L2 0.01. Development selects threshold by utility with question cost 0.05; compare direct, always, fixed gap, and development-tuned gap. No final-test claim.
- Evidence: `reports/policy-oracle-v1/manifest.json`; resumable collection and budget records under ignored `outputs/policy-oracle-v1/`.
- Checks: six new regression tests first failed before implementation, then all 39 Python tests passed. Tests cover source exclusion, label categories, inference-only features, train-only scaler/reload, oracle outcomes, and bounded download accounting.
- Status: collection started; sampled training audit and class/coverage gates precede fitting. No policy results claimed at this checkpoint.
- Report maintenance: created the classical academic draft with abstract, introduction, related work, methodology, results, discussion/limitations, conclusion, and references. Primary papers checked through authoritative sources. Course rubric and a focused interactive-video literature review remain outstanding.


### Data integrity follow-up during collection

Added a regression test that deliberately changes stored reference intervals, query text, features, checkpoint identity, source exclusions, or duplicates a result. The new audit rejected each mutation; all **40 Python tests passed** after implementation. Fitting now repeats this structural audit rather than relying solely on the manual audit marker. Contact-sheet preparation is reproducible through `scripts/prepare_policy_audit.py` and remains explicitly reference-exposed, training-only inspection.


### Sampled training-frame inspection

Viewed nine training cases: the first three in each oracle category in manifest order. Case-level observations are retained in `reports/policy-oracle-v1/inspection-notes.json`. Food-spread case 6639 provides a plausible scene distinction. Case 7780 has a threshold-valid alternative whose midpoint shows another person; case 2391 uses a broad caption, 21 reference intervals, and a near-threshold candidate (0.4948). Other examples show relevant subject matter despite failing the interval threshold. Preserve these findings and original labels: the experiment learns annotation-defined rescue opportunities, not validated human usefulness. Better preview coverage is a later interaction-design task.

Implementation/report checkpoint saved locally: `5e397d7`.


### Collection interruption and repair

After 109 successful cases, query 5632 timed out inside the raw HTTP stream. This exception bypassed the original requests-level handler and stopped collection. Per-case predictions and the cumulative budget survived. The failed original query was recorded from its traceback and manifest position, without replacement or retry. A conservative extra 1 MiB was charged for the interrupted read, whose returned byte count was unavailable.

Added a failing raw-timeout regression test, then normalized streaming exceptions into the existing failure handler. Reads now reserve their allowance before I/O and refund unused allowance only after success; failures therefore conservatively consume the reserved amount. This changes error handling/accounting only, not model weights, sampling, labels, thresholds, or candidate construction. Collection resumes within the same cumulative budget. Payload figures are conservative upper bounds when interrupted reads occur.


### Saved-policy inference path

Added `decide-policy` to apply the fitted artifact to a saved localizer prediction without requiring target annotations. It checks the feature schema and localizer checkpoint identity, returns a generic candidate-choice question when selected, and skips questions when only one choice exists. A failing regression test established those compatibility requirements before implementation. This does not modify the existing human-review UI or train a descriptive question generator.


### Literature positioning

Added three closer primary sources to the report: Ma and Ngo (ACM Multimedia 2022), Mishra et al. (IUI 2026, FuzzySeek), and Dong et al. (NeurIPS 2024). Their abstracts/method descriptions establish relevant prior interactive-video and grounding work. The project must not claim to invent interactive video clarification. The working research emphasis remains a lightweight cost-aware ask/skip comparison with transparent simulator-to-human limitations; distinct novelty is unverified. Full bibliographic links and scope distinctions are in the report's Section 2.4.


### Course-format alignment

The existing course note already records the rubric and a 4–6-page double-column report, so report length is not an unanswered question. Added `docs/report-plan.md` with the required sections, 20/15/5-point report/video/repository split, a provisional page allocation, and evidence checklist. The long working draft will be condensed for submission. Exact template, citation style, cover/reference counting and participation details remain unspecified; course updates were not freshly checked in Canvas.


## First automatic policy result — September 22

All structural/audit gates passed; **249/250 selected queries completed**, with one failed training download retained. Training categories: 178 first-correct, 12 repairable, 9 unrepairable. Development: 47 first-correct, zero repairable, 3 unrepairable.

The nine-parameter logistic model fitted automatically for 1,000 steps; weighted regularized loss decreased from 0.6931 to 0.3806. Collection used 2,875,030,400 conservatively accounted payload bytes and 1402.91 active seconds. Fitting, selection and save/reload took 0.0195 seconds on CPU. No human labels were used.

All policies achieve 47/50 simulated reference matches. Direct and both tuned policies ask zero questions; always asks 50; fixed gap asks 27. The development partition contains zero repairable cases. Threshold selection therefore favors never asking (learned threshold 1.01, tuned gap 0). The learned decision ties direct answer and provides no evidence of learned rescue ability. The coefficients were fitted, but the selected operating point disables questions for every input. The first split and outcome are retained; no replacement split or threshold was substituted to manufacture gains.

All **42 Python tests passed**. The saved model reloaded with identical scores; standalone inference reproduced a retained development decision without reference annotations. No UI changes or new human answers. See `reports/policy-oracle-v1/summary.md` and its supporting JSON artifacts; the local model is `outputs/policy-oracle-v1/policy.json`.

Keep this as the first feasibility checkpoint. A separately recorded development/final-evaluation design with adequate category support is next; any enriched diagnostic sample must remain separate from ordinary-prevalence evaluation. Additional manual review is not needed to complete this checkpoint. Do not deploy or describe the never-ask operating point as a useful learned clarification system.

The academic report abstract, methods, results, discussion and conclusion now reflect these measurements. The final paper still needs stronger evaluation, condensation to 4–6 double-column pages, and formatting.


### Reproduction check

`scripts/reproduce_policy.py` refitted the same recorded training features, reused the already selected threshold, and reproduced the model SHA-256 exactly: `c42ce8cab4a42e8216e4d1b489aac5860f726d1dfa38ab53ea484ee806a6ceea`. It checked every stored train/development probability without new video downloads and left the original results intact. This provides a recovery path for ignored model files and supports the course requirement for trained models or reproduction instructions. The first model still always skips questions.

## September 25 — preregistered fixed-model follow-up

- Question: does the first fitted score identify oracle rescue opportunities on new source groups after supported development-only threshold selection?
- Before inference: fixed seed 404, 150 development and 100 evaluation sources from official training; exclude all earlier planned policy sources (including the failed download), prior adaptation/review sources, all official-validation sources, and the pizza example. No replacement or sample expansion.
- Manifest SHA-256: `0fd028ef677d78a24e62b08902a8c4fed0888ca58103f4a5a8eb700df5c370f7`. Source: `reports/policy-followup-v2/manifest.json`; fixed protocol: `docs/followup-evaluation-plan.md`.
- Model: original nine-parameter coefficients/scaler and released localizer remain fixed. Only learned-score and gap thresholds can be selected on the new development split. Require 90% completion and five examples in each binary category before freezing. No evaluation collection before freeze.
- Budget: one additional cumulative 4 GB media cap, 45 MB per clip, 45 active minutes checked between cases, 5 GB free-space reserve, CPU only. Collection resumes without retrying recorded failures or resetting budget. This is additional to the retained first pilot, not a reset of its history.
- Verification: the new workflow first failed because it was unimplemented. Additional regressions exposed missing-budget reset between stages and frozen-threshold alteration; both checks passed after correction. All **50 Python tests passed**, including offline prepare → development → freeze → evaluation → report → exact reproduction. Logs, hashes, and repeatable commands are in `reports/policy-followup-v2/workflow-verification.json` and `workflow-tests.txt`.
- Reporting: include six fixed comparators, completion and planned-query denominators, category support, and paired source-bootstrap uncertainty. Minimum class support is an engineering gate, not a power calculation. If evaluation has fewer than five repairable cases or under 90% completion, classify rescue performance as inconclusive.
- Status at this entry: development collection started; evaluation has not run and no performance gain is claimed. Human review is not required for this automatic stage.
- Scope limit: new to our policy workflow does not mean unseen in upstream localizer training. Results use ideal simulated choices, not human clarification outcomes. The UI remains unchanged. The earlier all-matches interpretation remains unresolved.

### Frozen follow-up completed

All 150 development and 100 evaluation queries completed without failure or interruption. Development had 132 first-correct, 11 repairable, and 7 unrepairable cases. Its support gate passed. The original coefficients/scaler were retained; the learned threshold 0.75 and gap threshold 0.02 were frozen before evaluation.

Evaluation had 83 first-correct, 13 repairable, and 4 unrepairable cases. Results (matches/questions): direct 83/0; always 96/100; fixed gap 96/45; tuned gap 95/34; original learned 83/0; new learned threshold 93/26. Learned rescued 10 of 13 misses with 26 questions. Learned-minus-direct recall was +0.10 (paired source-bootstrap 95% percentile interval 0.05–0.16); utility difference +0.087 (0.0375–0.1445). Fixed gap had the highest point-estimate utility, 0.9375 versus learned 0.9170. No post-evaluation changes were made to thresholds, models, or samples.

The additional experiment used 2,792,110,954 payload bytes and 1,404.12 active seconds (23.40 minutes); all feature extractions were new. All 250 media hashes, annotations, source groups, candidates, and derived targets/features passed audit. All 51 Python tests passed after adding exact weight-free freeze recovery. The original 50-test preregistration evidence is retained separately. Exact result reproduction verified every evaluation prediction with no new downloads or retuning; standalone inference matched a saved asking decision with only candidates, duration, and checkpoint identity supplied.

Model weights remain local and ignored. `freeze-record.json` preserves the freeze without weights, and `scripts/archive_followup_freeze.py restore` recreates byte-identical artifacts from the original reproducible policy. `results.json`, `reproduction-verification.json`, `inference-verification.json`, run logs, and test logs are retained under `reports/policy-followup-v2/`.

Read-only implementation review found no source or target-feature leakage, but identified abrupt-interruption and terminal-budget-stop recovery limits. They did not occur in this completed run. They are documented in `implementation-review.md` and should be addressed before another long collection; verified restart support is limited to normal boundary pauses and handled download failures.

Interpretation: the frozen policy has an ideal-answer gain over direct answering on new policy-evaluation sources, while the simple fixed-gap rule remains stronger on the chosen utility. These official-training sources may have been seen by the released localizer. Human benefit remains unmeasured. The next empirical step is a fresh human comparison, not an assumption that a more complex learned policy is better. See `archive/checkpoint-policy-followup.md` for restart context and remaining work.


## September 26 — durable recovery and fresh human-review preparation

Implemented a separate durable collector without changing frozen v2 source files. Regression checks cover a subprocess exiting mid-case, keyboard interruption, atomic outcome/marker writes, clean pause/resume, and terminal byte/time budgets. Unknown interrupted time consumes the remaining allowance and leaves an explicit failed attempt plus unattempted cases; no hidden retries.

Fixed `human-comparison-v3` before inference: seed 405 selects three practice and eighteen study sources; seed 406 assigns balanced randomized blocks across direct, fixed gap 0.08 and frozen learned threshold 0.75. Sources exclude all earlier planned experiments/reviews and official validation. Ordinary sampling, no replacements, single-participant feasibility scope. One matching moment is sufficient; the earlier unresolved all-matches answer is preserved separately.

All 21 prepared, with no failed/unattempted cases, 227,540,992 conservatively reserved payload bytes and 446.94 active seconds including slow local dependency/model loading. All source identities, original annotations, media hashes, policy actions and collection hashes were verified. New policies are connected to a separate page with multi-position previews, full-segment playback, no/uncertain answers, request clarity, locked saves, local recovery and explicitly defined visible-page timing.

62 Python and 13 JavaScript checks passed. Synthetic browser tests cover every policy path, short intervals, practice gating, media seeking/playback, timing, drafts, pause/reload, locking and export. The actual prepared site passed range/thumbnail checks for every case and a practice-only browser smoke run. Desktop/mobile screenshots and synthetic exports are retained; no human responses were fabricated. See `reports/human-comparison-v3/verification.json` for exact evidence and repeat commands, and `docs/human-review-guide.md` for participant instructions.

Next is actual human review, then validation/analysis and final report packaging. No aggregate correctness for the new cases is disclosed before review. The sample is too small for a definitive superiority claim; upstream training exposure remains possible.

## October 10, 2026 — frozen localizer comparison

User-authorized evaluation of released and already selected fine-tuned checkpoints; no new fitting. Thirty fresh project-validation source groups, fixed seed 410 and exclusions, completed with no failures. First-choice matches 16 → 17, top-three coverage 19 → 21, mean IoU 0.502748 → 0.499165. The one-match change and mixed overlap results do not establish reliable superiority. Upstream validation selection remains a limitation. Evaluation took 149.38 seconds, peak sampled RSS 1.713 GB, no paid compute. Required 62 project checks, real two-case historical E2E, and independent saved-result audit passed. [Results and exact evidence](../reports/localizer-comparison-v1/summary.md) · [Protocol](localizer-comparison-plan.md). Human review remains an optional separate extension; final submission work remains.


## October15 — phase2 evidence and review package

The nested399-source policy diagnostic retained the simpler gap rule. The CLIP-guided third-candidate pilot gained4/128, but an unchanged-method replication lost1/128net and failed its frozen gate; both128-casecollections completed. Astra independently reconstructed source exclusions, method/case hashes and selector behavior. Original candidates remain; no thirdseed/retuning or historicalevaluation/human-response access follows.

Paper review clarified raw-rankedtop-three versus retainedofferedchoicecoverage, first-correct versus unrepairable negative labels, nestedL-BFGS-B/innerOOFselection versus historicalgradientdescent and exactthreadaccounting. Numericoutcomes were unchanged. [Clarification](../reports/metric-definition-clarification-20261015.md).

Five-page double-column reviewpaper, editableLaTeX, resolvedcitations and allfivevisuallycheckedpages are retained in [buildreceipt](../reports/paper-review-20261015.json). [339-word narration/storyboard](presentation-script.md) targets3minutes; no actualrecording/speakingtime is claimed. [Portable recipes](../reports/phase2-recipes-20261015.json) and [reproduction limits](phase2-reproduction.md) accompany the source. Finalauthorship/review/recording/publication/submission remain human actions; noactualv3export is supplied and existingbrowserprogress stayspreserved.


## October19 evening: learned feedback and matched adaptation

A new frozen299training/100development source split of399historical caches compared feedback adaptation with matched ordinary adaptation, original proposals, categorical filtering and crop re-localization. Sixpaired12epoch fits (three seeds/family),17352updates,134.7seconds/471MBsampledpeakCPU2 completed. Learned feedback mean90%firsthits/mIoU.792327 versus original88%/.782153 and strongest ordinary+filter90.33%/.788679; preset≥3pp/noIoUdrop/pairedseed gatefailed. Stop this recipe and retain the original baseline. Nine selected trainable-state checkpoints and all histories retained.

All100development sources are reused exploratory material; checkpoint/comparator selection uses development and upstream exposure remains possible. No fresh confirmation or human outcome is claimed. Clean responses were71overlap/29unsure, zeroearlier/later, so useful directional correction was not tested. More informative feedback is a research question, not a measured result. [Full results, runtime and limits](../reports/feedback-study-20261019/summary.md).


Astra cached audit reproduced this comparison and identified a protocol headroom problem:8original misses were frozen by unsure bypass, giving a92%ceiling versus93.333%required. Preserve the failed gate, but do not generalize it against feedback models; raw ordinary adaptation still outperformed learned feedback. Training had substantial earlier/later episodes, while clean development had none. [Independent interpretation and audit limits](../reports/feedback-study-20261019/interpretation.md) · [Next prospective study prerequisites](feedback-next-research-20261019.md). No additional experiment was activated.
