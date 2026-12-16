# Finding the Moment

[Research paper (PDF)](output/pdf/finding-the-moment.pdf) · [LaTeX source](paper/main.tex) · [Run the demo](docs/quickstart.md) · [Results by experiment](docs/submission-checklist.md)

I built a video player that lets someone correct a search result with one reply. Say I’m looking for the second flash in a video and the player shows me the first one. If I click “Later,” should it pick another clip from the original results or search part of the video again? I wrote the rules that make that decision and tested both approaches. I also tested how well a model could point to the evidence for an answer.

## Findings

I reused 70 QVHighlights training videos. In an earlier experiment, two moments matching the same query had prompted different simulated replies in each of these videos. I counted a hit when the overlap between the predicted and labeled intervals covered at least half their union. Filtering the original results after a simulated reply raised the hit count from **43 to 83 out of 140**. A compatible result met the hit threshold for 97 targets, but filtering ranked the wrong clip first in 14 of those cases. Searching again every time fixed five filtering errors but introduced nine, leaving 79 hits.

On 70 QVHighlights validation videos, base Time-R1 with a directional search found **50 of 140** moments, compared with **35** for Moment-DETR with filtering. Most of that gap was already there before feedback, when the two systems found 37 and 24 moments respectively. I compared the systems as a whole because each simulated reply depended on what that system showed first. I haven’t measured how much a reply helps real users.

On the second NExT-GQA test cohort, Time-R1 answered **159 of 200** questions correctly. I also checked whether at least half of the predicted clip fell inside a labeled interval. Only **57** answers met both requirements. Time-R1 achieved a mean temporal intersection over union (mIoU) of 0.320, compared with 0.219 for my strongest CLIP-based model.

I fine-tuned Time-R1 on validation labels and tested it on a separate fourth cohort of 200 questions. On this cohort, mIoU rose from 0.323 to 0.391. Grounded accuracy rose from **27.0% to 44.5%**. The [experiment reports](docs/submission-checklist.md#evidence-grounding) cover all four cohorts, including the comparison with CLIP and the replication.

## Try the player

The [quickstart](docs/quickstart.md) uses a generated clip and preset predictions. Search for “Find the second flash.” The player shows 4–6 seconds. Choose “Later” to move to 8–10 seconds. The demo requires macOS, Python 3.12 and ffmpeg with libx264.

Two moments match [QVHighlights query 2506](reports/qvh-val-loop-20261210/cohort-plan.json#L1084-L1101). Time-R1 found the first one. After a simulated “Later” reply, it searched the rest of the video and [found the intended moment](reports/qvh-val-loop-20261210/episodes.json#L374-L377).

![Woman rides in the car with headwrap and scarf. On a 150-second video, the simulated reply “Later” moved the result from 15–30 s to 75–90 s, inside the 74–94 s target.](assets/qvh-2506.svg)

## Reproduce the decisions

From the project root, run this check with Python 3.12 and a fresh output name. It replays all 560 recorded decisions without downloading videos or model weights. It checks the decision logic only. It does not rerun model inference or measure accuracy.

```sh
mkdir -p outputs
python3.12 -I -B reports/studio-routing-20261027/replay/replay.py --output outputs/recorded-routing-replay-NEW.json
```

[Search rules](src/clarify_video/studio_routing.py) · [Grounding metrics](evidence_qa/grounding/score.py) · [Model setup and reproduction limits](docs/reproduction.md) · [Earlier studies and demos](docs/related-experiments.md) · [Sources and licenses](THIRD_PARTY.md)

## AI assistance

I used AI assistance throughout this project, including [ChatGPT and Codex](https://openai.com/), [Claude](https://claude.ai/) and [Grammarly](https://www.grammarly.com/), to help write and debug code, run experiments, and review and edit the paper, the slides and the narration.
