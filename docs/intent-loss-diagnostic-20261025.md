# Prospective no-update TRAIN selector-loss diagnosis — October25,2026

The fixed direct span selector resolved3/4TRAINpairs and failed its4/4gate. Do not advance to70/24training or development/confirmation assessment. Astra independently verified the result and recommends investigating objective alignment without another fit. The failing target[88,102]has63positive proposals, yet the selected[98,100]hasIoU1/7; missing coverage and hard categorical filtering do not explain it.

## Question and immutable inputs

Reuse exactly the same four TRAIN sources/eight episodes, two finalepoch200checkpoints, cachedCLIPfeatures, bank, feature mapping, source/query/clip/answer identity and inference code. Copy hash-verified inputs to a new diagnostic derivative; preserve all original files. No updates, optimizer construction, checkpoint selection, resampling, new representation, epoch/seed/grid change, raw media, pretrained checkpoint/encoder/localizer forward, development/confirmation or participant access.

For each arm and each episode, run **one selector forward**,16total. Require exact reproduction of frozen finalintervals AND rawselectedscores before interpretation. Store every candidate logit and exact bankhash. Use target-free inputs for the forward; separate TRAINlabels enter only analysis afterward. Set evalmode,no_grad,requires_gradFalse; verify parameterstate before/after. Record zerooptimizerupdates explicitly. Workers cannot open parent/mixed/unselected outputs or network; only normalized copied TRAIN inputs and sourcefiles are available.

## Descriptive diagnostics and interpretation

For all16arm-episodes, compute positive count atIoU≥0.5,target-distribution entropy`log(K)`,uniform-positive cross-entropy and excess above`log(K)`,totalpositiveprobability,best-positive minus best-negative logitmargin,exact-target rank,selectedinterval/duration. Emptynegative pools give no margin; absentexacttargets have no exactrank. Complete positive support and all denominators must be retained, not only the failed episode. No new training/generalization endpoint or automatic fitting authorization.

WithKacceptable intervals, a negative tied infinitesimally aboveKuniformpositive logits can win while loss exceeds the ideal by only`log((K+1)/K)`. ForK63,this is0.015748andpositiveprobability approaches63/64=98.4375%. Prove this with an independently specified syntheticprocessfixture. It demonstrates a mathematical top-one weakness, **not that this run exhibits it**. Actual retained scores are needed. Concentrated positive mass and weak wrong argmax would motivate reviewing sharper supervision; broadly poor positive ranking instead motivates optimization/representation diagnosis. Astra must interpret the complete diagnostics before any materially new experiment; no threshold change or automatic extra epochs follows.

## Finite family and reproducibility

Fresh scope,output,source/protocol/test/inputfreeze and consumed-once activation. **120secondstotal=60conservativeQA+atmost30scopedworker/controller+atleast30report/controller**; charge greater actual overhead. CPU2,sampledRSS≤3GB,minimum5GBdisk,currenttimezone-aware cutoff within10minutes (default5). AcceptedDarwinparent-scopedsupervision/sharedcompute lock,cleanending and identityverifiedclosure. Failure remains incomplete, withoutretry/capreset. Current user continuation authority covers this short bounded diagnostic; no additionalavailabilityquestion isneeded.

TestfirstprocessE2E: known high-positive-mass/wrongtoponecase,actualsynthetic checkpoint reload/16forwards/exactoriginalpredictions,zero updates,unchangedstates,allcandidate logits,cachedreconstruction,cleanledger/replay/tamperingrefusals. Required62regressions with-B/two threads beforeproductionfreeze. PreservefailedQA. The siblingtime-seriesPython providespsutilsupervision and videopythonperformsselectorinference under itsunchangedlock. [Shared layout](../../SHARED-REPRODUCTION.md).

From parent implementation directory, fresh output only:

```sh
time-series-benchmark/.venv/bin/python -B video-clarification/tests/e2e_intent_loss_diagnostic.py --output video-clarification/outputs/loss-QA-NEW
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_loss_diagnostic.py prepare --output video-clarification/outputs/loss-diagnostic-NEW
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_loss_diagnostic.py execute --prepared video-clarification/outputs/loss-diagnostic-NEW --instruction 'Current authorized no-update TRAIN checkpoint-loss diagnosis'
time-series-benchmark/.venv/bin/python -B video-clarification/scripts/run_intent_loss_diagnostic.py verify --prepared video-clarification/outputs/loss-diagnostic-NEW
```

Full-logit artifacts/copiedcaches/checkpoints remain ignored local evidence. Exported reports/source/receipts do not supply those assets. Allhistoricalfailedgates and reservedconfirmation/finalboundaries remain intact.
