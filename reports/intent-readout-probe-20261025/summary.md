# Frozen-hidden readout capacity witness — October25,2026

**A separately optimized linear readout resolves allfourTRAINpairs on the unchanged learned representation. This is a capacity witness, not held-out improvement or a replacement for the earlier failed3/4gate.** All8TRAINtargets are selected correctly with three sharedanswer-specific32dimensionalvectors, rather than per-source parameters.

One convexL1-minimization solve imposed20,646inequalities: each exact-gridtarget must outrank everyIoU<0.5candidate by oneunit. Other acceptable intervals may rankhigher. HiGHSreportedoptimality after96iterations. CoefficientL1norm2193.287888,maxabsolute467.326647 (below the prespecified1000ceiling). Everyinequality was [independently checked](independent-verification.json): minimumfloat64margin0.9999999999996; float32/actualTorchreadoutmargin0.999923706≥0.99. Thus the existing frozen32unitfeatures support complete TRAIN separation under this sufficient condition.

The originalshared+responseoutputweights can represent these three vectors. The priortrainingprocedure's3/4result was therefore not an unavoidable capacity limit of these frozenfeatures on thesefourexamples. The probe changed the objective and optimizer simultaneously, so it does not distinguish optimization failure from objective/ranking misalignment. It establishes neither stability on newdata nor generalization. The capacitygate remainsfailed and no70/24study,developmentcomparison orconfirmation followed.

## Execution deviation and corrected future solver

**The frozen run has a documented protocoldeviation:** SciPy1.18.1`linprog` forwarded the requested`parallel='off'`, but its bridge rejected that value and used defaultparallelmode. The accepted`threads=2`setting and two-thread numericalenvironment remained in place. Original warnings,sourcefreeze,ending andactivation are preserved. Do not relabel the run as exactprotocolcompliance. The independently verified feasibleinequalities do not depend on the solver's parallelstrategy.

A **new future-only nativebridge** in[ intent_readout_native.py](../../src/clarify_video/intent_readout_native.py) bypasses the coercion. It verifies options on the same nativeHiGHSinstance before/after model loading and solving. [Four synthetic process cases](native-solver-e2e.json) passed with exactthreads2/paralleloff/timelimit and noignoredoptionwarnings;[62regressions](native-solver-regression.json)passed. No realstudywasrerun and frozenoriginalsourcesareunchanged. SciPy1.18.1/HiGHS1.12.0andnativebinarySHA are recorded. The [additive solver lock](../../requirements-readout.lock.txt) is separate from the previouslyverifiedmainlock; no installationchanged and freshoptionalinstallation remainsunverified.

## Evidence and resources

[Independentverifier](independent_reconstruction.py) checks allinequalities,source/input/parenthashes,source-paircoverage andendedprocessidentities without model forwards orsolving. L1optimality is solver-reported; feasibility was independentlycertified. It requires ignoredlocalhiddenarrays/weights/runartifacts and writes a freshreceipt; preserve the existingreceipt when reproducing.

[Completion](completion.json):fourfrozenhiddenforwards,eightoriginalreadouts,eightoptimizedreadouts,oneTRAINlinear-programoptimization,zeroSGDupdates andzeroencoder/localizerforwards.1.581worker/controller seconds,543.932MBpeak sampledRSS,241.581/600chargedseconds including180QAand60reportreserve. Cleanunforcedcleanup,idleledger,activationconsumed;bothrecordedownedidentitiesended. [Eight process E2E checks](e2e.json) and[62regressions](regression.json)passed beforefreeze. [Prospectiveprotocol](../../docs/intent-readout-probe-20261025.md). Rawhiddenmatrices,constraintmembership,weightsandlogsremainignoredlocalassets.

Nextresearchquestion: optimize the originaluniform-positive cross-entropy on thissamefrozenrepresentation with a separatelycertified convexoptimalitygap. Only a newprospectiveprotocol/testedimplementation may activate that study. No furtherexperiment is alreadyrunning.
