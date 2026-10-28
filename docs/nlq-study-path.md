# M4 NLQ study path: access-independent implementation

Date: October 27, 2026. Status: **implemented and synthetic-process verified; no Ego4D data, credentials, media or model calls used.** This is engineering for the [reviewed conditional proposal](long-video-natural-study-proposal-20261027.md), not its frozen execution protocol. The proposal, [coordinator](long-video-coordinator-20261027.md) and the 42 sources bound by the generated operational stage are unchanged.

## What it does

`scripts/nlq_study.py` (module `src/clarify_video/nlq_study.py`) turns an NLQ validation annotation file into the proposal's fixed cohort and scores the three window policies. Each stage writes a fresh directory under `outputs/` and verifies the hashes recorded by its predecessor. The plan binds the whole `freeze.json` file, so a later stage cannot pair an edited freeze with a substituted scorer input. Every plan/lock input is exact-field: extra keys such as a stray target are refused.

| Stage | Reads | Writes | Never sees |
| --- | --- | --- | --- |
| `schema-report` | annotation file | aggregate counts: field presence, split values, clip-coordinate origin, prefix-length clips, mapping residuals over tolerance | identities, query text, targets |
| `prepare` | annotation file, exclusion ID list, release label | `screening.json` (100 rows, dispositions), `method-manifest.json` (eligible identities, query, `[0,300]` prefix), `scorer-input.json` (targets), `freeze.json` binding all hashes | — (isolated preparation step) |
| `plan` | method manifest, media identity and coarse relevance per source | per-policy window selections and the union of physical windows | targets, predictions |
| `lock` | plan, per-window localizer results | coordinator-mapped pools per policy | targets |
| `score` | lock, plan, scorer input (hash must equal the freeze binding) | pool hit@IoU 0.3/0.5/0.7, best IoU, first-window R@1 diagnostic, paired rescues/harms, bootstrap, logical cost | — |
| `download-plan` | method manifest (optional) | fresh directory with `clip-uids.txt` and `commands.json` (Ego4D CLI 1.7.3 argv lists); **never executed** | credentials |

Fixed rules taken from the proposal: SHA256 ordering under `CMPE401-M4-v1/source|clip|query/`, first 100 permissible sources, no replacement, first 300 clip seconds, close below 100 permissible or 30 eligible sources, windows `[0,150]`, `[120,270]`, `[240,300]`, coarse-two by mean relevance (ties chronological), uniform-two `{0,2}`, exhaustive-three `{0,1,2}`, at most ten candidates per window, exact duplicates merged with origins retained, 10,000 paired bootstrap resamples with seed `40120261027`.

Pools are built by replaying each window's results through the unchanged `long_video` coordinator, so global timestamp mapping and duplicate handling match the operational path exactly. One physical result per window feeds every policy that selected it; all window selections lock before any result is supplied.

## Implementation choices to confirm in the frozen protocol

These follow the proposal's intent but are not stated in it word for word:

