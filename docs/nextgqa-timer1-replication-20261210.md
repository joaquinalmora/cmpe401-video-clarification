# Time-R1 on a third NExT-GQA test cohort

Written December 10, 2026, before the cohort is built. The paper's main grounding result rests on one cohort of 200 test questions: Time-R1-7B reached 0.320 mean IoU against 0.166 for a fixed middle-half guess. This study asks whether that holds on 200 new test questions, with nothing changed. The owner approved using the next reserved test videos for it on December 10.

## Cohort

NExT-GQA test split at the pinned commit `63772e02`, built with `evidence_qa/grounding/dataset.py <test.csv> <gsub_test.json> <out> --mode first --count 200 --exclude reports/nextgqa-grounding-20261121/test-cohort-manifest.json reports/nextgqa-vlm-20261124/test-cohort-manifest.json --disjoint-from reports/nextgqa-dev-20261121/cohort-manifest.json reports/nextgqa-grounding-20261121/test-cohort-manifest.json reports/nextgqa-vlm-20261124/test-cohort-manifest.json`: the first eligible question of each of the first 200 eligible test videos in file order that are in neither earlier test cohort. The November training manifest is not needed here: its videos come from the validation split, which shares no video with the test split. Each clip's path is its entry in the official `map_vid_vidorID.json` plus `.mp4`, as in November (checked for all 200 November paths). A video that cannot be decoded stays in the cohort and counts as missing for every method, including the guess.

## Method

Time-R1-7B exactly as frozen on November 24: the unchanged kernel template `evidence_qa/vlm/kernel_template.py`, configuration 2 frames per second with prompt P1, the same model revision, frame size, frame cap, decoding and parsing. The kernel is built with `evidence_qa/vlm/build.py --kernel-args "--models timer1_7b --configs 2:p1"` and run once on two Kaggle T4 GPUs. The template resolves the model's current revision at run time, so the run is submitted only if Hugging Face reports revision `9cdff40f6253b306e7dc59af12ba1701ebce479a`, and it counts as identical only if the receipt records that revision; any difference in torch or transformers from November (2.11.0+cu130 and 5.20.2) is reported as a limit. The receipt names the November protocol, because the template is unchanged; a kernel-level failure before any prediction may be resubmitted unchanged. The fixed middle-half guess is the span [d/4, 3d/4], where d is the clip duration the kernel measured (its receipt's `sampled["2:p1"][video].duration`); its answer is fixed at choice A only to fit the score file, and its answer and grounded accuracy are not reported. Nothing is tuned.

## Comparison

Scored with the frozen `evidence_qa/grounding/score.py`; a missing prediction scores zero overlap and a wrong answer.

- **Primary:** Time-R1 mean IoU minus the middle-half guess, with a paired bootstrap 95% interval over questions (10,000 resamples, seed 401). The result replicates if the lower bound is above zero.
- The estimate and interval are reported next to November's +0.154 (95% CI +0.110 to +0.200).
- **Secondary, descriptive:** Time-R1's mean IoU, IoU ≥ 0.5, answer accuracy and grounded accuracy (correct answer and IoP ≥ 0.5), set beside the second cohort's 0.320, 30.0%, 79.5% and 28.5%.

The CLIP heads are not rerun: their features would need a separate local extraction, and the paper's claim against the fixed guess is the one this checks. The result is reported whichever way it comes out, and if Time-R1 does worse here the paper says so.

## Addendum: the learned heads (written December 10, after the Time-R1 result above and before any head is run on this cohort)

The owner asked to extend the replication to the paper's other co-primary comparison. The frozen November 21 heads (`outputs/grounding-20261121/models/{full,text,prior}.pt`, file hashes as recorded in `reports/nextgqa-vlm-20261124/freeze.json`) are run unchanged on this cohort: the clips are extracted locally with the pinned `evidence_qa/public/extract_media.py`, features are computed with the unchanged `evidence_qa/grounding/features.py`, and spans come from `evidence_qa/grounding/train.py predict`. The heads use CLIP's zero-shot answers, as before.

- **Primary of this addendum:** Time-R1 mean IoU minus the full head, paired bootstrap as above. It replicates if the lower bound is above zero, and it is reported next to November's +0.102 (95% CI +0.062 to +0.142). The first comparison has already been scored, so the two are not Holm-corrected together; each is reported as a single test.
- **Secondary:** the text-and-time and prior-only heads, and the full head minus the text-and-time head (November: +0.008, 95% CI −0.024 to +0.039), descriptive.
