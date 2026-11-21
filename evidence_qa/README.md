# Video answers with playable evidence

Give the tool an MP4, a question, and two to eight choices. It returns an answer and a time interval for each of two search passes. Open the HTML report, select a pass and choose **Play evidence** to inspect what supports its answer.

[Open the public rabbit example](reports/mdn-rabbit/answer.html) · [Inspect the visual baseline’s error](reports/mdn-rabbit/color.html) · [Read the measured results](reports/public-rabbit.json)

The 7.8-second recording comes from MDN’s [learning-area repository](https://github.com/mdn/learning-area), released under CC0-1.0. A separate published example pairs that exact recording with one English caption. Asked what the rabbit was doing, the caption method chose “Keeping very still.” Its first pass returned 0–4 seconds. Its refined pass returned the published cue at 1.25–6.75 seconds. That calculation measures recovery of a supplied cue. I wrote the question after reading the caption. [MDN video](https://github.com/mdn/learning-area/blob/main/html/multimedia-and-embedding/video-and-audio-content/rabbit320.mp4) · [Publisher’s video and caption pairing](https://github.com/Pawper/HTML-Audio-Video-MDN/blob/master/index.html) · [English cue](https://github.com/Pawper/HTML-Audio-Video-MDN/blob/master/captions_en.vtt)

The same footage exposes a failure. Asked what color the rabbit was, the pixel method chose **Brown**. The rabbit is white and the wooden floor fills most of the frame. Watch either interval to see why frame-wide color is insufficient for a question about a particular object. [Original evidence frame](reports/mdn-rabbit/evidence.png)

## Run a prediction

From the video project directory, supply a request containing only the question, answer choices and an optional search interval in seconds. The interval should reflect the intended search scope and must be chosen independently of the answer reference.

```json
{"question":"What is the rabbit doing in the captioned moment?","choices":["Running","Keeping very still","Jumping"]}
```

```sh
.venv/bin/python -B evidence_qa/answer.py recording.mp4 --request question.json \
  --method captions --captions subtitles.vtt --out outputs/qa-answer
```

The source MP4 may be up to 128 MiB and 30 minutes long. The search scope is at most five minutes. Use `"interval":[60,180]` for an independently chosen part of a longer recording. Pass `--source-url` to display a publisher link in the report. Caption input can be WebVTT or a JSON list with `start_s`, `end_s` and `text` per cue.

- **captions** uses answer-word coverage, with question-word overlap to distinguish contexts. It can abstain when none of the answer terms appears. It uses the supplied captions for grounding.
- **color** measures soft coverage of a named palette color using sampled RGB pixels. Each choice must name a distinct color. It ignores the object named in the question.
- **clip** compares sampled frames with every question-and-answer prompt using the pinned local CLIP ViT-B/32 encoder. It is a zero-shot image–text scoring baseline. The method uses center-cropped frames, projected normalized global embeddings and cosine similarity. Whole-scene similarity can fail on negation, causality, motion and small objects. [OpenAI CLIP](https://github.com/openai/CLIP) · [Vendored encoder source](https://github.com/jayleicn/moment_detr/tree/main/run_on_video/clip)

The first pass compares choices across four-second windows. The second scores all choices again inside the best coarse window and at most four additional seconds on either side. It uses caption cues or one-second visual windows and can return a different answer. Adjacent visual windows close to a peak are joined. The report preserves separate scores, intervals, peaks and candidate counts. A reference answer or reference evidence field in a request is rejected.

The local `report.html` includes the full video. `prediction.json` has zero-based `answer_index`, `answer`, `evidence_s`, `score` and `explanation` under both `coarse` and `refined`. An abstention has null answer and interval. Scores are method-specific.

## Reproduce the examples

Download the raw MDN MP4 and raw caption linked above. The reproducibility script checks both byte hashes before running the same two fixed public-example questions and recording successes and errors.

```sh
.venv/bin/python -B evidence_qa/reference_demo.py rabbit320.mp4 captions_en.vtt \
  --out evidence_qa/outputs/mdn-rabbit
.venv/bin/python -B evidence_qa/verify.py --out evidence_qa/outputs/qa-check
```

The second command runs two generated process controls. Both returned the expected answer and passed a temporal intersection-over-union threshold of 0.5. The refined interval had IoU 1.0 in both controls. Their reference labels are available only to the scorer. The generated caption describes an illustrative guide action and exists solely to test subtitle handling. It does not describe the generated color frames. [Integration receipt](reports/integration.json)

To check the exported page, use Node with jsdom installed and run `node evidence_qa/verify_view.cjs evidence_qa/outputs/mdn-rabbit/answer/report.html`. An existing jsdom install can be selected with `JSDOM_MODULE`. It checks both pass switches and seek targets and uses FFmpeg to decode original embedded video frames at the selected times. The graphical browser host was unavailable for layout and native playback verification. [Viewer receipt](reports/viewer.json)

## Fresh live CLIP run

The color and caption commands run locally without model calls. The CLIP worker has been implemented and source-checked. No live inference was performed for the results above. It requires the video project's existing local encoder, checkpoint, FFmpeg, macOS process monitor and current laptop availability for one real-model run. Use fresh paths and an actual availability deadline with a UTC offset.

```sh
.venv/bin/python -B evidence_qa/live.py prepare recording.mp4 --request question.json \
  --activation outputs/qa-authorization.json --out outputs/qa-live \
  --available-until "$QA_AVAILABLE_UNTIL"
.venv/bin/python -B evidence_qa/answer.py recording.mp4 --request question.json \
  --method clip --activation outputs/qa-authorization.json --out outputs/qa-live
```

Preparation binds the video, request, code, checkpoint, new output directory and availability deadline. The controller takes the existing shared compute lock and consumes the activation once before starting a watched worker. The worker uses two numerical threads and batches of up to four frames. The controller limits it to the remaining availability or 180 seconds, whichever comes first, with a sampled 3 GB process-tree cap. It saves issued and confirmed model-call receipts separately. A failed run retains its evidence. Availability and activations for previous studies cannot be reused.
