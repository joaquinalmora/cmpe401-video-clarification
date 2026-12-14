# Portfolio objective — October26,2026

The user's goal is a genuinely impressive résumé project: distinctive, technically deep and defensible in an interview. It should support **ML/research engineering and software/systems engineering equally**. Course deliverables and a completed experimental stage are narrower checkpoints; neither alone establishes this portfolio objective.

The [October 27–December 13 timeline](../docs/portfolio-timeline-20261027.md) now defines delivery milestones, acceptance evidence and automatic successors. M0 is verified; M1 first-use engineering is next. The next substantive technical capability is bounded coarse-to-fine long-video search, starting at 300 seconds under a separate reviewed coordinator contract. Do not interpret a completed report or experiment as completion of this broader goal.

## Centerpiece

An end-to-end local interactive video-search system, centered on this question:

> When should feedback rerank existing moments, and when should the system spend its compute budget searching again?

This system/research focus now has a working studio, real-model operational demonstrations and replayable traces. Its fixed quality/cost comparison is now complete and independently verified. Interactive video refinement already exists, including [FuzzySeek, IUI2026](https://doi.org/10.1145/3742413.3789095). Distinctiveness comes from the implemented mechanisms, constraints, evidence and explanation; no algorithmic novelty or measured improvement follows from the demonstrations.

Astra approved this portfolio direction with an important boundary: the existing question-value core reasons over a **fixed candidate set**. It cannot estimate the value of running retrieval again or detect that a target is absent. Keep ask/skip and post-answer recovery routing separate. The first recovery router should be an explicit bounded heuristic, such as one crop search when no existing candidate is compatible, evaluated against filtering and always-search. It is not an optimal learned compute policy. Compatible-but-wrong candidates remain essential failure cases. The concrete centerpiece is feedback-driven retrieval that can recover beyond its first candidate list, with reproducible cost/quality evidence; that capability is to be implemented and measured.

The current project has substantial experimental and numerical depth, strong controls, explicit resource supervision and reproducibility work. Its negative results identify concrete design problems. The local studio now connects supported video/query inputs to a playable result and one optional correction. The verified comparison and reconciled six-page paper/six-slide talk are prepared. They are M0 evidence. First-use engineering, the new capability and its fair evaluation, visible trace comparison and final delivery follow the timeline. Human authorship review and a walkthrough the author can explain, rehearse and record remain necessary alongside that work. The historical six-case human-review pilot remains separate; its participant workflow/storage must stay untouched.

## Acceptance bar

| Evidence | Required demonstrable behavior |
| --- | --- |
| End-to-end use | A supported local video and text query produce a playable timestamped result; one actual clarification can revise it through the same runtime |
| Owned technical mechanism | Explicit prediction-only routing between existing candidate selection and bounded feedback-directed search; question and recovery costs exposed as assumptions/limits, not calibrated confidence |
| Systems depth | Finite worker/resource ownership, cancellation/failure behavior, separated model adapter and decision logic, reproducible session replay and artifact-producing process checks |
| ML depth | Original retrieval, categorical filtering and always-search controls with equal information; outcome/latency/memory/call-count accounting; negative and coverage-limited cases retained |
| Honest evaluation | Synthetic fixtures establish functionality; real inference establishes operational behavior; any quality/generalization claim needs its own prospectively reviewed evaluation. No stage substitutes for another |
| Presentation | A short demonstrable workflow, legible architecture and focused technical write-up that the user can explain and defend; résumé metrics come only from completed measurements |

Do not add databases, distributed services, agent orchestration or infrastructure merely to expand the stack. Reuse existing candidate/filter/crop behavior where appropriate. The question-value audit explains assumptions; it does not supply calibrated live-user probabilities or a successful learned policy.

## Original implementation milestone — now verified as M0

The separate session engine and bounded recovery adapter now exercise initial-result→one-reply→revised-result→replay, including unsure, unavailable compatible candidates, budget exhaustion, failure and cancellation. Labels, future replies and source evaluation annotations stay outside method inputs. Synthetic fixtures and real operational demonstrations remain distinct evidence. Preserve the verified engine rather than restarting this milestone; the next work is specified in the timeline.

The real localizer and user-facing studio are integrated. For the new capability, inspect the existing runtime rather than silently changing frozen scientific implementations. Establish a fresh finite execution scope before real processing; do not reuse an expired cutoff or consumed activation. No new fit is justified merely by the résumé objective.

## Evidence boundaries that persist

Preserve the400-source plan and every historical failure/no-redraw disposition. The failed learned-readout family,24-source internal assessment,38development and120confirmation sources cannot become a fresh tuning/evaluation set. Do not enlarge or redraw an existing pool to rescue a headline. A materially different later evaluation needs an explicit design; the current direction does not authorize confirmation scoring, participants, browser storage or new data collection. No claim of video-level event absence follows from missing candidate support.

Time-series and YOLO remain experimentally complete. Existing papers, slides and verified source packages remain dated candidates and are preserved. This portfolio brief postdates the895-file question-value package. No commit, publication, submission or external contact is authorized.


## Current acceptance checkpoint

The [studio pipeline](../reports/video-studio-20261026/summary.md), [actual generated-fixture browser checks](../reports/studio-browser-fix-20261026/summary.md) and [fixed natural-video demonstration](../reports/video-studio-natural-20261026/summary.md) now supply working-system evidence. Owned session routing, bounded lifecycle, strict provenance and four-policy replay are implemented. Prediction-only natural traces are included for source-clone replay without media/weights. The original résumé objective remains the bar; these milestones do not establish full readiness by themselves.

The [fixed70/140routing comparison](../reports/studio-routing-20261027/summary.md) is complete: filtering83hits, conditional83, always79, with207actualcold requests,1.581GBsampledpeak and560portable model-free replays. The heuristic adds no hit; zero conditional harms is structural. This supplies honest systems/ML evidence, without held-out or human-benefit claims. The [current six-page paper](../output/pdf/bounded-feedback-recovery-20261027.pdf), [six slides](../output/pdf/studio-routing-presentation-20261027.pdf), [370-word narration](../docs/studio-presentation-script-20261027.md), [walkthrough](../docs/portfolio-walkthrough-draft.md) and [candidate résumé wording](portfolio-description.md) are prepared. Final author review, timed rehearsal and recording remain for these candidates. They do not replace the M1–M6 implementation/evaluation sequence in the timeline. Astra recommends no automatic further computation on this fixed cohort; the new long-video direction needs its own design and current execution scope.
