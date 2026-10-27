# Next human mechanism study — draft, October 18, 2026

Status: DRAFT. Research design reviewed by Astra on 2026-10-18. Participant availability, source-exclusion manifest and future collection freeze remain PENDING. This document authorizes neither collection nor recruitment. Existing v3 materials and browser progress stay frozen.

If participation continues, finish the preserved v3 feasibility study first. Its six cases per arm remain a descriptive between-query feasibility pilot.

## Prospective screening and selection

Freeze exactly 400 fresh original source videos before screening. Exclude every previously PLANNED source, including failed and unattempted sources, all previous reviews and experiments, and official validation sources. Verify the complete exclusion manifest before collection. Use the released localizer and original candidate construction unchanged; no learned gate fitting.

Screen once, retain failures and unattempted cases, and do not replenish the pool. Define first-correct as original top candidate annotated IoU >=0.5; repairable as top IoU <0.5 with an offered alternative IoU >=0.5; unrepairable as no offered candidate reaching 0.5. These are annotation-defined strata, not hidden intended answers or proof of human answerability.

Select within each stratum by a prospectively frozen deterministic hash ordering: at most 20 repairable, 10 first-correct and 10 unrepairable cases. Require at least 10 repairable cases; otherwise stop. Freeze hash algorithm, seed, source IDs and tie rule before screening. No quota expansion or resampling after seeing outcomes.

## Assignment and masking

Each selected case receives two observations from different people: direct top-result review versus interaction with the original offered alternatives. Plan approximately four participants times twenty study cases, subject to availability and smaller retained strata. No participant sees the same original source twice. Freeze assignment balanced across source and participant before exposure; balance condition order across participants. Keep references, candidate scores, model identity and screening strata hidden. No recruitment is currently authorized.

Primary estimand: interaction minus direct difference in accepted annotated success on repairable cases, conditional on this enriched selected set. An accepted offered interval reaches annotated success at IoU >=0.5; report none and unsure separately without oracle substitution. Report first-correct harm, abstention/uncertainty, clarity, actual questions shown and visible active-page time separately. Preserve original top and human choice as distinct quantities. Treat source and participant dependence explicitly in the frozen analysis plan; do not present the enriched aggregate as population utility. No learned gate fit or post-response metric changes.

## Resource review before execution

Screening estimate: 20–45 minutes and 4–6 GB; estimates are not measurements or permission to run. Initial prospective cap: 30 active minutes and 3 GB memory. The estimated storage/payload scope and enforceable accounting must be specified at the future freeze. Do not collect until prospective caps are reviewed, including what stops at the cap and how failures/unattempted cases are retained. No paid compute, model changes, downloads, UI build or server start occurs in this preparation.
