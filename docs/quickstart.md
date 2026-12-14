# Run the fixture studio from a source copy

I used a generated video and preset predictions to demonstrate how the player responds to a correction. The demo runs without a pretrained model, an account or a scientific Python environment. It shows playback and replay without measuring model accuracy.

## Setup

Use macOS, Python 3.12 and ffmpeg/ffprobe with the `libx264` encoder available on `PATH`. Keep the extracted project directory named `video-clarification`, with a writable parent directory. The current Darwin supervisor creates shared coordination lock directories under that parent; no sibling project's code or environment is required.

From `video-clarification/`:

```sh
python3.12 -m venv outputs/studio-controller/.venv
outputs/studio-controller/.venv/bin/python -m pip install -r requirements-studio-standalone.lock.txt
PYTHONDONTWRITEBYTECODE=1 outputs/studio-controller/.venv/bin/python -B scripts/video_studio.py demo --output outputs/studio-demo-NEW --port 4018
```

Use a fresh output name each time and leave at least 5 GB of disk space free. Open the printed `http://127.0.0.1:4018` address and search for “Find the second flash.” Play the first clip (4–6 seconds), choose “Later,” then play the revised clip (8–10 seconds). Download the replay trace before pressing Ctrl-C to stop the service and its workers.

The controller and the demo workers use the same six pinned packages. Running the actual model requires a separate environment, model files, a fixed record of the code and inputs, and an active run configuration. See the [full studio guide](video-studio.md).

## Replay a saved trace

In the project you used for the demo, save the downloaded file as `outputs/saved-trace.json`. Choose an unused filename if that one exists and update `--input` accordingly. Run this command from the project root with an unused output name.

```sh
python3.12 -B scripts/video_studio_session.py replay --input outputs/saved-trace.json --output outputs/replay-NEW.json
```

Save the original downloaded bytes. Parsing and reserializing the version-1 JSON through JavaScript can change typed numbers and invalidate its event hashes. Replay needs only the Python standard library. It verifies recorded decisions; it does not reproduce model inference or retrieval accuracy.

## Repeat the isolated first-use check

After installing the controller above:

```sh
outputs/studio-controller/.venv/bin/python -B tests/e2e_studio_first_use.py --python outputs/studio-controller/.venv/bin/python --output outputs/first-use-QA-NEW
```

This check copies the required source folders without the model environment. It verifies all six package versions and confirms that NumPy, SciPy, Torch and TensorFlow are absent. It exercises the HTTP handler through standard input and output and records the downloaded trace, replay, worker shutdown and source hashes. It does not test a TCP connection or browser playback.

The separate [browser check](video-studio.md#try-the-generated-fixture) uses Chromium, Puppeteer Core and Node with a fresh profile. The [initial installation check](../reports/studio-first-use-20261027/receipt.json) tested the API without a network connection. A [later browser run](../reports/portfolio-browser-20261027/verification.json) verified the generated example and long-video viewer in the existing workspace. Its 14 checks included desktop and phone layouts, trace downloads, replay and clean shutdown. No model ran during these checks.
