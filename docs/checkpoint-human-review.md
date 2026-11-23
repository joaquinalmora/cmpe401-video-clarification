# Preserved human study — recovery checkpoint

This guide applies only to explicitly requested participant review/export analysis. General project continuation starts at [the course handoff](../../HANDOFF.md) and [roadmap](roadmap.md).

`human-comparison-v3` is prepared: three practice and eighteen study cases, six per direct/gap/learned condition. No actual v3 export has been supplied or ingested; browser-only progress may exist. Actual human benefit is unmeasured. The aggregate analyzer **is implemented and tested**; [synthetic analysis verification](../reports/human-v3-analysis-qa-20261018.json). Human participation is optional for model/simulator claims.

## Resume safely

Use the main repository `/Users/joaquinalmora/code/ubc/cmpe401/video-clarification`. Recovery implementation from the old helper worktree was already merged; no merge/cherry-pick is pending. Helper asset directories are shared symlinks, not independent backups. Canonical notes are under `/Users/joaquinalmora/Notes/Tolaria Vault/Courses/CMPE 401`.

Follow [the review guide](human-review-guide.md) for serving, participant use, export validation and analysis. Reuse a matching server after verifying run/revision and owned process identity; old process IDs do not establish liveness. Do not kill an unrelated listener. No current server availability is asserted here.

Preserve the participant's original browser/profile and exact `http://127.0.0.1:4014/` origin. Another hostname/port/profile has separate storage; an empty page there does not establish data loss. Never inspect/reset storage or answer on the participant's behalf. Ordinary recovery does not run prepare/collect/build; rebuilding can change revision/storage keys and invalidate readiness.

## Frozen identities and retained local files

| Item | Identity or location |
| --- | --- |
| Run | `human-comparison-v3` |
| Participant payload revision | `b34cbc29e1feba0fa74d195ad587bb1654c8ba20592474dad2fe2718bf7912b5` |
| Manifest SHA-256 | `816496eed1781b081fe5603d9702ea4fdb1998f576b8075ae72ca4cba04a36e3` |
| Public payload SHA-256 | `f8be6540d3557fb04b1d92267cd86f05f8312a7e29eb79963ab9f44b9a5ba990` |
| Readiness and QA evidence | `reports/human-comparison-v3/preparation.json` and `verification.json` |
| Private predictions, references, conditions | `reports/human-comparison-v3/collection.json`; never serve this file to participants |
| Generated site / public payload | `outputs/human-comparison-v3/site/` / `data.json` |
| Durable collection state | `outputs/human-comparison-v3/collection-state.json` |
| Frozen learned model | `outputs/policy-followup-v2/policy.json` |
| Real videos / features / upstream model | `data/videos/`, `.cache/`, `vendor/moment_detr/` |
| Synthetic browser artifacts | `outputs/human-comparison-v3/fixture-browser-qa/` and `real-browser-qa/` |


Paths above are relative to the main project; assets/state/site are ignored by Git. A fresh clone is not a ready participant study. Preserve raw exports and both the private/public information boundary and frozen source bindings. Missing assets require targeted diagnosis, not silent reset/resampling. [Protocol](human-comparison-v3.md) · [collection recovery](collection-recovery.md).

## Export and interpretation

Use an actual supplied path; never guess that a QA artifact is a human export or search unrelated personal folders. Preserve original bytes and a checksum-named ignored copy under `outputs/human-reviews/`, with hash and source filename. Validate/analyze without `--qa` into a fresh output path using [the guide](human-review-guide.md#validate-and-analyze-an-export). Partial exports remain partial; full completion is three practice/eighteen study cases. Keep practice, abstentions, unknowns and synthetic QA separate. Do not replace responses with ideal answers.

Report question count, choices, unresolved responses and recorded visible-page time under the fixed protocol. Six different cases per condition and a single participant do not support a powered causal superiority claim. Media loading/buffering time is not attention. Earlier human responses and the unresolved all-matches judgment remain unchanged.

## Verification history

Preparation, identity/media audits and isolated QA are indexed by `reports/human-comparison-v3/verification.json`. The October 10 playback repair replaced broken media symlinks with verified matching files; it did not rebuild the payload or access participant storage. Details remain in the [archived course handoff](../../archive/HANDOFF-HISTORY-2026-10-21.md) and ignored `outputs/human-comparison-v3/media-repair-20261010T032003Z/`. Reuse valid checks for unchanged code; [repeat browser QA](human-review-guide.md#repeat-browser-verification) only after relevant changes or a concrete unresolved issue.
