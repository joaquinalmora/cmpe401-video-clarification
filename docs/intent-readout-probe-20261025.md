# Prospective frozen-representation readout probe — October25,2026

The directselector's fixedcapacitygate remains failed (3/4TRAINpairs). The [no-update diagnosis](../reports/intent-loss-diagnostic-20261025/summary.md) reproduced the failure withpositiveprobability48.1%,CEexcess0.8315 andexact-targetrank16. This does not establish the proposed near-optimal uniform-loss explanation. Astra recommends testing whether the existing frozen representation admits a correct linear readout before changing loss, hidden architecture or schedule.

## One convex TRAIN optimization, not another SGD run

Use the same fourTRAINsources,eightpaired episodes,cachedfeatures,unchangedbank/featureconstruction and finalfeedbackcheckpoint. Freeze all learned32unit hidden features. Optimize **three shared32-dimensional answer-specific vectors**, not per-source vectors. The old shared/readout coefficients combine into exactly this functionclass; response biases cancel within a candidate ranking. No new hiddenlayer,epochs,seeds,SGD,checkpointselection or held-out evaluation.

For every episode, require its **exact-grid target** to outscore everyIoU<0.5candidate by at leastoneunit. Other acceptable candidates may rank above the exact target. Minimize totalcoefficientL1norm via auxiliaryabsolute-valuevariables. This sufficient condition gives an independently checkable training-capacity witness. Infeasibility is only for this stronger exact-target condition; it does not prove that no acceptable candidate could win. A solution does not replace the failed3/4result, justifydevelopment, or demonstrate generalization.

Solve once withSciPy1.18.1HiGHSdual-simplex,60secondssolverlimit,threads2,parallel`off`,presolveon,primal/dualfeasibilitytolerance1e-7. Verify nativeoption set/get before freezing; record actual solverwarnings/status/iterations. No alternative formulation,retry,limitextension or norm-bound search. A time/iterationlimit retains no certificate. Check everyfloat64constraint to margin≥1−1e-6,afterfloat32conversion to≥0.99,and maximumabsolute coefficient≤1000. Record L1/maxnorms and all residuals; larger/numericallyfragile coefficients are not a practical verifiedwitness. Recheck with the actualTorchfloat32readout. Targets enter constraintconstruction only, after target-free frozenhiddenfeatures are materialized. No labels enter hiddeninference.

Retain allfourhiddenmatrices,completeeightcaseconstraintmembership,solverweights/status/warnings,allbankhashes,oldpredictionreproduction andallnewtoponeintervals if a solution is returned. A verifiedwitness requires8/8hits and4/4pairs, but remains explanatory trainingoptimization; no primarygate is retroactively changed. Preserveoriginal hidden/checkpoint bytes and use newly allocated readout arrays. No raw media,encoder/localizer forwards,development/confirmation/participant/network access.

## Finite family and preparation

Fresh output/protocol/source/inputfreeze and single-useactivation. **600secondsmaximum=180conservativeQA+atmost360scopedworker/controller+atleast60report/controller**. Solveritself≤60seconds; largeractualoverheadmustbecharged. CPU2,sampledRSS≤3GB,5GBdiskreserve,exclusivecompute lock,acceptedDarwinparent-scopedworker/cleanup. Currentcutoff defaults to15minuteswithin20minutes of activation; no oldactivation/capreset. Currentuserauthorization covers worthwhile short reviewed stages; no repeated availability question needed.

The existing videoenvironment containsSciPy1.18.1 as an additional package outside itsmainlock. Bind itsnativeHiGHSlibrary andwrapperbytes plusversion beforeexecution. [Additive readout lock](../requirements-readout.lock.txt) pinsNumPy2.5.3/SciPy1.18.1 for independentsetup afterthemainlock; no environment installation/change is performed here. Existingfreshmain28pinreceipt does not verify this optionalextra or fullretraining. Supervisor stilluses siblingtime-series`psutil`, workerusesvideoTorch/SciPy. [Shared layout](../../SHARED-REPRODUCTION.md).

TestfirstprocessE2E covers analytically feasibleconditionalvectors(L1minimum2),contradictoryanswer-zeroedconstraints,identicalfeaturesinfeasibility,actualnative solverlimit,threadcontrols,float64/float32witnessverification,actualsyntheticcheckpoint/frozenfeaturepipeline,source/episodecount,zeroSGD andsingle-useledger. Reuse strictpairedTRAINinputvalidation and originalinformation-boundaryprocesschecks. Run62requiredregressions with-B/two threads beforefreeze. PreserveallfailedQA. Productionneveropensdevelopment/confirmation.

From parent implementation directory, fresh outputs:

```sh
time-series-benchmark/.venv/bin/python -B video-clarification/tests/e2e_intent_readout_probe.py --output video-clarification/outputs/readout-QA-NEW
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_readout_probe.py prepare --output video-clarification/outputs/readout-probe-NEW
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_readout_probe.py execute --prepared video-clarification/outputs/readout-probe-NEW --instruction 'Current authorized finite TRAINreadoutoptimizationprobe'
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_readout_probe.py verify --prepared video-clarification/outputs/readout-probe-NEW
```

A valid result permits researchinterpretation and preparation of a materiallynew optimization/objective study. It never authorizes70/24training,development orconfirmation automatically. Rawfeature/weight/ledgerassetsremainignoredlocalinputs; sourceexport is notassetcomplete reproduction.
