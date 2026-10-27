# Original-objective readout probe — October 25, 2026

The frozen 32-unit representation can resolve all four diagnostic TRAIN pairs using the original uniform-positive cross-entropy objective. Optimizing only its 96 response-specific output coefficients produced **8/8 hits and 4/4 complete pairs**, in both float64 and float32. The outward Decimal numerical objective-gap upper bound was **0.000259974**, below the prespecified 0.001 threshold. This is a four-source fitting result, not held-out improvement.

The objective was 5.902272994759193; the smallest positive-versus-negative logit margin was 0.190954. The largest absolute coefficient was 22.9297, within the unchanged ±1000 box. No new hidden-layer fit, candidate bank, objective, or target pool was introduced. The original fixed-epoch selector's 3/4 capacity-gate failure remains unchanged. The earlier linear-program witness optimized a different objective and remains separate evidence.

[Independent reconstruction](independent-verification.json) verified the objective, gradient, combination of interval bounds, all eight predictions, 16 source bindings, four input bindings and seven parent bindings. Its [reconstruction program](independent_reconstruction.py) made no optimizer calls or hidden forwards. The numerical certificate is documented floating-point/Decimal evidence, not a formal verified-arithmetic proof or proof of a unique optimal argmax.

The frozen [execution protocol](../../docs/intent-convex-objective-execution-20261025.md) and local run `outputs/intent-convex-objective-main-20261025` preserve the complete artifacts. The run used 2.005 worker seconds, sampled peak RSS 169.902 MB and 242.005/600 charged seconds. Cleanup was clean and unforced; both recorded process identities ended, the ledger is idle and the activation is consumed. No development, confirmation or participant outcomes were accessed.

The subsequent [70/24 internal TRAIN study](../intent-internal-study-20261025/summary.md) stopped before scoring because two larger fitting problems lacked adequate numerical certificates. It does not negate this smaller fitting result or establish generalization.
