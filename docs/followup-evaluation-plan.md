# Follow-up policy evaluation — preregistered September 25, 2026

## Question and fixed scope

Does the already fitted nine-parameter policy identify useful oracle-choice opportunities on new source groups after threshold selection on a better-supported development sample? This stage changes only the operating threshold; the original coefficients, training scaler, CLIP encoder, released Moment-DETR localizer, candidate selection, and original benchmark captions stay fixed. The first pilot and its never-ask result remain intact.

This is a holdout for this project's policy work, **not** an unseen-pretraining test of the released localizer: all new queries come from the official training annotations and may have been seen in upstream localizer training. Ideal-answer simulation is not evidence of human benefit. Final human evaluation remains separate.

## Sampling and stop rules fixed before inference

- Sample 250 distinct original source groups with seed 404: first 150 development, next 100 evaluation; one original query per source using the existing deterministic sampler.
- Exclude every official-validation source, the earlier pizza example, every planned source (including failures) in policy-oracle-v1, adaptation and fresh-pilot sources, and both manually curated clarification protocols. No outcome-dependent substitutions or resampling.
- Save manifest, annotation hashes, protocol hash, original model hash, original audit/result hashes, and implementation hashes before inference.
- One cumulative budget across both partitions: 4,000,000,000 media payload bytes, 45,000,000 per clip, 2,700 active seconds checked between cases, 5,000,000,000 free disk bytes. CPU with four threads; no paid compute. Partial/failing reads remain charged. Previous-run spending remains separately reported.
- Process development first. Freeze requires at least 90% development completion, at least five repairable examples and five negatives, original annotation/media integrity, and explicit accounting for failures. These are minimum engineering support gates, not a statistical-power calculation. Failure of any gate stops this experiment before evaluation; do not enlarge/reselect the sample.
- No evaluation inference before writing the frozen configuration. No new training, feature changes, regularization search, question generator, or UI switch in this experiment.

## Threshold selection and frozen evaluation

Reuse v1 threshold grids, question cost 0.05, IoU threshold 0.5, maximum three choices, and near-duplicate suppression IoU 0.7. Select the learned threshold using development utility `(hits - 0.05 * questions) / completed queries`; break ties by fewer questions then larger threshold. Tune the score-gap comparator on the same development set, preferring fewer questions then smaller gap threshold. Save all searched thresholds.

After freezing, evaluate exactly these six policies: direct answer, always ask, fixed gap 0.08, development-tuned gap, original v1 learned threshold, and the newly thresholded learned model. Keep coefficients and scaler unchanged. Failures remain explicit; report completion denominator and conservative hits/planned-query coverage alongside completed-query recall.

Report first-correct / repairable / unrepairable counts, recall at IoU 0.5, questions, rescued cases, unnecessary questions, and utility. Include paired source bootstrap 95% percentile intervals for differences from direct answer (2,000 resamples, seed 405). These describe simulator sampling uncertainty, not human-answer uncertainty or upstream training independence. There is one query per source. Fewer than five repairable evaluation cases or under 90% completion makes the outcome inconclusive for rescue performance regardless of point estimates. Do not tune after viewing evaluation results.

## Verification and known failure modes

Before implementation, regression/end-to-end checks must cover:

1. Prior/validation sources or two clips from the same source crossing partitions.
2. Accidental evaluation collection before freezing, or threshold retuning after freezing.
3. Changes to the manifest, protocol, annotations, original model, localizer, or implementation during a run.
4. Missing, duplicate, substituted, or tampered outcomes; fabricated labels or reference inputs entering policy features.
5. Lost cumulative budget on restart; failed downloads silently retried/replaced; later stage ignoring earlier spend.
6. Unsupported development categories, poor completion, or a tiny evaluation-positive count misreported as success.
7. Saved/reloaded thresholds changing decisions or inability to reproduce from retained evidence.

Use an offline end-to-end fixture for prepare → development → freeze → evaluation → report, including restart/failure cases, then the required project test suite. Preserve a machine-readable verification artifact. Actual media runs also verify media hashes and original annotation identities. Reproduction must require no new downloads and must not change frozen thresholds.

## Human input

None required for this automatic simulator stage. A later human study needs fresh footage, improved preview coverage, a fixed protocol, and actual participant answers. Keep the earlier all-matches question unresolved. Course participation details, exact submission template, and any professor feedback remain open; they do not block this bounded experiment.
