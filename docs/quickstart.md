# Run the fixture studio from a source copy

This path uses generated video and fixture predictions. It demonstrates interaction, playback and replay; it does not run or evaluate a pretrained model. No account, model weights or scientific Python environment is needed.

## Setup

Use macOS, Python 3.12 and ffmpeg/ffprobe with the `libx264` encoder available on `PATH`. Keep the extracted project directory named `video-clarification`, with a writable parent directory. The current Darwin supervisor creates shared coordination lock directories under that parent; no sibling project's code or environment is required.

From `video-clarification/`:

```sh
python3.12 -m venv outputs/studio-controller/.venv
outputs/studio-controller/.venv/bin/python -m pip install -r requirements-studio-standalone.lock.txt
PYTHONDONTWRITEBYTECODE=1 outputs/studio-controller/.venv/bin/python -B scripts/video_studio.py demo --output outputs/studio-demo-NEW --port 4018
```

Use a fresh output name for each invocation. Open the printed `http://127.0.0.1:4018` address. Search, play the shown moment, choose “Later,” play the revised moment, then download the replay trace. The fixture shows a first interval at 4–6 seconds and a revised interval at 8–10 seconds. Stop with Ctrl-C to close the service and owned work. At least 5 GB of free space is required by the existing runtime reserve.

The six pinned packages form the complete lightweight controller. Synthetic workers now use that same interpreter; they do not need the project model `.venv`. Real processing remains a different setup and requires its own source/input freeze, current activation and model assets. See the [full studio guide](video-studio.md).

## Replay a saved trace

Keep the downloaded file under a fresh directory in this project's `outputs/`. From the project root:

```sh
python3.12 -B scripts/video_studio_session.py replay --input outputs/saved-trace.json --output outputs/replay-NEW.json
```

Save the original downloaded bytes. Parsing and reserializing the version-1 JSON through JavaScript can change typed numbers and invalidate its event hashes. Replay needs only the Python standard library. It verifies recorded decisions; it does not reproduce model inference or retrieval accuracy.

## Repeat the isolated first-use check

After installing the controller above:

```sh
outputs/studio-controller/.venv/bin/python -B tests/e2e_studio_first_use.py --python outputs/studio-controller/.venv/bin/python --output outputs/first-use-QA-NEW
```

This creates a fresh copy of the required source directories without a model `.venv`, verifies all six package pins and absent NumPy/SciPy/Torch/TensorFlow, and exercises the actual HTTP handler over its standard-I/O transport. The artifact contains the downloaded trace, replay, worker closure and source hashes. This is not TCP/browser playback evidence.

For full browser acceptance, the [existing wrapper](video-studio.md#try-the-generated-fixture) additionally needs Node, an explicitly installed Chromium browser and Puppeteer Core. It uses a new isolated profile and never reads existing browser or participant storage. The current agent sandbox refuses localhost binding, so its first-use API proof does not substitute for that separate check. [First-use evidence and retained failure](../reports/studio-first-use-20261027/summary.md).


The later [combined normal-Terminal acceptance](../reports/portfolio-browser-20261027/summary.md) now passes the actual TCP/browser fixture flow and recorded long-video viewer:14checks, seven inspected desktop/phone screenshots, byte-exact trace downloads/replays, clean unforced closure and0newmodelcalls. It used the current workspace; the fresh-copy install/API proof above is separate. Earlier sandbox failures remain preserved and no repeat Terminal action is pending.
