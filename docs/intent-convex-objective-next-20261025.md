# Next research design: convex optimization of the original objective

Status: Astra-reviewed research question; implementation, process E2E, exact numerical criteria, protocol freeze and a new activation are still required. No experiment is running.

The [readout witness](../reports/intent-readout-probe-20261025/summary.md) establishes complete TRAIN capacity of the final hidden representation. It changes both optimization and objective relative to the failed uniform-positive run. The next question is whether optimizing the **original uniform-positive cross-entropy**, on those same frozen hidden features, can recover all four pairs. This isolates a useful uncertainty without another architecture guess.

Retain the same eight TRAIN episodes, banks, hidden matrices and three shared answer-specific vectors. Keep all coefficients in the already declared box |w_j|≤1000. Use equal episode weighting and the original uniform distribution over every IoU≥0.5 candidate. Reuse the retained hidden matrices and existing LP witness; no encoder/hidden refitting and no repeated LP solve.

For a convex differentiable objective f on this box, a useful certificate is the first-order gap G(w)=∇f(w)·w+1000||∇f(w)||₁. Convexity gives f(w)−G(w)≤min_v f(v)≤f(w), so G bounds suboptimality. Independently reconstruct objective/gradient and the bound, including a stated numerical tolerance; a solver success flag alone is insufficient. The eventual protocol must fix initialization, solver, iteration/runtime limits, coefficient bounds and the acceptable certificate precision **before** real optimization. Test the bound against an analytically solved synthetic convex case and verify full denominators/information boundaries.

A certified optimum with 4/4 pairs would support readout optimization as an explanation on these TRAIN examples. A certified optimum retaining errors would support objective/ranking misalignment within this frozen representation and coefficient box. Failure to obtain an adequate certificate is inconclusive. Preserve the original failed 3/4 gate in every outcome; no automatic solver, epoch, seed or architecture expansion follows.

The 70/24 internal study, exploratory exposed-development comparison and all confirmation work remain unactivated. Future broader learning needs a separate prospective design with the previously specified cheap controls, answer-zeroed comparison and geometry-only ablation. User priority remains free-form video research; the time-series and YOLO experimental cycles can remain complete.
