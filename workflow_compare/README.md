# Compare two screen recordings

Where do two attempts at the same task first produce visibly different results? Supply short MP4s captured at the same viewport. The report plays the recordings side by side, jumps to each pair of timestamps, and asks which occurrence to inspect when multiple differences follow a recurring screen. All processing happens locally.

From the video project's directory, using its Python environment and FFmpeg with ffprobe on PATH, run

```sh
.venv/bin/python -B workflow_compare/compare.py before.mp4 after.mp4 --out outputs/comparison
```

Open `outputs/comparison/report.html` in a browser. The file embeds both recordings and works offline. The adjacent `result.json` contains the input hashes, method settings, event intervals, selected event, and the same-clock baseline. To save the answer to a repeated-attempt question, rerun with `--attempt 2` and a fresh output directory. Choosing an attempt in the page updates the players for that viewing session.

## Try a generated example

```sh
.venv/bin/python -B workflow_compare/verify.py --out workflow_compare/outputs/e2e
```

Open [the bundled repeated-attempt example](reports/repeated-attempt.html). The reference shows a successful export twice. The candidate shows an export failure and then an access denial. Choosing the second attempt takes both players to 6.0 seconds. In the generated timing-only example at `outputs/e2e/slower/report.html`, a pause changed the playback clock without changing the sequence of screens. The same-clock baseline raised an alert at 2.0 seconds. The aligned method returned no persistent difference.

## What gets compared

The comparator samples both videos at 2 frames per second and scales each frame to 144 by 80 pixels. It retains holds of at least one second, using the mean RGB difference across the most changed 2% of pixels to distinguish screens. Global sequence alignment can pair corresponding screens or leave a state unmatched. Each event stores separate start and end times in each recording. For a missing or additional screen, the other recording points to the neighboring boundary. When two divergences follow visually similar matched screens, the report offers the earliest such group of occurrences for clarification. All located events remain inspectable.

The separate baseline compares frames at the same clock time for the shared duration. It flags the first one-second run where at least 2% of pixels change by over 20 RGB levels. A detection does not establish what caused a workflow to fail. The detector can miss small text edits, motion and subsecond states. Viewport, theme and content changes can look like different workflows. The CLI rejects clips without any usable one-second hold. Supported input is 1–120 seconds, up to 48 MiB per file.

The [fixture receipt](reports/development-fixtures.json) records six generated development scenarios. They share the same fixture renderer. The [viewer receipt](reports/viewer-check.json) covers the exported page's two choices and decoding of its embedded media. These checks establish behavior on these examples. Accuracy on manually captured application recordings remains unmeasured.

To reproduce the DOM and media check, use Node with jsdom installed and run `node workflow_compare/verify_viewer.cjs workflow_compare/outputs/e2e/retry/report.html`. An existing jsdom installation can be selected with `JSDOM_MODULE`. The script writes the receipt next to the generated page.

## Compare a field you choose

For a field such as a saved quantity, specify one rectangle in original-frame pixels. Both recordings must have the same dimensions, square pixels, and upright orientation. The CLI accepts the left and top offsets followed by width and height.

```sh
.venv/bin/python -B workflow_compare/compare_region.py before.mp4 after.mp4 \
  --region 397,137,45,27 --out outputs/quantity
```

Open `outputs/quantity/report.html` to see the outlined area on both full recordings. The detector examines only that area for all stages, including alignment and the same-clock baseline. If the field looks identical across several steps, the surrounding interface cannot distinguish those steps for this comparison. When a step has no counterpart, the other player points to the neighboring boundary. The method compares pixels and does not read numbers or automatically choose fields.

The [generated quantity example](reports/field-change.html) compares a change from 34 to 43. On the full frame the method reported no difference. With the field selected it located the change at 2.0 seconds in both recordings. A second pair changed a panel outside the selected field and returned no change. The inputs, rectangle and outputs are recorded in the [development check](reports/selected-region-fixtures.json). To reproduce both examples, run `.venv/bin/python -B workflow_compare/verify_region.py --out workflow_compare/outputs/region-e2e`.
