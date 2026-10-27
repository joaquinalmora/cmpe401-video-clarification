# Portfolio walkthrough draft

This draft covers a60–90second technical demo, followed by a short explanation. The separate [six-slide course talk](../output/pdf/studio-routing-presentation-20261027.pdf) has a [370-word narration](studio-presentation-script-20261027.md); neither has a measured spoken-time or recording receipt. It is not a recording or a measured speaking-time receipt. Shareable demos use owned generated media: the short studio uses fixture predictions, while the recorded five-minute viewer shows saved real pretrained inference. Neither is a natural-video accuracy result. The separately recorded150secondnatural-media run uses an existing TRAIN source and a scripted reply; it is not human feedback or accuracy evaluation. Do not include third-party natural video in a public export by default.

| Time guide | Show | Explain |
| --- | --- | --- |
| 0–15s | Open the local generated fixture, enter its query and play the shown4–6secondinterval | The pretrained localizer supplies proposals; scores do not guarantee intended meaning. The fixture is visibly labelled. |
| 15–30s | Choose later with always-search and play the selected8–10secondinterval | One reply can trigger one locked crop search. Selection/recovery are owned project code; this fixture proves interaction, not model quality. |
| 30–45s | Compare filter/conditional/always-search traces from the fixed natural run | Filtering and conditional kept128.699–138.594s; conditional avoided a crop. Always-search used[122,150] and selected130.664–138.802s. Which is better was not scored. |
| 45–60s | Show the full fixed-cohort quality/cost table | Filter83/140, conditional83 and always79; always5rescues/9harms. Shared207cold requests peaked at1.581GB. These are reused-TRAIN/simulated-reply measurements, not human benefit or independent policy latency. |
| 60–90s | Run the self-contained560-trace replay | Predictions, identities, legal transitions and selected state replay without numerical libraries, models or targets. The unsigned chain does not authenticate a human or reproduce encoder numerics/quality. |

Use a fresh output for every command, from the video project directory:

```sh
PYTHONDONTWRITEBYTECODE=1 outputs/studio-first-use-20261027/controller/bin/python -B scripts/video_studio.py demo --output outputs/walkthrough-new --port 4018
```

The existing live activations are consumed; showing saved results is distinct from starting another model run. For the local natural replay bundle, extract `outputs/studio-natural-replay-bundle-20261026/studio-natural-replay.zip` into a new directory and run its README command. It contains four traces/source, no media/weights/annotations. The generated-fixture desktop/phone captures are in the [browser correction report](../reports/studio-browser-fix-20261026/summary.md).

The technical explanation should answer four questions: why reranking cannot create missing candidates; why compatibility does not establish correctness; what the runtime guarantees when work fails or is cancelled; and which inputs/results an independent person can reproduce. The project owns the session/recovery engine, model initializer/runtime supervision, API/workbench, provenance/replay and experimental analysis. Moment-DETR and CLIP are attributed pretrained components.

The [fixed reused-TRAIN routing comparison](../reports/studio-routing-20261027/summary.md) is complete and independently verified. Conditional recovery searches only once because compatible originals exist on139intents; it leaves56compatible-but-wrong filtering outputs untouched. This is a measured limitation, not an accuracy advance. Do not select a favorable case or omit the nine always-search harms.

From the video project root, the actual source-clone replay needs only Python3.12:

```sh
mkdir -p outputs
python3.12 -I -B reports/studio-routing-20261027/replay/replay.py --output outputs/walkthrough-replay-NEW.json
```

The earlier natural illustration and generated UI remain separate evidence. Use the current paper/talk to explain the complete system, while retaining the earlier negative learned-model candidate and all closed assessments. The final recording, authorship review and publication/submission remain human actions.


## Verified five-minute extension walkthrough

For the systems/ML extension, use the [browser-verified replay deliverable](long-video-replay.md). This is a separate60–90second interviewer path, not an addition to the already drafted three-minute course talk. No model execution or server is required.

1. Open `index.html` from the14-file replay ZIP. State that the source is generated, inference was real but saved, and the reply was scripted.
2. Play shown/revised moments. Point out the frozen window-first ordering and retained candidate origins; changing a moment does not establish that it is correct.
3. Show210seconds of completed fine localization and the90second gap. Coarse scanning covered the full300seconds; the fine gap does not imply event absence.
4. Inspect the three mean cosines, chronological tie rule and separate model-work counters. Explain23.84seconds full operational execution versus443.84seconds gross accounting with420reserved seconds.
5. Run the companion `replay/replay.py --output /fresh/path/receipt.json` under standard-library Python. It reproduces150recorded-feature cosines, three means and five events, without rerunning encoders or evaluating quality.

[Actual browser/visual proof](../reports/portfolio-browser-20261027/summary.md) includes fourteen checks, seven screenshots and byte-exact trace replays. Natural-video proposal retention versus complete cost is still prospective and requires actual Ego4D agreement review/permitted access. Human recording and measured speaking time remain unfinished.
