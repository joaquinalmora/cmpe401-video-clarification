# Inspect and reproduce the recorded long-video run

The [completed generated-video check](../reports/long-video-operational-20261027/summary.md) has a standalone offline viewer and a portable feature/decision replay bundle. They use saved evidence and make no new model calls. Natural-video retrieval quality is unmeasured.

## Open the saved result

The local artifact is `outputs/long-video-view-complete-20261027/index.html`. Open that file in a browser. It embeds the original generated300-second MP4 and exact recorded trace; it needs no server, network, account or existing browser storage. The page shows planned/completed fine-localization coverage, the gap, all three coarse scores, proposal origins, initial/revised moments and distinct cost units. The response is explicitly scripted.

The HTML is independent of its companion directory. The `replay/` directory contains recorded global vectors, the full index, the raw trace, a copied pure-Python engine and an unsigned hash manifest. It contains no model weights, target annotations, natural media, participant answers, process ledger or environment. Its README explains the scope.

The separate local review ZIP is `outputs/long-video-replay-deliverable-20261027/long-video-replay.zip`:13 explicitly selected files,62,785bytes, SHA256 `3fe47ae723d873196271c42a250997c3b4bea249e7b842919b13f8fd0abbe27e`. Fixed ZIP timestamps/order make identical selected bytes reproducibly packageable. It includes this generated-media viewer and portable replay; the broader source export deliberately omits operational outputs. Extracted-ZIP replay passed with NumPy/SciPy/Torch/TensorFlow/psutil/Requests absent; that original ZIP’s HTML subsequently passed [browser/visual acceptance](../reports/portfolio-browser-20261027/summary.md). Its original packaging-time README remains dated evidence. The current14-file candidate is `outputs/long-video-replay-browser-verified-20261027/long-video-replay.zip`,64,517bytes, SHA256 `d73db8065bc18be595a647153f71c756150f15761bc7ffbea7f9bb07bd13ee6a`; it adds the acceptance receipt and updates the README without changing HTML/replay code. [Exact inventory](../reports/portfolio-browser-20261027/replay-archive.json). Nothing was published.

```sh
python3.12 -I -B outputs/long-video-view-complete-20261027/replay/replay.py --output outputs/recorded-long-video-replay-NEW.json
```

Use a fresh receipt path. Standard-library Python recomputes150cosines/three means with tolerance1e-12, validates exact identities/counts, and reconstructs five events and the selected interval. Recorded scores drive decision replay so cross-platform last-bit arithmetic cannot silently change a tie. This checks saved feature arithmetic, not encoder extraction, accuracy, new latency or authorship. [Actual empty-environment receipt](../reports/long-video-operational-20261027/empty-environment-replay.json).

Moment-DETR/CLIP supply the attributed pretrained model components; this project's coordinator, index, provenance, supervision and viewer surround them. See [third-party attribution](../THIRD_PARTY.md). Generated-media numeric outputs do not establish a new learned architecture.

## Regenerate the deliverable

From the original source workspace with its lightweight controller installed:

```sh
PYTHONDONTWRITEBYTECODE=1 outputs/studio-first-use-20261027/controller/bin/python -B scripts/export_long_video_view.py --prepared outputs/long-video-generated-ready-20261027 --output outputs/recorded-long-video-view-NEW
```

This first verifies the completed closed run and its frozen source/assets, then writes a fresh directory. It refuses incomplete runs or replacing an existing output. Export regeneration needs the local ignored evidence/assets; a source-only clone does not contain them. The resulting HTML and replay bundle are portable independently. [Synthetic process proof](../reports/long-video-operational-20261027/replay-QA.json).

## Browser acceptance and optional reproduction

The [normal-Terminal check](../reports/portfolio-browser-20261027/summary.md) passed14browser assertions in15.440810seconds. Seven screenshots were visually inspected, both raw downloaded traces replayed, and all36recorded processes ended cleanly/unforced. No new models ran. Earlier agent loopback/attachment refusals remain historical. The recorded command below has already succeeded; no repeat is pending. For deliberate reproduction use a fresh output name, since its existing output is preserved:

```sh
cd /Users/joaquinalmora/code/ubc/cmpe401/video-clarification
PYTHONDONTWRITEBYTECODE=1 outputs/studio-first-use-20261027/controller/bin/python -B scripts/verify_portfolio_browser.py --output outputs/portfolio-browser-terminal-20261027
```

It requires the already installed Node, Brave and Puppeteer Core; flags allow explicit alternative executable/module paths. It writes stage logs, closure receipts, exact trace/download checks and desktop/phone screenshots. After export verification, the browser checks share a360-second elapsed allowance with per-child deadlines and a sampled3GB owned-tree limit; no model runs. It never reads an existing browser profile or participant storage. Timeout/failure cleanup passed separate process fixtures; those do not count as DOM/playback or visual acceptance. A failed browser command preserves its artifacts; use a fresh output name for any justified rerun after diagnosing it.
