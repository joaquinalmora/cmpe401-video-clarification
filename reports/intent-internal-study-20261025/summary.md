# Internal TRAIN study: optimization incomplete — October25,2026

**The real70/24study stopped at its prespecified optimization-certificate gate. Generalization remains unassessed.** No holdout prediction lock or scoringworker was created; the24-source supervision was not released to training/evaluation. All38development and120confirmation sources remain excluded.

The fixed source hash split retained70fitting sources/140episodes and24internalholdout sources/48episodes, forcingallfourrepresentation-training sources into fitting. This holdout is inside the originalTRAINcohort and its annotations were previouslyused in aggregatecoverageaudits; it is notpristineconfirmation. All94sources were feature-processed without replacements; representationweights remained unchanged.

| Readout | Coefficients | Iterations | Numerical gap upper bound | Adequate≤0.001? |
| --- | ---: | ---: | ---: | --- |
| Primary, response-conditioned frozen features |96|2000(limit)|0.475535|No|
| Answer-blind, same frozen features |32|2000(limit)|0.142864|No|
| Geometry/proposal comparator |60|483|0.000081151|Yes|

These are upperbounds, not measured suboptimalities. Failure to certify the firsttwofits does not establish that their actualgaps exceed0.001, nor does it establish poorheldoutaccuracy. Both exhausted the fixed2000iterationceiling. No iterationextension, newinitialization orchangedthreshold followed. Geometry met the numericalcriterion. [Fit metadata](fit-summary.json) preserves solverstatus,objective,certificate andtiming.

The earlier [four-source convex study](../intent-convex-objective-20261025/independent-verification.json) remains a valid separate result: originaluniform-positiveobjective,8/8TRAINhits,4/4pairs,numericalgap0.000260. It is not a generalization result and does not replace the original3/4failure.

## Verification and closure

[Nine full process checks](e2e.json) passed after two retained syntheticintegration failures exposed a worker progress-log dependency and a worker-status contract mismatch. Individual feature(11),metadata-input(12),optimizer-math(5) process checks also passed, as did[62requiredregressions](regression.json). Syntheticintegration uses a declared compactbank; densebank/projection/geometry behavior is separately process-tested.

[Binding verification](binding-verification.json) rechecked all frozen source,training/scoringinput andparentprovenance hashes without parsingholdouttargets. [Closure](closure.json) verified allthreeworker/controller/sleepguardidentities ended byPIDandcreationtime; nosignals were sent.

[Completion](completion.json):102.178worker/controllerseconds,1.195GBpeak sampledRSS,522.178/1800chargedseconds including300QA and120reportreserve;CPU2,cleanunforcedcleanup,idleledger,consumedactivation. There is no activefollow-upjob. No encoder/localizerforward,newhiddenfit,development/confirmation orparticipant access occurred. The frozenhiddenlayer ran once on eachof94sourcefeature sets; three readouts were optimized on140fittingepisodes.

## Next research question

[Astra review](interpretation-review.json) recommends preparing a deterministicbox-constrained second-order solver: the exactreadoutHessian is a probability-weighted featurecovariance, with only32coefficients perresponseblock. Diagnose conditioning,flatdirections andactivebounds using fittingdata only. Preserve the objective,features,box,certificatecriterion andsource split; anycoordinatescaling must transformboundsequivalently. Reuse thevalidgeometryfit and retainboth incompleteattempts. A newprotocol,syntheticill-conditioning tests,sourcefreezeandactivation are required before anyfurther optimization. No automaticrestart,iterationextension orholdoutrelease.

[Original prospectiveprotocol](../../docs/intent-internal-study-20261025.md) remains unchanged. Raw compactfeatures,modelcoefficients,predictions/ledgers andcopiedinputs remain ignoredlocalassets; sourceexport does not provide anasset-complete reproduction.

Subsequent checkpoint: the [October 26 locked internal assessment](../intent-internal-assessment-20261026/summary.md) completed and failed performance gates. This earlier stage’s numerical result and historical classification remain unchanged.
