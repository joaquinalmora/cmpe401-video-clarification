# Moment local studio

This is the browser interface for the local video-search session server. Serve
`index.html` at `/`, alongside `/app.mjs`, `/studio.css`, `/tokens.css` and
`/base.css`. Opening the HTML directly is not supported: the application needs
the server's `/api/config`, session endpoints and `/media/video`.

Search finds an initial interval. One optional reply (earlier, later, overlap,
or unsure) refines it under the selected strategy. Keeping the initial result
does not assert that it is correct. An unresolved or cancelled session clears
selected playback. The native player remains available for checking the video;
**Play moment** seeks to the shown/selected interval and pauses at its end.

The mode notice comes from server configuration. Synthetic mode explicitly
labels generated video and fixture predictions; live mode labels local model
predictions. The details disclosure separates retrieval requests from completed
workers and exposes the server's measured resource fields and replay download.
No prediction confidence is presented as calibrated correctness.

The application uses relative, same-origin HTTP endpoints, local assets and
system fonts. State exists only in memory; there is no account, browser storage,
participant integration, telemetry or remote asset dependency.

## Verification

From the video project directory, use a new receipt directory for each run:

```sh
node --check web/studio/app.mjs
node tests/e2e_studio_view.mjs outputs/studio-view-check-new
```

The seven subprocess checks exercise the actual exported presenter. They were
written and observed failing before implementation, then passed. They cover
initial `selected: null`, recovery, completion, unresolved output, cancellation,
worker failure and unsure. They do **not** verify browser events, CSS layout,
video decoding or playback timing.

The preserved `.hallmark/e2e-ui.mjs` is a fresh-browser interaction harness using intercepted
synthetic HTTP replies. Its current local launcher uses the installed Brave
binary and the Hallmark skill's Puppeteer dependency. It does not inspect or use
an existing browser profile. When browser launch is available, run:

```sh
node .hallmark/e2e-ui.mjs .hallmark/browser-check-new
```

This harness checks desktop and 390/320px layouts, query rendering, polling,
refinement, cancellation, unresolved output and API refusal. Its media route is
deliberately unavailable: playback must additionally be verified against the
real local server and configured generated fixture video.

The public `tests/e2e_studio_browser.mjs` now checks the actual local server,
generated MP4 metadata, both interval playback endpoints, trace download,
390/320px layouts and literal query rendering. From a normal Terminal with the
installed Brave browser and the existing Hallmark Puppeteer tooling:

```sh
PYTHONDONTWRITEBYTECODE=1 ../time-series-benchmark/.venv/bin/python -B \
  scripts/check_video_studio_browser.py --output outputs/studio-browser-acceptance-new
```

This prepares a fresh synthetic workspace and isolated browser profile, runs
the actual TCP/browser checks, stops the server and verifies replay/resource
closure. No models or prior browser/participant state are loaded. Optional
`--browser` and `--puppeteer-module` arguments select other explicitly installed
tooling; the main runtime itself requires no Node packages. This acceptance
command is prepared; it has not passed in the restricted agent runtime.

As of 2026-10-26, the seven presenter checks and syntax check passed. Hallmark
static checking reported 0 FAIL, 0 WARN, and five findings covered by two
documented waivers (Ink's neutral ink; no invented video poster). The required
render attempt failed to launch a fresh browser. Browser interaction, rendered
contrast/layout, and media playback remain unverified; there are no successful
screenshots or browser-pass receipts. See `.hallmark/lint-render-20261026.txt`
and `.hallmark/view-green-20261026/receipt.json`.
