# Automatic policy training — protocol and run status

**Latest checkpoint — September 25:** the original coefficients now have a separately developed threshold and a completed frozen evaluation. Learned: 93/100 ideal-answer matches with 26 questions; direct: 83/100; fixed gap: 96/100 with 45 questions and higher prespecified utility. See `archive/checkpoint-policy-followup.md` and `reports/policy-followup-v2/summary.md`. The original no-rescue pilot below remains unchanged. Human benefit is still unmeasured.

The video localizer already has an automated fine-tuning pipeline; the earlier CPU pilot completed 80 updates. The automatic ask/skip data and training commands are now implemented. The first fixed batch and policy fit are complete. The development set contained no rescue opportunities and selected never asking; the measured outcome appears at the end of this document. Saving review answers does not trigger background training.

## Gate for the first policy run

Finish a small validity check of the retrieved-choice interface, then generate a larger batch of candidate results automatically. The current six-video batch has no top-1 failures at reference IoU ≥ 0.5, so it cannot supply useful positive “asking can repair this” examples by itself. More manual repetitions of these six cases will not fix that.

For a bounded first training run, plan roughly **200 training queries and 50 development queries**, grouped by original source video and selected before inference. These counts are engineering starting points, not a statistical power claim. Exclude all official-validation sources and the six fresh pilot sources, and retain provenance of earlier adaptation/review exposure. Freeze the CLIP encoder and localizer initially, caching their outputs. Set a separate bounded download/compute budget before running this larger batch; the six-video cap does not silently authorize an unlimited download.

Automatically derive provisional opportunity labels from training annotations and fixed model candidates:

- First result misses, an offered alternative hits: potential benefit from asking under an ideal-answer simulator.
- First result already hits: a question may be unnecessary.
- No offered candidate hits: a choice question cannot rescue the result.

These are **oracle/simulator labels**, not observed human usefulness or natural-language ambiguity. Automatically generated underspecified query variants, if added, must be separately tagged and checked against the actual video; the original benchmark captions are not assumed ambiguous. Keep failure categories and original sample prevalence, even if class weighting is used during fitting.

Audit a small sample across those categories for usable targets, distinct choices, and correct provenance. If one class is absent or unreliable, fix data generation or expand with a separately recorded sampling plan before fitting. Do not generate labels from human evaluation answers or use targets/future answers as policy inputs.

Then train a small logistic or shallow neural ask/skip policy on cached score gaps, candidate widths/overlap, and available query/candidate features. This fits automatically and requires no hand-labeling of hundreds of clips. Compare against direct, always-ask, and the fixed gap rule; use the development set for threshold/regularization selection. Keep simulator results separate from later fresh human evaluation, and save data hashes, splits, seed, checkpoints, and question counts.

## Practical next step

The first run uses `collect-policy` followed by `train-policy`. It has a saved 200/50 manifest, seed 403, 4 GB media payload cap, 45 MB per clip, 45 active minutes checked between cases, and a 5 GB free-space reserve. The first fit can proceed after its recorded data audit and class/coverage checks; no model-quality gain is promised. If human checks show candidates are unusable, improve retrieval before scaling policy training.

## September 22 human-pilot result

The six-search review is complete: all first results were judged matching, with four retained first choices and two uncertain alternative selections. The workflow check is complete; implementation of the automatic generator can proceed without repeating these manual cases. This sample still lacks repairable errors, so the larger generated batch needs a checked class mix before policy fitting. No training was triggered by importing the export. See `reports/fresh-retrieval-v1/human-review-2026-09-22.md`.


## Current commands and evidence

```bash
python run.py collect-policy
python scripts/prepare_policy_audit.py
# Inspect the sheets and retain the case-level notes first.
python scripts/finalize_policy_audit.py
# After completed collection and the matching audit.json record:
python run.py train-policy
```

The collector saves every completed case and failed attempt; it can resume within its original accumulated budget. The contact-sheet helper prepares the first three training cases per category in manifest order. It does not approve them. Training requires a reviewed audit tied to the dataset hash and reruns structural consistency checks. Source groups, original queries/references, fixed candidate selection, features, counts, and checkpoint identity must match the saved inputs. At least 90% of each split and five training examples per binary class must be present.

The first model is nine-parameter class-weighted logistic regression. Eight prediction-only features are standardized from training data; 1,000 full-batch steps use learning rate 0.05 and L2 0.01. Development selects the decision threshold using `(hits - 0.05 * questions) / queries`. Report direct, always, fixed-gap, development-tuned-gap, and learned results together. Neither development selection results nor ideal-answer simulation constitute independent human benefit.

Report: `docs/academic-report.md`. Ongoing evidence index: `docs/research-log.md`. Fixed run inputs and final outputs: `reports/policy-oracle-v1/`. Media, cached features, contact sheets, resumable progress, and fitted model are ignored local artifacts.

The audit finalizer is specific to the retained nine-case inspection for `policy-oracle-v1`; it binds those existing observations to completed data and checks original annotations and every media hash. It must not be reused to imply inspection of a different sample. `python scripts/summarize_policy_run.py` generates the measured result table after fitting.


## First automatic policy result — September 22

All structural/audit gates passed; **249/250 selected queries completed**, with one failed training download retained. Training categories: 178 first-correct, 12 repairable, 9 unrepairable. Development: 47 first-correct, zero repairable, 3 unrepairable.

The nine-parameter logistic model fitted automatically for 1,000 steps; weighted regularized loss decreased from 0.6931 to 0.3806. Collection used 2,875,030,400 conservatively accounted payload bytes and 1402.91 active seconds. Fitting, selection and save/reload took 0.0195 seconds on CPU. No human labels were used.

All policies achieve 47/50 simulated reference matches. Direct and both tuned policies ask zero questions; always asks 50; fixed gap asks 27. The development partition contains zero repairable cases. Threshold selection therefore favors never asking (learned threshold 1.01, tuned gap 0). The learned decision ties direct answer and provides no evidence of learned rescue ability. The coefficients were fitted, but the selected operating point disables questions for every input. The first split and outcome are retained; no replacement split or threshold was substituted to manufacture gains.

All **42 Python tests passed**. The saved model reloaded with identical scores; standalone inference reproduced a retained development decision without reference annotations. No UI changes or new human answers. See `reports/policy-oracle-v1/summary.md` and its supporting JSON artifacts; the local model is `outputs/policy-oracle-v1/policy.json`.

Keep this as the first feasibility checkpoint. A separately recorded development/final-evaluation design with adequate category support is next; any enriched diagnostic sample must remain separate from ordinary-prevalence evaluation. Additional manual review is not needed to complete this checkpoint. Do not deploy or describe the never-ask operating point as a useful learned clarification system.
