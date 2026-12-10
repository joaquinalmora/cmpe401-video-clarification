# Both localizers inside the loop, on QVHighlights validation videos

Written December 10, 2026, before any clip is downloaded or any model is run. The first loop study ([timer1-loop-20261210](timer1-loop-20261210.md)) compared Time-R1 and Moment-DETR on QVHighlights training videos, which the released Moment-DETR checkpoint was trained on, so it could not rank the two. This study repeats the comparison on validation videos, which Moment-DETR was not trained on. The owner approved downloading the clips and running the study on December 10.

## Cohort

From the pinned QVHighlights validation annotations (`vendor/moment_detr/data/highlight_val_release.jsonl`, upstream revision `b7e553ac`), the rule of the routing study's intent preparation (`scripts/prepare_intent_study.py`) is reused under a new namespace, `cmpe401-qvh-val-loop-v1`. A query is eligible if its clip is in the pinned video mirror (`ayushsdev/qvhighlights-videos` at revision `085b603a`), lasts at most 150 s, and has a pair of relevant windows (deduplicated and sorted) separated by at least 2 s. Source videos are ordered by the hash key of `source-pool`; within a source, the query and then the pair are chosen by the minimum hash key, exactly as in the routing study. The pair gives the source's two intents, which share the query and the clip. Excluded are validation sources named in any earlier project file under `data/` or `reports/` (the October pilot and other validation runs). A file that names every validation source is an inventory or exclusion list rather than a use, and is skipped; this was added before any download, after the first selection run excluded every source because of such lists.

Clips are downloaded by exact mirror path and then pass the frozen trim/pad preparation of the routing study (`docs/studio-media-canonicalization-20261026.md`, implemented in `scripts/prepare_studio_media.py`: identity, overhang trim or padding to the declared extent, one fixed 30 fps H.264 recipe), so that Moment-DETR's strict duration check is met and both localizers receive identical media. Sources are taken in hash order; one whose clip fails download or this target-free preparation is skipped and the next is taken, until 70 sources are ready. This uses no label and no model output.

## Localizers and rules

**Moment-DETR**: the released CLIP-only checkpoint through the unchanged `src/clarify_video/studio_model.run_request` (first search over the whole clip, crop searches over the planned region), and the four unchanged rules of `src/clarify_video/studio_routing.py` (`plan_episode`, `complete_episode`): original ranking, filter, conditional search and always-search. One disclosed change: that module's label check accepts only the training split, so this study scores each final selection with the same rule (`studio_session.replay` selection, IoU ≥ 0.5) in its own driver instead of calling `score`.

**Time-R1-7B**: the kernels, prompt, frame settings, reply and crop rules of the first loop study, unchanged (`evidence_qa/vlm/loop.py`, `loop_kernel_template.py`, revision `9cdff40f`), with its three rules: first result, search after a direction, search after every reply.

For both, the reply to each intent comes from the unchanged `relation` rule applied to the intent's target and the localizer's own shown moment, so each localizer is judged on its own first result. Replies are derived only after that localizer's first results are complete. The two localizers therefore get different replies, and the primary result compares whole systems, not localizers given the same information. Kernel and request inputs carry media, query and region only; the Kaggle clip dataset holds clips named by clip id and no annotation file.

## Scoring

A result is correct at IoU ≥ 0.5 with the intent's window.

- **Primary:** correct results of Time-R1 "search after a direction" minus Moment-DETR "filter", paired by intent, with a 95% percentile bootstrap interval that resamples the 70 source videos with both intents of each (10,000 resamples, seed 401). Zero is scored for an unparseable or missing Time-R1 reply, a failed kernel, a failed Moment-DETR request and an unresolved Moment-DETR selection. A difference is claimed only if the interval excludes zero; either direction is reported.
- **Secondary, descriptive:** Time-R1 first result against Moment-DETR original ranking; Time-R1 "search after every reply" against Moment-DETR always-search; each localizer's own gain from one reply; exact McNemar counts; median span lengths.

## Limits stated in advance

- Moment-DETR's authors used the validation split to choose the released checkpoint, so it is not fully unseen for Moment-DETR. Time-R1's training data was not checked for QVHighlights.
- Replies are simulated from the labels, not given by people.
- 70 videos and 140 intents; one run per model.

## Runs

Moment-DETR runs locally on 2 CPU threads under the shared memory cap. Time-R1 runs as two private Kaggle kernels with the clips as a second private dataset. The study stops without a result if both localizers are not scored by December 12, 10:00 Pacific.
