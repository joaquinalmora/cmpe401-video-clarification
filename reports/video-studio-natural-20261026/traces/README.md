# Recorded natural-demo traces

Four scripted, target-free control traces from the predetermined first existing TRAIN source. These are text predictions/timestamps, not media, annotations, actual human answers or quality outcomes. They share one initial prediction; always-search consumes the sole recorded crop. The current source includes the pure standard-library engine and its JSON helper.

From the video project directory, create a fresh directory, copy one trace into the CLI's permitted output area, and replay it:

```sh
mkdir -p outputs
mkdir outputs/recorded-replay-NEW
cp reports/video-studio-natural-20261026/traces/always_search.json outputs/recorded-replay-NEW/trace.json
python3 -B scripts/video_studio_session.py replay --input outputs/recorded-replay-NEW/trace.json --output outputs/recorded-replay-NEW/verified.json
```

The three other JSON traces work the same way. Replay checks prediction provenance, legal transitions and selected state; no numerical package, media or weights is needed. It does not reproduce localizer numerics, authenticate a human or establish accuracy. Preserve raw JSON number representations. [Operational evidence](../summary.md) and [copy hashes](../trace-copies.json) describe the run.

The same CLI replay passed for all four traces in a disposable copy containing only six source files and these report files, using a Python environment with NumPy, SciPy, Torch and TensorFlow absent. [Source-copy replay receipt](../source-clone-replay-resumed.json). This checks the supplied trace workflow, not fresh dependency installation or model inference.
