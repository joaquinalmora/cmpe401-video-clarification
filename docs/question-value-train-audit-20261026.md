# Prospective TRAIN-only question-value robustness audit — October 26, 2026

Astra reviewed and approved preparation of this finite descriptive audit after the [new decision core and synthetic simulator](question-value-direction-20261026.md) passed their analytical checks. It asks how hypothetical reply reliability, incorrect weights and missing candidate support affect the utility predicted by a temporal decision model. It does not reopen the failed frozen representation/readout family or provide a new performance-validation set.

The current user authorizes continued worthwhile local research and asks whether input is needed. No new user decision is needed to prepare this cached, model-free analysis. Real-data execution requires completed synthetic QA, a fresh source/input/protocol freeze, a new immutable 300-second activation and a current cutoff. No prior activation or window is reused.

## Exact cohort and provenance

Retain exactly the **existing 70 fitting sources, in their original order, with both fixed intents: 140 episodes**. The enrichment chain is 400 planned sources → 200 TRAIN → 94 informative TRAIN → 70 fitting sources. These sources are deliberately informative pairs, not representative ordinary retrieval traffic. Asking rates therefore describe this enriched cohort, not deployment frequency.

Use only the fit-only normalized metadata from `outputs/intent-newton-main-20261026/inputs/method-inputs.json`, `fit-supervision.json` and `split.json`. The frozen numerical-parent manifest has SHA-256 `16048df9992e2ced0b763aa6c4c97b8866b1636d6f25efe27ff500d02ae96e5e`. Verify that manifest/source-freeze and the selected input hashes; do not read its model weights, compact feature arrays or numerical outcome artifacts. This audit's narrower provenance claim is reuse of hash-bound original prediction metadata and fitting supervision, not reproduction of model execution.

The coordinator validates exact paired source/clip/query/duration/ranked-proposal/shown identity and membership before normalization. Preserve every source, both intents and failures. No missing case can be dropped, replaced or redrawn. Keep the original400-source screening denominator. Do not load the old mixed188-episode file: the fit-only140-episode derivative avoids parsing closed internal rows.

The closed24-source internal assessment,38development sources and120reserved confirmation sources remain excluded. Split membership identifiers may be used to enforce exclusion; their rows, targets and outcomes are not audit inputs. No participant/browser storage, raw media, encoder/localizer, learned readout, crop execution or fitting occurs.

## Method boundary and fixed model

Each source has one pre-answer method input shared by its two intents. Normalize its ten original proposal scores as `p_j=s_j/sum(s)` without temperature, calibration or alternative-prior search. Reject nonfinite, negative or all-zero weights rather than supplying a different prior. Keep rank-one as the shown interval and retain original candidate/action order.

Planning receives only duration, shown interval and candidate start/end/weight fields, plus fixed assumed channel/cost parameters. Source/clip/query/episode identities remain in a separate provenance index. **The historical actual response field is removed before planning**, alongside targets and labels. The pure core refuses extra method fields. Annotations are available only to a separate scoring phase; its simulated truthful relation is reconstructed from each target, not trusted from supplied historical replies.

Use exactly the [core contract](question-value-direction-20261026.md): candidate/hypothesis intervals form the same pre/post-question action set, `U(a,t)=1[IoU>=0.5]`, rho is channel informativeness (conditional categorical accuracy `(1+2rho)/3`), unsure probability u is hypothesis independent, and each question costs c. Positive-probability unsure preserves the prior; zero-evidence replies refuse with no posterior/action and zero hit success. Refusals and unsure replies still pay c.

This threshold utility can reward a broad interval covering several hypotheses. It does not establish exact semantic satisfaction or that clarification is unnecessary for a real user. In particular, a high-IoU action may have a different relation to the shown interval than the reply. No new action-consistency restriction or alternative threshold is selected from audit outcomes.

## Frozen full grid and controls

Assumed and simulated-actual rho each take `{0,0.5,1}`. Assumed and simulated-actual unsure probability each take `{0,0.25,1}`. Cost takes `{0,0.05,0.2}`. This gives **27 assumed model/cost configurations per source, 1,890 plans, and 243 complete assumption/actual-channel cells**. Enumerate all four replies exactly; do not sample answers or invent observed human responses.

Retain precisely four triggers:

