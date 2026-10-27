# M4 NLQ study path: access-independent preparation, October 27, 2026

**Outcome:** engineering milestone verified on synthetic public-schema input. **Not** an M4 result. No Ego4D annotations, media or credentials exist locally. No model, network download or real study ran. Ego4D approval is still pending.

## What changed

- New `src/clarify_video/nlq_study.py`, `scripts/nlq_study.py` and `tests/e2e_nlq_study.py`; usage in the [study-path guide](../../docs/nlq-study-path.md).
- The pipeline implements the [reviewed proposal](../../docs/long-video-natural-study-proposal-20261027.md): aggregate schema report → identity-hashed 100-source screening → target-free method manifest and separate scorer input → coarse/uniform/exhaustive window plans → coordinator-mapped pools → bound scoring. It also prints an Ego4D CLI download plan without executing it.
- Policy pools reuse the unchanged `long_video` coordinator. The proposal, coordinator and all 42 sources bound by the generated operational stage are byte-identical (`shasum -c`: 42/42 OK).

## Independent review

A separate reviewer agent read the code against the proposal. It found five defects, all now fixed with regression cases written first and confirmed failing before the fix:

1. `freeze.json` was not bound, so an edited freeze could pair with a substituted scorer input. The plan now binds the whole freeze file.
2. An unattempted coarse stage crashed. It now leaves coarse-two unattempted.
3. Policy status depended on window order when one window failed and another was unattempted. Any failed window now fails the policy.
4. Plan inputs accepted extra fields. They are now exact-field, and media failure stages are an enumerated set.
5. Cost covered completed sources only. Attempted totals now include failed coarse stages and windows.

The reviewer also asked for labelling fixes: `query_too_long` is now separate from `empty_query`, nonfinite clip bounds are `invalid_annotation`, `split` is required, the score records the Python version, and the schema report counts duplicate annotation UIDs. The reviewer judged the remaining interpretation choices acceptable. Items for the eventual frozen execution protocol are listed in the guide.

## Verification

| Check | Result |
| --- | --- |
| `tests/e2e_nlq_study.py` (fresh output `outputs/nlq-study-QA-final-20261027`) | 9/9 process groups passed; [receipt](process-QA.json) |
| Refusals | each failed for its intended reason (unbound windows, privileged fields, missing sources, overwrite, tampered scorer input, forged freeze, extra plan field) |
| `run.py test` (project venv, bytecode disabled, two numerical threads) | 62/62 passed |
| `tests/e2e_long_video.py` (unchanged coordinator) | passed |
| Frozen generated-stage source graph | 42/42 hashes unchanged |

Final source hashes: module `9750cb2522daba06e51568e1355392879fe593eae7dedb8fadd418300f5a985a`, CLI `e4469f320c058783f805688956eb3d3d0c730a91f4802c73d5d983ba67e59971`, test `30d6957ae31b6c8bdf98d2ed8a0b399088e5ead84492700d3292830acf965c54`.

The synthetic numbers in the QA output (hit counts, bootstrap intervals) come from a constructed fixture and say nothing about Ego4D eligibility, cost or localization quality.

## Limits

- Schema field names come from the official NLQ documentation; the actual release structure is unverified until annotations are obtained. `schema-report` exists to check this before any freeze.
- Download flags come from public CLI documentation and are unverified against an installed CLI.
- Media hashes and prediction provenance are operator-supplied inputs today; the frozen protocol must bind them.
- No physical cost measurement or runtime/scout harness was built here.
