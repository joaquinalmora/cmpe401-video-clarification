# Human comparison v3 — fixed preparation protocol, September 26, 2026

## Question and scope

Can a person use the retrieved choices effectively, and what success/question/time tradeoff appears under direct answer, fixed gap, and the frozen learned policy? This is a small, randomized between-query, single-participant feasibility pilot. It is not powered to establish population-wide superiority, and different queries across conditions limit direct comparisons. No response is treated as a training label automatically.

The task is to find **one moment** matching the supplied request. Several intervals may be valid; choose one that fits. All-occurrences requests and the unresolved earlier all-matches protocol are outside this pilot. Do not invent a hidden intended interval. The benchmark request is displayed unchanged; unclear requests are recorded rather than rewritten after exposure.

## Fixed selection before inference

- 21 distinct original source videos, one original official-training query per source: first 3 practice, then 18 study cases, source-selection seed 405.
- Exclude all official-validation sources, the initial pizza example, every planned source from both policy experiments (including failures), and all earlier adaptation/manual/fresh reviews. These are new to this workflow, not necessarily unseen during upstream localizer training.
- Assign study cases in randomized blocks of three: direct, fixed gap, learned, assignment seed 406. Six cases per condition. No repeated query/video across conditions for this participant.
- Practice case 1 demonstrates one offered result; cases 2 and 3 demonstrate choices where available. Practice does not disclose references or suggest a correct response. Practice and QA never count as study answers.
- Ordinary random sample, not enriched by retrieval errors. No case replacements after outcomes are observed. Retain explicit failed/unattempted records. Building requires all three practice cases and at least four completed cases per study condition; otherwise stop with a preparation report and do not request participant answers.
- Model/candidate construction unchanged: released CLIP-only Moment-DETR, frozen CLIP, CPU four threads, at most three choices with IoU 0.7 near-duplicate suppression. Fixed gap <0.08; learned score >=0.75 with at least two choices. Bind the saved learned model hash and released checkpoint identity before collection.
- Shared collection cap: 450,000,000 media payload bytes, 45,000,000 per clip, 900 active seconds, 5,000,000,000 free-disk reserve. No paid compute. No expanding the sample or budget to obtain desirable cases. Preview generation and browser QA are outside active collection timing.

## Recovery

Use the new durable collector, leaving the historical v2 collector unchanged. Save in-flight attempt and budget together before per-case work. On unclean interruption, retain that attempt as failed/interrupted without retry. If active time cannot be recovered precisely, conservatively charge the remaining active-time allowance and finalize remaining queries as unattempted. Clean boundary pauses can resume with the original identity and budget. Terminal budget stops yield auditable partial results rather than an unreportable progress file.

## Review flow

The participant reads instructions, completes practice, then completes the study in the fixed order. Each case begins with an explicit Start button. Direct/no-ask decisions offer only the top candidate. Ask decisions show all offered candidates together, avoiding a separate top-result judgment that would anchor later choices. Do not show model names, scores, target intervals, reference matches, expected answers, or aggregate correctness.

For each offered candidate, provide early, middle and late preview windows of up to four seconds and full predicted-segment playback. Short intervals collapse duplicate preview windows. No hand correction of model intervals. Answers: offered candidate, none matches, or not sure; record whether the request is clear, unclear, or uncertain. Save locks the response before advancing. Practice feedback explains the mechanics only.

Partial progress is saved locally and resumes after reload. QA uses separate local storage and exports explicitly marked synthetic. Human storage is never prefilled. Export includes protocol revision, role, actual ask/answer action, final choice, clarity, start/completion times, accumulated active-page milliseconds, and resume count. Timing begins at Start, pauses while hidden or explicitly paused, and ends at Save. It measures visible-page elapsed time, not attention; up to one persistence interval may be lost on abrupt browser termination. Wall-clock elapsed including breaks can be derived separately. Video buffering is included in page time; loading errors remain visible.

## Outcomes and interpretation fixed before responses

Primary descriptive outcomes: human final selections/abstentions/uncertainty, questions actually shown, and active-page time. Report request-clarity judgments and missing data. Secondary: annotated interval IoU of an accepted offered candidate; keep unaccepted/uncertain outcomes distinct instead of substituting ideal oracle answers. Keep the original system top candidate and human acceptance distinguishable in analysis.

Use all completed study cases for the primary accounting. Any clear-request-only subset is secondary and its exclusions must be reported. Practice, QA, partial records, failed collection cases and completed research cases remain separate. With only six planned cases per condition, report counts and individual variability without claims of definitive causal superiority. No policy changes, threshold tuning, response substitution, or post-outcome resampling.

## Readiness checks

Before human use: verify fresh source grouping and assignment, original annotations and media/model hashes, public-field allowlists, all policy paths on clearly synthetic fixtures, playback/seeking of early/middle/late/full segments, pause/reload/locking, practice gate, exports and backend validation, and a narrow viewport. Preserve screenshots and a repeatable browser QA artifact. Keep actual human answers empty.

## Pause and completion

The participant may stop and export partial responses. The pilot ends after the prepared fixed cases or an explicit stop; incomplete cases are not replaced. Actual answers must be supplied by the participant. Subsequent analysis and any publication remain separate work.
