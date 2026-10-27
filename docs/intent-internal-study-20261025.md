# Prospective70/24 internal TRAIN generalization study — October25,2026

Astra reviewed this finite next study after optimization of the originaluniform-positive objective resolved allfour tinyTRAINpairs on frozenfeatures, with numericalgap≤0.001. The original200epoch3/4capacitygate remainsfailed; neither thisnewstudy noritspossiblepass replaces that result or opensdevelopment/confirmation. User priority is furtherfree-form video research; time-series/YOLOcycles may remaincomplete.

## Immutable cohort and split

Retain the original94informativeTRAINsources/188paired episodes,400-source screening denominator,alloriginalsource/query/intent choices andfailure/no-redrawaccounting. Force the fourrepresentation-training sources into fitting. SHA256-rank remaining90sources by UTF8`cmpe401-intent-internal-20261025-v1|<source_video_id>`,then sourceID; first24areinternalholdout,remaining66plusforcedfourfit. Preserveoriginalplanorder withinpartitions. Freeze source lists/hash before featureprocessing. No stratification,redraw,replacement,categorybalancing orsuccess-basedselection. This is an **internal TRAIN holdout**: aggregatecandidatecoverageaudits have alreadyuseditsannotations; it is notpristineconfirmation.

Allthreeanswercategories must occur inbothpartitions. Missinginput,failedfeatureconstruction,uncoverablefittingtarget ormissingprescribedprediction makes execution incomplete withoutdropping/replacingthesource. All38exposeddevelopment and120confirmation sources remainexcluded. Parent normalizes onlyselectedTRAINprovenance from historicalmixed inventories withoutscoringotherrows.

## Frozen information and three learners

Use the exact finalfeedbackhiddenlayer from the completedfour-source spanstudy,fullyfrozen,originaltenproposals plus the fixedtwo-secondbank,unchangeduniformduration-binfeaturemapping,query/candidate/shown features and source/clip/query identity. No encoder/localizer orhiddenrefitting. Extractfeaturesonesourceatatime; retain only compacthidden/geometryarrays aftereachsource. IDs/targets/splitlabels neverenterfeatures. Source-input-clip-query/cache/oldcrop/representation/projection provenance is hash-bound; target-bearing fields/nonfinitevalues/changedcounts are refused.

1. **Primary:** frozen32unitrepresentation,three sharedanswer-specificvectors,96coefficients.
2. **Answer-blind readout:** exactlysamehiddenfeatures,one common32coefficientvectorfor everyanswer. Bothinherit the sameanswer-awarefour-source representationtraining; this is notanend-to-end answer-free ablation.
3. **Geometry/proposal comparator:**20deterministicfeatures,fournormalizedendpoints x=(candidatea,b,showna,b),tenproducts x_i*x_j(i≤j),relationbits[earlier,later,overlap],originalscore/presence/inverserank. No constant,fittedscaler,CLIPfeatures orhiddenlearning. Threevectors give60coefficients. Proposalcoordinates/scores remainquery-conditioned; donotcallthispuregeometry orparameter-matchedcausalablation.

Allthreeuse originaluniform-positive cross-entropy,equalweight over140fittingepisodes,box±1000,zero initialization. OneL-BFGS-Binvocationpermethod: maxiter2000,maxfun10000,maxls40,ftol1e-15,gtol1e-12. Optimization≤210seconds,wholefitincludingcertificate≤300seconds. No seedgrid,checkpointselection,regularization,normalizationchange oralternativeobjective. Retain fixedfinalfeasiblepoint and≤0.001numericalconvexgapcriterion with independentlyrecomputedoutwardDecimalobjective/gradient/errorbudget. Extenddeclarednumericaldomainprospectivelyto140episodes in a **new** implementation; allhistoricalenginesremainunchanged. Anyinadequatefitcertificate stopsbeforeholdoutsupervisionopens.

## Four equally informed cheap controls

Originalranking,unchangedcategoricalfilter,historicalfrozencrop-relocalization/pooling,andproperCLIP-latticeselection. Retain oldcropcache/predictionprovenanceandpoolingsemantics; no newcropinference. CLIPuseslastcachedEOTtoken@frozen`text_projection`,normalized; visualtokensarepooledbyinterval/bin-overlap thennormalizedbeforecosine. Selecthighestcosineanswer-compatiblebankinterval withbankorderties; emptysupportfallsbacktooriginalrankone. This is notmean-token cosine orunnormalizedaveragedframecosine. Reuse the savedprojection from`outputs/clip-fallback-replication-20261015/text-projection.npy`,SHA256`c17206334739eff3138ddeee884b0478fd70b7f744a0f9395d3d5bdb140400d9`,boundtoitsoriginalresult/config/controlmetadata. No CLIPcheckpointloadorencoderforwardisneeded. Allmethodsuseoriginalquery/shown/answeravailability; publicfrozenprojectionaddsnoannotationinformation.

