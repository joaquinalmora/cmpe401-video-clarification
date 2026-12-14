# Historical experiment plan — September 2026

This is the original planning record. Its pending steps and proposed human input describe September, not current work. General continuation follows the course handoff (outside this repository, `../../HANDOFF.md`) and [current roadmap](../docs/roadmap.md); measured outcomes are indexed by [the README](../README.md). Later source-bound protocols and historical results remain unchanged.

Working choice: video localization with one clarification question. Professor feedback, as reported September 19: both ideas were acceptable to investigate, video was more impressive, and feasibility should be checked before taking on a difficult scope. Final experimental scope remains to be settled from the pilot.

**September 21 checkpoint:** baseline and export verification are complete; six assistant sampled-frame inspections are documented separately from human review. A bounded 16-train / 8-development localizer adaptation pilot completed. See `reports/pilot-summary-2026-09-21.md`. Human clarification labels and independent final evaluation remain outstanding.

## Stage 1 — baseline and human review

1. Run the unchanged baseline on the fixed 30-source-video validation sample.
2. Inspect first-result accuracy and whether a valid target exists in the top three.
3. Review approximately ten varied cases first, including successes and failures. Record actual ambiguity, multiple valid events, absent events, and missing candidates separately.
4. Write questions only about visible distinctions. A generic “Which of these moments?” with thumbnails is the initial interaction.
5. Measure how long valid examples take to annotate. Do not equate a model failure with an ambiguous request.

The page currently records annotations. It does not perform an experiment measuring how a new user responds to an automatically selected question. A human manually choosing the right candidate is not a learned-policy gain.

## Stage 2 — localizer adaptation

- Use official training videos and training annotations only for weight updates.
- Establish a cached-feature fine-tuning baseline on a bounded training subset; reserve a development set for model selection.
- Track both localization quality and candidate coverage. If intended targets are routinely absent from candidates, address retrieval before a candidate-choice question policy.
- Keep all segments, paraphrases, and derived questions for an original source video in one split. Document any overlaps in source material inherited from pretrained checkpoints.
- Keep encoders frozen. Full audio/video foundation-model training is outside the required project scope.

## Stage 3 — clarification feasibility and training

Create a separate set of human-checked underspecified queries, intended targets, valid choices, and answers. The benchmark's original captions are not automatically underspecified. Retain “all occurrences” cases where asking would be unnecessary.

Start with one question and fixed candidate choices. Compare the same localizer/candidate set under:

1. Immediate answer.
2. Always ask once.
3. Ask using a score-gap rule, selected on development data.
4. A small learned ask/choose policy.

The policy can use query/candidate representations and model-score differences. It cannot use hidden target intervals, the answer, or test judgments before deciding. Simulator results must be separated from human response results.

Primary outcomes: localization accuracy and questions per query. Report when no offered choice is correct, and assess already-clear and ambiguity-heavy requests separately. Use multiple training seeds and uncertainty across source videos when the sample is large enough to justify comparison.

## Scope decisions

Proceed to learned clarification only if meaningful examples can be created at a reasonable rate and the interaction can resolve a useful subset of failures. If those conditions fail, simplify the research question with the professor rather than adding a larger language model.

A richer natural-language question generator, long-video handling, and library-wide search are optional extensions after the core experiment works. The current project is one coherent localization-and-clarification study, not a collection of unrelated features.

Next human input: a brief review of several clips and the professor's pilot deadline, if one was given. A successful baseline alone does not settle the final scope or novelty claim.


## Fresh retrieved-choice checkpoint — September 21

The draft reviews are complete and the model-candidate pilot is built on six source videos disjoint from prior adaptation/review and official-validation sources. See `reports/fresh-retrieval-v1/summary.md`. It uses unchanged original queries, reference-hidden first-result judgments, and automatic thumbnail choices. All six initial results meet reference IoU ≥ 0.5, so this batch cannot establish rescue gains; it remains useful for flow and unnecessary-question checks.

The next automated training-data stage is specified in `archive/automatic-policy-training-plan.md`. It is planned, not running: generate a larger official-training-only batch with explicit source exclusions, audit a small sample, then fit the small policy if repairable and non-repairable examples are present. The six fresh pilot sources must remain excluded from policy fitting/tuning. First-round/retry human answers remain qualitative protocol feedback.
