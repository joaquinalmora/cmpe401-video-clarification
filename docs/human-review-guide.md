# Fresh human comparison — use and verification

The fixed study is `human-comparison-v3`: three practice cases and eighteen review cases, with six distinct queries assigned to each of direct answer, fixed gap, and the frozen learned policy. The task is to choose **one** matching moment; several may be valid. The [fixed protocol](human-comparison-v3.md) records selection, exclusions, budgets, outcomes and stop rules. This is a single-participant feasibility pilot, not a powered superiority study.

Use this guide only for an explicitly requested participant task. General research continuation uses [the course handoff](../../HANDOFF.md). Do not rebuild the existing study or alter participant browser storage.

## Take the review

From the project folder, start the prepared review:

```bash
.venv/bin/python scripts/run_human_study.py serve
```

Open **http://127.0.0.1:4014/** in the same browser throughout the review. Complete practice first. Start each case to reveal its request, use early/middle/late previews or full-segment playback, then choose a moment, None matches, or Not sure. Also mark whether the request was clear. Saving locks the response; no correctness feedback is shown.

Pause before taking a break. Hiding the page also pauses it. Reloading retains saved progress and draft selections. Time means visible, unpaused page time, including buffering; it is not a measure of attention. Up to one autosave interval may be lost if the browser abruptly terminates.

Use **Export answers** after finishing, or earlier to retain partial progress. Keep the original `human-comparison-v3-human-answers.json` unchanged and outside Git. Responses stay in this browser until exported; switching browsers or clearing browser data will not transfer them. A local export's human/QA label records provenance but does not cryptographically prove who answered.

## Validate and analyze an export

Preserve the supplied original and a checksum-named ignored archive copy before analysis. Use its exact path and a fresh analysis directory:

```bash
.venv/bin/python scripts/run_human_study.py validate --answers /absolute/path/to/human-comparison-v3-human-answers.json
.venv/bin/python scripts/analyze_human_v3.py --answers /absolute/path/to/human-comparison-v3-human-answers.json --output outputs/human-v3-analysis-NEW
```

Validation checks the run, revision, order, offered choices, practice/study role, actual action and timing. QA exports are rejected unless `--qa` is explicitly passed. The tested analyzer accepts partial validated exports and retains unresolved answers; do not replace abstentions with ideal simulated answers. No actual v3 export has been analyzed at the current checkpoint.

## Reproduce preparation

This is an independent fresh-reproduction workflow, not the way to resume an exposed participant study. Retain ignored videos, model files, collection state and generated site; do not use these commands against existing participant materials. Frozen-policy restoration is in [the core reproduction guide](reproduction.md#restore-completed-small-policies-without-retuning). For a separately authorized fresh instance:

```bash
.venv/bin/python scripts/run_human_study.py prepare
.venv/bin/python scripts/run_human_study.py collect
.venv/bin/python scripts/verify_human_study.py audit
.venv/bin/python scripts/run_human_study.py build
```

Completed collection returns its saved result without new attempts. Preparation binds the protocol and prior artifacts by checksum. The new collector also binds its code, complete source plan and budget. Do not delete state to rerun selected cases. An unclean interruption terminates that attempt conservatively, retaining failed and unattempted cases; [recovery behavior](collection-recovery.md) explains the accounting.

The old v2 modules and frozen artifacts remain unchanged. New collection uses a separate implementation and run identity. Local media and weights are not committed.

## Repeat browser verification

Requires the installed `agent-browser` CLI and its Chromium runtime. Its tested version supports `eval` with an explicit async function wrapper. The installed version lacks `skills get core`; the CLI help is the fallback command reference.

```bash
.venv/bin/python run.py test
node --test tests/*state.mjs
.venv/bin/python scripts/verify_human_study.py fixture
.venv/bin/python scripts/run_human_study.py serve --port 4015 --qa-fixture
```

With that synthetic server running, use another terminal:

```bash
.venv/bin/python scripts/verify_human_study.py browser --url http://127.0.0.1:4015
```

With the actual review server running on port 4014:

```bash
.venv/bin/python scripts/verify_human_study.py browser --url http://127.0.0.1:4014 --real
```

Both browser runs use isolated sessions and `?mode=qa`. They clear only their own QA storage, never human responses. The fixture covers direct, gap ask/no-ask, learned ask/no-ask, short intervals, practice gating, preview seeking, full playback, pause/reload/drafts, background pause, locked responses, exports, and a 390-pixel viewport. The real-media smoke check uses only the first two practice cases. No synthetic answer is a research observation.

Repeatable artifacts are in ignored `outputs/human-comparison-v3/fixture-browser-qa/` and `real-browser-qa/`: `result.json`, screenshots, snapshots, and explicitly synthetic exports. Tracked readiness evidence is in `reports/human-comparison-v3/`. Aggregate correctness is deliberately absent from participant instructions and readiness summaries.
