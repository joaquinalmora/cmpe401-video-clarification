# Fixed studio routing: preparation and reproduction

This guide describes the new 70-source/140-intent engineering comparison. It does not authorize a fresh execution or reopen any closed evaluation. The handoff (outside this repository, `../../HANDOFF.md`) records the current state. Keep the [routing design](studio-routing-benchmark-design-20261026.md) and [media protocol](studio-media-canonicalization-20261026.md) unchanged as prospective evidence.

## Dependencies and layout

Keep all three projects as siblings with their shared parent files, following shared reproduction (outside this repository, `../../SHARED-REPRODUCTION.md`). The controller needs the documented studio control environment, including psutil. The model worker needs the video main lock, the separate `requirements-studio-batch.lock.txt` supplement and pinned Moment-DETR/CLIP assets. Media preparation also needs ffmpeg/ffprobe with libx264; preparation records each executable's hash and version. These tools and model assets are not supplied by the source ZIP.

The production cohort is the existing, hash-bound fitting population. Its original-media normalization is `outputs/studio-fit-media-main-20261026/manifest.json`. It binds historical metadata, selected prediction files and original media. The canonicalizer accepts that exact production path. The batch additionally requires the fixed numerical parent's fitting metadata and fitting supervision. Copying source alone does not restore those ignored inputs. Do not fabricate replacements, use development/confirmation data or reset old activations to reproduce a historical run.

## Synthetic acceptance

From the video project directory, use a fresh output name for every command. Run process suites sequentially: supervised fixtures share the course compute mutex.

```sh
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  ../time-series-benchmark/.venv/bin/python -B tests/e2e_studio_media.py \
  --output outputs/studio-media-QA-NEW

PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  ../time-series-benchmark/.venv/bin/python -B tests/e2e_studio_routing_batch.py \
  --output outputs/studio-routing-QA-NEW

PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  .venv/bin/python -B run.py test
```

The first suite generates fixture media, including B-frame video and a known temporal transition. It checks all-70 preparation, exact presentation timing, unchanged originals, provenance tampering, unsupported metadata, immutable activation, timeout and parent-death cleanup. The second checks prediction locks, privileged simulation, shared crops, full-denominator scoring, resource failures and canonical provenance. Synthetic receipts establish behavior, not real retrieval quality or fresh installation.

## Separate production stages

Before execution, establish current laptop availability and freeze current source-bound passing evidence. The canonicalizer's `prepare` takes `--normalized` **a manifest file**, `--output` a fresh directory, and `--readiness` its current passing synthetic receipt. It freezes inputs without classification or rendering. Its `execute` takes `--prepared`, the current instruction and a new timezone-qualified `--hard-stop-at` no more than 30 minutes ahead. All 70 classifications are locked inside the supervised worker before the first encode.

Media preparation has an immutable 1,800 charged-second cap: 300 QA, at most 1,380 worker seconds and 120 verification/report reserve. It preserves original paths/bytes for conforming clips and records separate derivatives for the fixed CFR30 H.264 trim/pad rule. `verify --prepared` checks the complete manifest, media, presentation timestamps, sealed dispositions, resource arithmetic and process closure. Verification itself has a finite 120-second ceiling. A failed or interrupted family retains partial evidence and cannot retry under its consumed activation.

Only a complete, verified canonical stage may enter batch preparation. The batch's `prepare --mode live` takes `--normalized` **the normalization directory**, `--canonicalized` the completed derivative directory, `--readiness` the current batch readiness record and a fresh `--output`. Its readiness record binds current source hashes and passing core, normalizer, canonicalizer, batch, 62-regression and actual worker-environment receipts. Both original and derivative provenance remain bound; one does not replace the other.

The batch has a separate 7,200 charged-second cap: 900 QA, at most 6,000 execution seconds and 300 report reserve. Its fresh cutoff is at most two hours ahead. It locks all 70 current initial predictions before opening fitting targets in a separate privileged worker; historical replies cannot substitute. It then locks all 140 simulated replies and requests, executes each distinct required crop once, and scores only after all required predictions are locked. No fitting, tuning, screening, redraw or automatic retry occurs.

