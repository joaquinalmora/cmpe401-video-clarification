# M4 execution harness: implemented and synthetic-verified, October 27, 2026

**Outcome:** `scripts/run_nlq_harness.py` implements the [reviewed design and its binding revisions](../../docs/nlq-execution-harness-design-20261027.md). It runs the frozen NLQ cohort through supervised stages and writes the study path's `plan` and `lock` inputs, provenance and costs. **No real model, Ego4D data or credential was used.** Every model stage ran with the existing synthetic backends.

## What it does

- **Probe and activation:** a mechanical environment probe (tools, bound sources, interpreter, disk, cohort freeze), then a single-use activation.
- **Per source:**
  1. Verify the clip (acquisition, decode and `decoded_duration_short` mapping).
  2. Supervised `prefix`: exactly 9000 CFR30 frames from time 0, 288 px short side, x264 `veryfast` CRF 18 (Amendment A after the [real-model smoke runs](../nlq-harness-smoke-20261027/summary.md)).
  3. Supervised `coarse`.
  4. Pure index scoring, then a hashed **per-source plan record**.
  5. One supervised exhaustive window-media call.
  6. Three supervised retrievals.
- **Reuse without edits:** stage functions and `scoped_supervision.run_stage` are imported unchanged. The 42 sources bound by the generated operational stage are byte-identical (42/42).
- **Worker boundary:** workers run under an audit hook that denies the prepared cohort directory (scorer input), any declared annotation file, Confidential paths and the network. In synthetic mode it also denies ML imports.
- **Failure semantics:** a stage that started and fails is `failed` with a cause label, never retried or made unattempted.
  - When a stage times out because the **gross budget**, not its own ceiling, limited its window, the run stops. Everything after it is `unattempted`.
  - A failed environment probe stops the run before any stage, and records no model failures.
  - A supervisor refusal before launch (for example, a bound protocol file edited mid-run) ends the run cleanly: completed stages keep their results and everything else is `unattempted`. This path was found when an edit to the design doc during a verification run was correctly refused.
- **Costs:**
  - per-stage physical wall time and sampled peak RSS;
  - shared verification and prefix reported once;
  - logical cost per policy, including failed work;
  - window media apportioned by window-seconds (labelled reconstructed);
  - a scout projection that is max-based, uses a 1.5× factor and a 60%-of-ceiling rule, against the user-fixed **4 h** main-run maximum.

## Verification

| Check | Result |
| --- | --- |
| `tests/e2e_nlq_harness.py`, written before the harness, under the model environment's interpreter | 7/7 process groups ([receipt](process-QA.json)) |
| Covered | exact 288p prefixes from 1080p, longer-than-300 s, nonzero-start media; short and missing clip mapping; plan record before windows; scorer-input denial; single-use activation; environment-probe stop; gross-cap stop; full synthetic run through `nlq_study plan → lock → score`, with the batch plan equal to the per-source records |
| `run.py test` | 62/62 OK |
| Frozen generated-stage sources | 42/42 unchanged |

**Feasibility measured on synthetic test footage, no models:** prefix about 21 s, exhaustive window media about 29–30 s (inside the frozen 90 s cap), coarse about 4 s with the synthetic encoder. Peak sampled RSS was 262 MB. The synthetic scout projected about 2.1 h for the remaining 88 sources, within 4 h. Real head-mounted footage compresses less easily, and real CLIP and Moment-DETR add time, so **only the real quality-blind scout decides feasibility.**

## Limits

- E2E uses synthetic stage backends. Three [real-model smoke runs](../nlq-harness-smoke-20261027/summary.md) on generated 1080p30 media (including a 1200 s source) completed. After Amendment A and a streaming-hash memory fix, they meet every pre-stated feasibility criterion: about 57 s per source, 2.1 h projected.
- The supervisor uses its macOS process backend, so this E2E is not in the Linux CI.
- Synthetic test footage, not Ego4D, was used for every timing.
