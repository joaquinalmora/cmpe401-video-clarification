# Answer a video question and show the evidence

[Open the offline public-footage QA demo](../../evidence_qa/reports/mdn-rabbit/answer.html) · [Explore the three recipe recordings](recipe.html)

## What works today

The QA player shows an answer, its interval, and what changes after one finer search. On a 7.8-second public MDN rabbit clip, a caption lookup returned “Keeping very still” and linked to the publisher’s 1.25–6.75 s cue. The question was written after reading that cue. On the identical footage, a simple visual baseline called the white rabbit brown because the floor dominated the frame. The offline demo embeds the original footage. [Prediction, source hashes and limits](../../evidence_qa/reports/public-rabbit.json) · [Generate the local report](../../evidence_qa/README.md)

**Which recipe step happened out of order?** Across the three validation recordings of CaptainCook4D’s microwave egg sandwich, the rule inspected 36 human-annotated step starts and issued at most one alert per recording. Both alerts matched published order-error labels. It missed nine of the eleven annotated error occurrences. It stayed silent on the recording with no labeled order errors. It examines the entire annotated sequence to find a required step that starts later. It cannot identify an omitted step or infer actions directly from images.

| Recording | First alert | Published order-error occurrences |
| --- | --- | ---: |
| 1_20 | No alert | 0 |
| 1_37 | Adding salsa at 3:05.7, before the next required microwave step began | 4 |
| 1_42 | Adding the egg at 0:00.1, before coating the cup | 7 |

Recording 1_37 illustrates the limit of the rule. The annotators identified an earlier error at 0:56.1. The alert at 3:05.7 correctly identifies a later error. The viewer opens at this recording and links each step to its interval in the original public GoPro video. Streaming needs access to the publisher’s Box host. A local copy can also be attached in the player. A scripted viewer check switched among all three recordings and verified both flagged seek times. Native browser playback was unavailable in this session. [All outputs](recipe-result.json) · [Publisher’s annotations and graph](https://github.com/CaptainCook4D/annotations) · [Video publisher](https://captaincook4d.github.io/captain-cook/)

## What the visual benchmark has measured

Eight distinct NExT-GQA validation videos were selected in CSV order before running predictions. The inference requests contain only the question and choices. Scoring checks answer identity, interval overlap against any published reference, and whether both are correct. A time hit needs temporal IoU of at least 0.5.

The November 21 run completed 7 of 8 sources. One failed before inference: its video track ends at about 24.06 s, earlier than the 24.13 s container duration, and the frame sampler requested a frame past the last decodable one. Under the frozen rules it stays in the denominator as missing, without replacement or rerun.

| Method | Answer | Time | Joint |
| --- | --- | --- | --- |
| Visual model, first search | 4/8 | 0/8 | 0/8 |
| Visual model, after one refinement | 4/8 | 0/8 | 0/8 |
| Fixed control: first choice, whole video | 0/8 | 0/8 | 0/8 |

With five choices, guessing gives 1.6/8 answer hits on average; 4/8 or more happens by chance about 6% of the time, so eight questions cannot establish answer skill. Localization failed: the best first-search overlap was 0.33, and refinement lowered overlap on every source where the first search had any (0.12→0, 0.30→0, 0.33→0.14). The extra search did not help here. [Results](visual-results-20261121.json) · [Run coverage and failure](visual-run-20261121.json) · [Frozen rules](../../evidence_qa/public/PROTOCOL.md) · [Selected cohort](cohort.json) · [Control scores](whole-video-control.json) · [Earlier blocked attempt](visual-coverage.json) · [Official dataset](https://github.com/doc-doc/NExT-GQA)

## Reproduce

Run from the video project root. Use fresh output names. The first command downloads the eight pinned public **annotation files**, then verifies their upstream Git object IDs. An offline copy can be checked with `--verify`.

```sh
.venv/bin/python -B evidence_qa/public/fetch_annotations.py outputs/evidence-inputs
.venv/bin/python -B evidence_qa/recipe/replay.py outputs/evidence-inputs outputs/recipe-replay
.venv/bin/python -B evidence_qa/public/prepare.py outputs/evidence-inputs outputs/next-cohort
.venv/bin/python -B evidence_qa/public/extract_media.py outputs/next-cohort/manifest.json outputs/next-clips
.venv/bin/python -B evidence_qa/public/run_cohort.py outputs/next-cohort outputs/next-clips outputs/next-predictions --plan-only
```

If the official ZIP is already local, give the extraction command `--archive /path/to/NExTVideo.zip`. Extraction finishes atomically and leaves a per-file hash receipt. The local ZIP path was verified end-to-end. External HTTP access is needed to verify the mirror's byte-range behavior. The plan command consumes no activations and makes no predictions. During a confirmed laptop window, replacing `--plan-only` with `--available-until "$QA_AVAILABLE_UNTIL"` starts one source-bound run at a time. Score completed predictions with the command below. The scorer checks each prediction against the extracted video hash and the original request. The runner writes a per-source status as it works, continues after an individual source error, and leaves later sources unattempted when availability expires. Missing predictions remain visible in the denominator.

```sh
.venv/bin/python -B evidence_qa/public/score.py outputs/next-cohort/keys.json outputs/next-predictions --sources outputs/next-clips/sources.json
```

Reference annotations, predicted intervals and raw video bytes each have separate provenance. Generated HTML and media stay in the local outputs directories. [Pinned annotation sources and byte counts](../../evidence_qa/public/sources.json)