- **Query identity:** `annotation_uid + '/' + index` within that annotation's `language_queries`.
- **Coordinates:** a clip must start at clip time 0 and agree with its canonical-video mapping within one frame (1/30 s), at clip and query level; otherwise `inconsistent_mapping`. Run `schema-report` on the actual release first. If it shows these assumptions do not hold for the release as a whole, revise the rule from aggregate structure before `prepare`, never after seeing per-source dispositions or outcomes.
- **Query text:** missing or blank is `empty_query`; over 500 characters (the coordinator limit) is `query_too_long`; over 30 CLIP BPE content tokens is `query_over_token_limit`, with no truncation or replacement. That rule was frozen October 27 after the [harness design review](nlq-execution-harness-design-20261027.md). `schema-report` and `prepare` take `--tokenizer-dir` (vendored Moment-DETR `run_on_video/clip` at `b7e553ac`), load the tokenizer by file path without PyTorch, and bind its source and vocabulary hashes plus the `ftfy`/`regex` versions. Run them with the model environment's interpreter. Nonfinite clip bounds are `invalid_annotation`. Every video must carry `split: val`.
- **Duration and media:** the cohort freezes before download, so screening uses annotated clip duration. Media failures at `plan` have a fixed stage (`acquisition`, `decode`, `decoded_duration_short`) and count as misses for every policy in the planned eligible denominator.
- **Coarse failure:** coarse-two fails (a miss) while uniform-two and exhaustive-three proceed; an unattempted coarse stage leaves coarse-two unattempted.
- **Window outcomes:** any failed selected window fails that policy; otherwise any unattempted selected window leaves it unattempted. This does not depend on window order.
- **Incomplete runs:** any unattempted row removes the point hit rate; only planned-denominator bounds are reported. Paired comparisons use sources attempted under both policies.
- **Logical cost:** fine frames are window seconds / 2; coarse-two adds 150 coarse frames. Totals are reported for completed sources and for all attempted work, including failed coarse stages and windows. Physical charge is not implemented here; the eventual runtime measures it.
- **Bootstrap:** `random.Random` with the fixed seed; the score records the Python version, which must be pinned.
- **Download commands:** checked against the installed `ego4d` 1.7.3 ([CLI receipt](../reports/ego4d-cli-prep-20261027/summary.md)).
  - NLQ annotations ship under benchmark `EM`.
  - The clips use the `clips` dataset with `--video_uid_file`. The CLI refuses unknown or uppercase UIDs instead of silently widening the download.
  - The commands omit `-y`, so the CLI shows its size estimate and asks before downloading.

## Still to settle in the frozen execution protocol

From the independent review; none blocks waiting for access:

- Bind the schema-report hash, tolerance, code and constants in the freeze. Change the mapping tolerance only once, before `prepare`, from aggregate structure under a pre-stated rule (for example, widen only to documented timestamp quantization). Never revisit it after screening counts.
- Bind each acquired clip's media hash and per-window prediction provenance (checkpoint, encoder, request and coarse feature hashes). Today these arrive through operator-supplied plan/lock inputs.
- Rendition: the CLI offers only full-resolution canonical `clips` (no downscaled clip dataset), so pin `clips`, version `v2_1` (the CLI default) and `ego4d==1.7.3`. Confirm from the downloaded clips manifest that its UID column holds clip UIDs before the clip download.
- State the minimum *usable* count after media failures, alongside the 30-eligible floor.
- Define the empty or over-ten-candidate localizer output rule; today such a window must be recorded as failed by the operator.
- Define fail-stop/global-stop semantics, the physical cost charge, the scout caps and the scout's first three sources.
- Document the exclusion list's provenance and any source-family join rule.

## Verification

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B tests/e2e_nlq_study.py --output outputs/nlq-study-QA-NEW --tokenizer-dir vendor/moment_detr/run_on_video/clip
```

Nine process groups, including the review's regression cases (unattempted coarse stage, order-independent window failure, extra plan fields, forged freeze, failure-inclusive cost), on a public-schema synthetic fixture: [receipt](../reports/nlq-study-preparation-20261027/summary.md). The fixture is not Ego4D data and says nothing about eligibility rates, cost or localization quality.

## Order of use once access exists

1. Confirm the executed agreement's permitted uses. Set up credentials yourself outside chat; the CLI uses a named AWS profile.
2. Install the CLI in a separate environment and download **annotations only**. Record the release and file hash.
3. `schema-report` → review aggregate structure → freeze the exact protocol (release, rules above, resource caps, scout).
4. `prepare` → publish the 100-row screening table regardless of later results.
5. Download only the eligible clips listed by `download-plan`; then the separately capped quality-blind scout and finite execution produce the `plan` and `lock` inputs.
6. `score` only after the lock exists.

None of these steps is authorized by this document. Steps 2–6 each need the access, protocol and runtime gates in the proposal.