1. Temporal information value: ask only if predicted temporal utility gain exceeds cost and the fixed numerical tie tolerance.
2. Never ask: return the common no-question temporal-optimal action.
3. Always ask.
4. Identity-information-value trigger: diagnostic asking criterion, using the same temporal decoder afterward.

Every trigger uses the same shown question, action set and temporal-IoU posterior decoder. Original rank-one accuracy is a separate reference. Report original-to-no-question reranking separately from the incremental effect of asking. There is no crop or learned-readout comparison: cached crops do not cover every counterfactual reply, and stronger-control superiority is outside this audit.

Keep every grid setting and trigger. Do not select a winning reliability, cost, prior, threshold or decoder, average cells as if they describe a natural population, or create a favorable-performance advancement gate. Matched-model Bayes optimality is a mathematical property of the declared assumptions, not an empirical discovery.

## Required results and denominators

For each of the243cells and four policies, retain:

- Asking rate over **70 source-level decisions**.
- Expected hit success, refusal probability, question cost and net utility over **140 equally weighted intended-target episodes**.
- Expected incremental utility versus the common never-ask temporal decoder, alongside predicted incremental utility under the assumed model.
- Asking when actual expected incremental utility is negative: count negative intended-target episodes over140; separately count sources whose equally weighted two-intent mean increment is negative over70, and sources with at least one negative intent over70. These source statistics answer different questions and both remain in the full grid.
- Covered/uncovered-target results; coverage means some fixed candidate reaches target IoU0.5 and is a scoring-only oracle diagnostic.

Distinguish structural unsupported categorical replies (no candidate in that relation, regardless of zero prior weight), zero-evidence model-mismatch refusals, and uncovered-but-compatible categorical replies that produce a defined yet incorrect action. Exclude unsure from the narrower compatible-category diagnostic. These diagnostic rates may overlap; they are not a partition or proof of video-level absence.

Retain the **972 aggregate policy rows and136,080 episode-policy rows**, plus all1,890 plans and source/label provenance. A gzip CSV is acceptable for the full episode table. Zero-count subgroups must report their count and an undefined mean rather than fabricate evidence. No confidence interval is required for these exact finite-cohort simulated expectations. No generalization, human-benefit or SOTA claim follows.

## Process and resource contract

Freeze source, protocol, normalized input hashes, source order and the fixed grid before execution. Use one owned heavy worker at a time, CPU2, sampled owned-process-tree RSS≤3,000,000,000 bytes and a5,000,000,000-byte disk reserve.

The new family cap is **300 charged seconds**:120 conservative preparation/QA, at most120 combined worker seconds and at least60 verification/reporting reserve. Planning and scoring can use separate60-second stages. Use the shared compute mutex, immutable ledger and single-use activation with a fresh timezone-aware cutoff at most ten minutes away. Current authority supports this bounded cached metadata analysis; no large model processing is authorized by this protocol. Do not reset consumed stages or automatically retry with a different grid.

The planning worker must actually refuse an attempt to open fitting supervision, then create every prescribed plan. Validate and lock complete plans, exact source membership and input/code hashes before the separate scorer receives labels. Scoring consumes locked decisions and reconstructs hypothetical actual replies from the single frozen target. It cannot recalculate decisions or perform model fitting. Network, other outcomes, raw caches/media and model frameworks remain unavailable.

The completion gate is integrity and coverage: all70sources/140intents,27assumed configurations,243cells, four triggers and all required artifact rows. Negative or noncompetitive outcomes still complete. Invalid membership, missing episodes, changed provenance, privileged planning fields, resource failure or missing outputs make the run incomplete without dropping cases.

## Synthetic prerequisites and closure

Before real-data activation, process E2E checks must exercise a full-sized70-source/140-episode fixture, analytical grid values, exact denominators/row counts, actual label refusal before locking, malformed membership, missing episodes, target leakage, forbidden path refusal, stale cutoff, immutable output/source/input checks and consumed-activation refusal. Fixtures use standard-library synthetic metadata, not old model-training fixtures. Preserve failed attempts and their receipts. Run the required62 project regressions with bytecode writes disabled.

After execution, reconstruct locked aggregate/row integrity without new planning, record actual computation/resource counts, and verify every owned process ended. Report full outcomes and scope; there is no automatic fit, confirmation access, pool enlargement or revised-grid continuation. A later claim about generalization or actual people requires a separately justified evaluation plan and cannot use the closed cohorts as fresh evidence.
