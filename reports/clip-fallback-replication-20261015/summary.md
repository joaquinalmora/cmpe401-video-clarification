# CLIP-guided third candidate — October15,2026

Scientific status: **complete**; completed 128/128, gains 1, losses 2, net -1. Stop reason: all planned cases attempted.

Three-choice operational coverage: 123/128 → 122/128; net -0.78%, paired source-bootstrap95% interval [-3.91%, +1.56%]. Shared unavailable cases contribute zero hits to each method; completed-pair metrics and failures remain explicit in results.json.

Additional local computation: 0.11%; downloads and model initialization excluded from this ratio.
Original-ten miss rescues: 0. A/B and direct answers are identical. Prespecified advancement gate: **False**.

Exact two-sided paired test: p=1; best IoU improved 9 and worsened 7 cases. Third interval changed in 125/128 completed cases. A small number of discordant cases limits evidence even if a percentile bootstrap interval excludes zero.

This is the single planned exact-method replication. Report its own gate regardless of the pilot; stop this variant after this result, with no further automatic replication or retuning. An interval crossing zero leaves direction uncertain. These sources are prospective to this workflow and may have trained the released upstream model. Coverage does not measure human answerability, harmful switching, effort or human benefit. No policy is promoted or threshold retuned.

[Frozen plan](../../docs/clip-candidate-fallback-replication-plan.md) · [Cached verification](verification.json) · [All paired cases and timing](results.json).

![Paired changes and local computation](paired-results.png)

[Independent source/cache/selector audit](independent-review.md) confirms the failed replication; retain original candidates.