## Model/prediction lock before labels

Trainingworker receives only140fittinglabels,alltarget-free methodinputs,caches,andfrozenassets. It is explicitly deniedthe24-source supervisionfile and allunselected/mixedoutcomes. Retain anactualdenialcheckbeforefitting. Afterallthreefitscertify, save/hashallmodelcoefficients/certificates andeverymethod's48holdoutpredictions atfloat64/float32; saveprimarypaired-answer-swappedpredictions. Fourcheapcontrolpredictionsarecommonacrossprecisions. Write an immutablemodel/predictionlock. Onlythencan a separate,model-free scoringworker receive48holdoutlabels. Parentrechecks allfrozenbindings/certificates/lockbeforelaunchingthatworker. No labeldrivenmodel/baseline/representation/hyperparameterselectionafterward.

## Prospective scoring and progression

ComputeIoU≥0.5hits,meanIoU,completepairs,per-responseoutcomes,harmtooriginallycorrectandcomparator-correctepisodes andruntime. DefineB asstrongestsinglecomparator byhits,thenmeanIoU,thenfixedorder[original,filter,crop,CLIP,answer-blind,geometry]. No per-episodeoracle.

Require allcategories/accounting; **atleast10of24sourcesretainanyerrorunderB**; primaryhits≥H_B+ceil(0.2*(48−H_B)); primarymeanIoU≥B; truthfulprimary≥swappedprimary+3hits. Applybothfloat64/float32. Differences in comparatoridentity,primary/B/swappedhitcounts orconditionoutcomes makeprogressioninconclusive. Bothprecisiongatesmustpass. A comparatorceiling/insufficientheadroom ends thisextensionwithoutredraw. Keep allnegative/inconclusiveoutcomes; no automaticfollow-upfit.

Fixeddescriptivebootstrap:10000source-pairedresamples,seed811,originalholdoutorder,bothepisodesintact. Keep the globallyselectedBfixedinsidebootstrap; intervals are exploratory/postselectiondescriptions,notstronggeneralizationproof. Passingpermitsresearchreview,notautomatic38-source developmentassessmentor120-sourceconfirmation. No assessmentboundary isreopened bythisprotocol.

## Resources, verification and commands

Fresh1800secondfamily:300conservativeQA,atmost1380worker/controller,atleast120report/controller. Featurephase≤180seconds;eachof3fits≤300includingcertificate;prediction/scoring≤120. One trainingworkerwindow≤1260plusseparatescoringworker≤120. Independentlyrecheckingcertificatesiscontroller/reportingwork;chargegreateractualoverhead. CPU2,sampledRSS≤3GB,5GBdiskreserve,oneexclusivecompute lock,acceptedDarwinparent-scopedsupervision,currenttimezone-awarecutoff(default35minutes,within45atactivation),single-useactivation. No retries,resetsorextensions. Currentall-needed-time userauthoritycovers thisreviewedfinitecachedstage; noavailabilityquestionismissing.

Test-firstprocessE2E exerciseshashsplit/forcedfour/sourceisolation,allthreelearners,140episodecertificates,correctprojectedCLIP/20geometryfeatures,actualholdout-accessdenial,immutablepredictionlock,failedcertificatebeforelabelscoring,known48episodegatearithmetic/precisiondisagreement,pairedbootstrap,replay/tamperingandcleandenominators. Run62projectregressions with-B/twothreads beforefreeze. Optional[readoutlock](../requirements-readout.lock.txt) and[sharedlayout](../../SHARED-REPRODUCTION.md)apply;mainlocks/environmentsunchanged. Freshoptionalinstallation/fullretrainingremainunverified. Rawcaches,compactmatrices,models,ledgers andpredictionlocksremainignoredlocalassets.

The full integration fixture uses two prespecified synthetic intervals for well-conditioned analytic readout fits; it never changes the real dense bank. Separate feature process tests cover complete bank construction, projected CLIP, fractional pooling and geometry. Failed synthetic attempts and their source-before-fix snapshots are retained. Worker transport status is `complete` when execution finishes; its separate outcome records certificate/support refusal or locked predictions.

```sh
# Parentimplementationdirectory,freshoutputs only.
time-series-benchmark/.venv/bin/python -B video-clarification/tests/e2e_intent_internal_study.py --output video-clarification/outputs/internal-QA-NEW
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_internal_study.py prepare --output video-clarification/outputs/internal-study-NEW
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_internal_study.py execute --prepared video-clarification/outputs/internal-study-NEW --instruction 'Current authorized finite70/24internalTRAINstudy'
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_internal_study.py verify --prepared video-clarification/outputs/internal-study-NEW
```
