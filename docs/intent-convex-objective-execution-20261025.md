# Prospective convex original-objective readout study — October25,2026

Astra reviewed this question and numerical-interpretation requirements after the verified frozen-representation8/8TRAINwitness. The original200epoch3/4gate remainsfailed. This study isolates optimization treatment while preserving the **original uniform-positive cross-entropy**, finalhiddenfeatures, intervalbank and sameeightTRAINepisodes. No encoder/hiddenrefitting,regularization,auxiliaryloss,newinitializationsearch or alternativeobjective. The earlierLPwitness is retained as an alternative-objective comparison and is not solved again.

## Fixed optimization and endpoint

Optimize only three shared32-dimensionalanswer-specificvectors (96coefficients), box|w_j|≤1000. Use zero initialization and equal1/8episodeweights. For each episode, positives are everyfixedbankinterval withIoU≥0.5; objective is log-sum-exp ofallcandidate scores minusmeanpositive score. Preserve allfourTRAINsources,source/clip/query/answeridentity,targets andcandidateordering. Featureconstruction has alreadyoccurred without labels; targets enter only the objective/scorer. No per-sourcevectors,feature/score normalizationchange,hiddenupdates or checkpointselection.

One deterministicSciPy1.18.1L-BFGS-B invocation: maxiter1000,maxfun5000,maxls40,ftol1e-15,gtol1e-12,60secondoptimizationlimit. Keep the final returned feasible point. A time limit retains the last feasible evaluated point, never the best hit count; no retry or parameter change. Solverstatus/successisnotanoptimizationcertificate. Retain allcoefficients,objective/gradient,fullscores,float64/float32intervals,hits,sourcepairs,positive/negative logitANDprobability margins,andallsolver/accounting metadata. The endpoint is fixed regardlessofdirection.

## Independent numerical certificate

ForconvexF,gradientg,feasiblew andboxradiusB1000, convexity gives F(w)−F*≤g·w+B||g||₁. Independently recompute the same equal-eight-episode objective/gradient using exact`Decimal.from_float` inputs,60digit outward arithmetic,stablelog-sum-exp,and widenedexp/lnbounds. Freeze the supported numerical domain (nonnegativeReLUfeatures≤100,dimension≤32,candidates≤2860,episodes≤8) before arithmetic; out-of-domaininput makes thisdiagnosisincomplete rather than silently changingmethod.

Retain objective/gradient intervals,strictboxfeasibility,and explicit scalar/gradienterrorbounds. GradientL1errorη contributes at most2Bη to the gapuncertainty. The1e-7allowance must be justified by calculatedintervalerrors; precisiondigitsaloneareinsufficient. Use the conservative calculatedgapupperbound plus1e-7; call itadequate only if the bound≤1e-3nats/episode and allowance/feasibility checks pass. This is a **numericalcertificate**, not an unqualified formalproof. No tightertolerance orsolverextensionafteroutcomes.

Adequateoptimization plus4/4pairssupports an optimization explanation on thesefrozenTRAINfeatures. Adequateoptimization withremainingerrors means **an adequately optimized endpoint still makes errors**, supporting objective-alignment investigation; a1e-3objectivegap doesnotproveeveryoptimumhasthesameargmax. Retain margins and flag precision-dependenthitoutcomesasinconclusiveforpredictioninterpretation. No adequatecertificate meansinconclusive, evenifsolverclaimsconvergence. Limits may still yield anadequatecertificate; neverpromotetheirsuccessflag. Neither outcome retroactivelychanges thefailedgate oropens70/24training,developmentorconfirmation.

## Scope, verification and resource family

Read only a new hash-verified derivative of the retained fourhiddenmatrices,banks,TRAINmethodinputs/supervision and existingLPwitness. No rawmedia,caches,pretrainedcheckpoint,encoder/localizer/hidden forwards,participants,browserstorage,development/confirmation ornetwork. Forward scoring and analyticgradient evaluations are readoutoptimization; report them honestly, with zeroSGD and zerohiddenforwards. All oldgates,protocols,activationsandcutoffs remainuntouched.

Fresh600secondfamily:180conservativeQA+atmost360scopedworker/controller+atleast60report/controller,includingindependentcertificatework. Optimizationitself≤60seconds. CPU2,sampledRSS≤3GB,5GBdiskreserve,exclusivecompute lock,acceptedDarwinparent-scopedsupervision/cleanclosure. Fresh currentcutoffdefault15minutes,within20minutes onactivation. Charge greateractualoverhead; neverresetcapsorconsumedactivations. Currentuserauthority covers worthwhile shortreviewedstages; no repeatedavailabilityquestionisneeded.

Test-firstprocessE2E: analyticallyknownuniformoptimumlog2,boundednonzerogradientoptimumlog(1+exp−2),conflictinganswerzeroedoptimumlog2,finite-differencegradientandintervalbounds,actualscopedoptimization/certificate/completeeight-episodecounts,precisionstability,replayandartifactintegrity. The optional[NumPy/SciPylock](../requirements-readout.lock.txt) applies; bind actualL-BFGS-Bnativebinary/version in addition to source. No installationchanges. Supervisoruses siblingtime-series`psutil`,workerusesvideopython. Freshoptionalinstallation/remotefullretrainingremainunverified.

```sh
# From parent implementationdirectory; use freshoutputnames.
time-series-benchmark/.venv/bin/python -B video-clarification/tests/e2e_intent_convex_objective.py --output video-clarification/outputs/convex-QA-NEW
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_convex_objective.py prepare --output video-clarification/outputs/convex-objective-NEW
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_convex_objective.py execute --prepared video-clarification/outputs/convex-objective-NEW --instruction 'Current authorized finite original-objective TRAINreadoutoptimization'
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_convex_objective.py verify --prepared video-clarification/outputs/convex-objective-NEW
```

Aftercompletion,Astrareviewsinterpretation andthe nextusefulquestion. No follow-upfitisautomaticallyactivated. Rawhidden/scores/ledgers remainignoredlocalassets; sourceexportisnotassetcomplete reproduction.
