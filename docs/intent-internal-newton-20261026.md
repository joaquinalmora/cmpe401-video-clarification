# Prospective internal TRAIN numerical continuation — October 26, 2026

This is a separately bounded numerical treatment of the two incomplete fits in the [original 70/24 study](../reports/intent-internal-study-20261025/summary.md). Astra reviewed the design on October 26. The user's current “go ahead” continues the previously authorized useful local research. This protocol does not reset, extend or relabel the completed October 25 attempt, whose activation stays consumed and whose outcome remains `optimization_incomplete`.

**This stage cannot score holdout outcomes.** Even if every fit certifies, it ends with fitting artifacts and a numerical report. Prediction generation, a prediction lock, holdout-supervision release, development or confirmation assessment require a separately reviewed prospective stage. No scoring path is implemented here.

## Exact fitting problem and provenance

Retain the original frozen 400-source screening denominator, 94 informative TRAIN sources, source/query/intent choices, failures and no-redraw accounting. Reuse the existing source-hash split: 70 fitting sources/140 episodes and 24 internal holdout sources/48 episodes, with all four representation-training sources forced into fitting. Do not redraw, rebalance, expand or inspect the holdout targets. The internal holdout previously contributed to aggregate coverage audits and is not pristine confirmation. All 38 exposed development and 120 reserved confirmation sources remain excluded.

Use the existing compact feature matrices, candidate banks, fitting supervision, positive-index sets and order. Candidate positives have temporal IoU at least 0.5 with the fitting target, exactly as before. There is no feature extraction, hidden-layer training, encoder/localizer execution or new quality scoring. Features and model inference contain no targets or source/split identifiers. Recheck strict source/clip/query identity through the normalized fitting inputs and parent provenance.

Fit only:

1. The primary three-response, 32-feature readout: 96 coefficients.
2. The common answer-blind readout on the same frozen representation: 32 coefficients.

The blind readout inherits answer-aware representation training and is not an end-to-end answer-free ablation. Reuse the existing 60-coefficient geometry/proposal comparator without fitting; hash-check its coefficients and reconstruct its adequate numerical certificate. Its query-conditioned proposal information and unmatched parameter count remain caveats.

Each incomplete fit starts exactly at its own hash-bound October 25 fitting endpoint. There is no competing zero initialization, restart, endpoint selection, seed grid or statistical hyperparameter search. Preserve the original uniform-positive cross-entropy, equal weighting of all 140 fitting episodes and original-coordinate coefficient bounds ±1000. No regularizer, feature normalization, rank truncation or changed candidate/positive set is introduced.

## Deterministic constrained Newton treatment

For response block r, compute the exact cross-entropy Hessian in centered form:

`H_r = (1 / 140) sum_{i:response(i)=r} sum_c p_ic (h_ic - mu_i)(h_ic - mu_i)^T`.

For the blind model, one block receives all episodes. Conditional blocks are divided by the complete 140-episode denominator, not their response counts. Objective values and gradients use the unchanged original objective.

At each outer iteration, symmetrize the numerical covariance and floor its eigenvalues at `max(1e-12, 1e-10 * largest_eigenvalue)`. This stabilizes the local quadratic step model only. It does not add a penalty to the actual statistical objective or alter the independent certificate.

Solve each bounded quadratic step problem `min_d g^T d + d^T M d / 2`, subject to `-1000-w <= d <= 1000-w`, by a deterministic primal active-set method. Start at feasible displacement zero. Solve the free-coordinate quadratic system with active coordinates fixed, move to the first blocking bound, and activate tied bounds by index. At free stationarity, check lower-bound gradient ≥0 and upper-bound gradient ≤0; release the most violated active bound, breaking ties by index. Limit each block to 512 active-set updates. A limited inner solve may supply a step only if it is finite, strictly feasible and descending. Clipping an unconstrained Newton solution is not the step algorithm.

Globalize against the original cross-entropy with Armijo constant 1e-4, initial step one, halving and at most 40 trials. Verify descent using the actual feasible displacement. If the Newton direction or its line search fails, allow one fixed projected-gradient fallback for that outer iteration: `clip(w - g/L, -1000, 1000) - w`, with `L=max(1e-12, largest Hessian eigenvalue)`. Apply the same line search. If it also fails, stop at the last accepted feasible point. There is no alternate damping schedule chosen from real outcomes.

Per arm: at most 200 outer iterations, 10,000 objective evaluations and 240 optimization seconds. A float64 box-gap estimate ≤0.0005 may stop iteration; it is not sufficient evidence of adequacy. Recompute the unchanged outward-Decimal numerical certificate on the original features, objective and coefficient box. Adequacy still requires its justified arithmetic allowance and gap upper bound ≤0.001. Small steps, solver status or objective stagnation cannot replace this gate. If a cap or numerical failure occurs, preserve the last accepted feasible endpoint and report the certificate honestly.

Retain starting artifact hashes, starting objective/gap, Hessian spectra/conditioning, active-set residuals and status, damping, accepted objectives/steps, fallback counts and final certificate. Certificate arithmetic remains documented numerical evidence, not a formal verified-arithmetic proof or proof of a unique argmax.

## Finite execution and information boundary

The new family cap is **1200 charged seconds**: 300 conservative setup/QA, at most 780 supervised worker seconds, and at least 120 controller/reporting reserve. Each complete fit including certification has a 360-second wall cap; both fit caps leave 60 worker seconds for input loading and geometry reuse checks. Use one heavy worker, two numerical threads, sampled owned-process-tree RSS ≤3,000,000,000 bytes, and a 5,000,000,000-byte disk reserve. No GPU or network is needed.

Prepare and source/input/protocol-freeze first. Execution records a fresh current timezone-aware cutoff, at most 25 minutes away, in a single-use immutable activation. Shared compute locking, identity-bound process supervision, ledgers, sleep-guard cleanup and ending receipts remain required. Existing ledgers, failed synthetic attempts, parent models, inputs and outputs remain byte-identical. Never reset a consumed activation, extend its ceiling or reuse an expired window.

The coordinator can hash parent holdout-supervision files for integrity without parsing their contents. The worker receives only normalized fitting inputs, selected fitting compact features/banks and frozen starting models. Its audit boundary rejects network access, raw model/data caches, unselected outcomes and the actual parent holdout-supervision path; the worker must demonstrate that refusal before fitting. A successful numerical endpoint still creates no heldout predictions or scoring worker.

## Required pre-execution evidence and stopping

Synthetic process checks must independently establish analytical gradient/Hessian agreement and positive-semidefinite centered covariance, correct full-episode/category weighting, known interior and active-bound optima (including active-bound release), constant/duplicate and ill-conditioned features, feasible nonincreasing accepted steps, bounded fallback, timeout/stall behavior, and honest certificates. Full synthetic parent-to-successor execution must show parent preservation, immutable source/input checks, current cutoff and replay refusal, actual holdout-label denial, comparator reuse and absence of scoring.

Run the project's 62 required regressions with bytecode writes disabled; retain repeatable process logs and JSON receipts. Freeze source after relevant checks pass. Any source/input change invalidates that freeze and requires appropriate checks before a fresh execution. Routine engineering does not require another user approval question.

If both new fits and the reused comparator certify, classify this stage only as `certified_fitting_only`. If either new fit does not certify, classify `optimization_incomplete`; a large upper bound does not prove the true gap is large. Missing inputs, changed provenance, resource limits or failed cleanup make execution incomplete. Every outcome ends this stage without automatic restart, holdout release or downstream advancement. Research interpretation and a possible next stage return to Astra review.
