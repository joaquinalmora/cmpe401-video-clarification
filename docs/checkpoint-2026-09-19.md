# Checkpoint — September 19, 2026

## Working choice

Interactive video search for CMPE 401: locate a requested moment, then investigate whether one grounded clarification choice improves retrieval. Music is parked as a backup. The professor encouraged feasibility pilots, according to the project discussion; the final experimental scope still needs to be settled.

## Saved work

- Local repository with reproducible setup, pinned data/model provenance, bounded downloads, cached features, inference, evaluation, and a review interface.
- Completed the fixed 30-video exploratory validation baseline: first candidate correct on 14/30, any of the first three on 19/30, at temporal IoU >= 0.5. See the retained report and predictions.
- All assets needed for the existing run are stored locally in ignored folders. Source, manifests, reports, and instructions are versioned; videos, weights, environments, and caches are not.
- Review interface provides candidate playback, thumbnails, manual judgments, and label export controls. Added byte-range serving after browser testing found timestamp seeking was broken; playback at the selected candidate timestamp was then visually verified.
- All 13 automated tests passed. Browser label persistence/export has not yet been fully verified; no research annotations or clarification gains are claimed.

## Resume

From the repository root, run `.venv/bin/python run.py serve` and open http://127.0.0.1:4010. Use `run.py` for repository commands; it loads the local source explicitly.

1. Finish checking label save/reload/export, keeping QA-only entries separate from research labels.
2. Manually review 5–10 varied cases, including first-choice hits, ranking errors with a good alternate, and missing-candidate failures.
3. Define the intended target and distinguish ambiguity from requests with several valid moments.
4. Prepare a small source-grouped training/development experiment for the temporal localizer. Keep validation/test references out of training.
5. Only after this evidence, define a small clarification dataset and compare a learned policy with always-ask, never-ask, and simple uncertainty rules.

## Limits

The expanded run used an unchanged pretrained checkpoint and frozen encoder on CPU. It is not fine-tuning, independent test performance, or a learned question system. The 19/30 best-of-three result is oracle candidate coverage, not achieved interactive accuracy. The videos came from a pinned community mirror; hashes and durations were checked, but equivalence to the original archive was not independently authenticated. No paid compute, remote repository, publication, or deployment was created.
