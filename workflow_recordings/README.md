# Where did two attempts diverge?

In the dispatch demo, one recording ends in “Shipment confirmed” and the other in “Shipment on hold.” The comparison jumps to 4.0 seconds in the successful run and 5.0 seconds in the failed run. Open the HTML locally to play the embedded clips. [Failed-save demo](failed-save.html)

[![Frames from a confirmed shipment at 4 seconds and a shipment on hold at 5 seconds](failed-save.png)](failed-save.html)

The other two demos answer different questions. Choose which export attempt to inspect in the [repeated-attempt demo](../workflow_compare/reports/repeated-attempt.html). See a monitor channel change from 018 to 081 inside the marked field in the [cue desk demo](channel-field.html). The operator supplied the rectangle in the cue desk example.

## What the independent checks found

The whole-screen comparator and a simple same-clock pixel baseline **each passed four of five** predeclared cases. Both found the failed save at 5.0 seconds and correctly left three unchanged pairs alone, including a replay of the same browser screenshots at different speeds. Both missed a quantity changing from 26 to 62 on an otherwise identical receipt. Four pairs came from a generated dispatch interface. The fifth used previously captured Studio screenshots. [Original protocol](PROTOCOL.md) · [All five results](receipt.json)

That miss motivated comparison inside a user-selected region. A separate cue desk fixture tested the feature at the same fixed rectangle across three new pairs. The region comparison located the channel change at 3.0 seconds, ignored a transport-only change outside the field, and located a simultaneous channel and transport change at 2.0 seconds. The whole-frame comparison missed the channel-only case and correctly saw the larger transport changes. These three examples measure behavior when the field is already known. The tool does not identify or read a field automatically. [Follow-up protocol](REGION_PROTOCOL.md) · [All three results](region-receipt.json)

The fixture designer and comparator implementer worked independently on each suite. Both suites use encoded screen states with known transitions. Performance on live user recordings, moving windows, scrolling interfaces and dynamic content remains unmeasured.

## Reproduce

Run from the video project root in its Python environment, with FFmpeg, ffprobe and librsvg's `rsvg-convert` available. Choose fresh output directories. The scripts record all outcomes, including misses.

```sh
.venv/bin/python -B workflow_recordings/render.py outputs/dispatch-inputs
.venv/bin/python -B workflow_recordings/check.py outputs/dispatch-inputs outputs/dispatch-check
.venv/bin/python -B workflow_recordings/check_region.py outputs/cue-desk-check
```

The dispatch check records both comparison methods and their timing. The cue desk check uses Pillow to draw each input. The HTML demos include both videos and can open offline. The scripted viewer check exercised the attempt buttons, seek requests and media decoding. Browser layout and playback in a graphical browser are unverified for these pages. [Run the comparator on your own clips](../workflow_compare/README.md)