## Reading the evidence

After the closed batch verifier passes, create an aggregate-only cached report:

```sh
PYTHONDONTWRITEBYTECODE=1 ../time-series-benchmark/.venv/bin/python -B \
  scripts/run_studio_routing_benchmark.py verify --prepared outputs/CLOSED_BATCH

python3 -B scripts/report_studio_routing.py \
  --prepared outputs/CLOSED_BATCH --output outputs/routing-report-NEW
```

The report command emits Markdown and JSON plus a complete-run policy CSV. It reads recorded result/resource artifacts and their seals, without opening annotations or running models. It does not replace the batch verifier's quality reconstruction or an independent process-identity audit. An incomplete family produces a cost/closure report with no quality table, even if provisional scoring files remain. [Five cached-report process checks](../reports/studio-routing-preparation-20261026/reporting-QA.json) passed using synthetic evidence only.

Keep integrity, operational completion and quality separate. An incomplete family retains all 140 dispositions and actual costs but cannot publish a complete quality comparison. A successful completion reports all four controls, hits/140, mean IoU, source-paired harms/rescues, unresolved and coverage diagnostics, logical calls versus actual shared work, cache status, memory and immutable closure.

Padding diagnostics use the prelocked original video extent to describe positive-duration intersections with a synthetic tail. Endpoint contact alone does not count. Target and selected-window intersections are separate; neither changes the 140-episode denominator or supplies information to inference.

The new canonical/batch verifiers require their exact current source and local paths. They are not portable historical-archive verifiers. The separate [studio archive verifier](studio-method-and-replay.md) supports its documented closed-session archives; prediction-only [natural traces](../reports/video-studio-natural-20261026/traces/README.md) support standard-library replay without media or models. Neither reproduces model tensors, authenticates a person or establishes held-out/human benefit.


## October results and paper build

The [completed comparison](../reports/studio-routing-20261027/summary.md) closes both real stages and preserves all 140 intents. Its self-contained `reports/studio-routing-20261027/replay/` directory includes all nine required files in the source candidate, including plain `records.json`; ZIP compression is optional for transport. From the project root, with Python3.12:

```sh
mkdir -p outputs
python3.12 -I -B reports/studio-routing-20261027/replay/replay.py --output outputs/portable-replay-NEW.json
```

This needs no installed packages, media, model weights or labels. The [actual empty-environment receipt](../reports/studio-routing-20261027/portable-replay.json) records all 560 replays and absent numerical packages. The older four-trace natural illustration remains a separate preserved example.

The October paper uses TeX Live with `flushend` from the 2025-or-later distribution; the verified host uses TeX Live2026. The slides use the existing Beamer/lmodern style and the included generated-fixture screenshot. From this directory, use fresh build directories:

```sh
mkdir outputs/paper-rebuild-NEW
pdflatex -interaction=nonstopmode -halt-on-error -output-directory outputs/paper-rebuild-NEW docs/paper/bounded-feedback-recovery-20261027.tex
pdflatex -interaction=nonstopmode -halt-on-error -output-directory outputs/paper-rebuild-NEW docs/paper/bounded-feedback-recovery-20261027.tex
mkdir outputs/slides-rebuild-NEW
pdflatex -interaction=nonstopmode -halt-on-error -output-directory outputs/slides-rebuild-NEW docs/presentation/studio-routing-20261027.tex
pdflatex -interaction=nonstopmode -halt-on-error -output-directory outputs/slides-rebuild-NEW docs/presentation/studio-routing-20261027.tex
```

The [paper receipt](../reports/paper-review-studio-20261027.json) and [slide receipt](../reports/presentation-review-studio-20261027.json) record six pages each, resolved references, no box warnings and every rendered page inspected. The October narration (`docs/studio-presentation-script-20261027.md`) has 370 words. Its delivery time was unverified, and the recording and authorship review were still pending at that stage.
