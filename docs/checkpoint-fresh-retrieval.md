# Checkpoint — fresh retrieved-choice pilot

Six different source videos, unchanged pretrained localizer, three automatically retained candidates each. Served on http://127.0.0.1:4013. Prior port 4012 reviews and their answers remain separate.

- `reports/fresh-retrieval-v1/manifest.json`: source selection before inference, exclusions and fixed settings.
- `reports/fresh-retrieval-v1/predictions.json`: actual model results, intervals/scores, references and timing.
- `reports/fresh-retrieval-v1/summary.md`: findings and browser/test coverage.
- `docs/fresh-video-pilot-guide.md`: user flow and replay command.
- `docs/automatic-policy-training-plan.md`: automatic data generation and policy training protocol; see its latest status.

33 Python and 9 JavaScript state tests pass. Browser QA verified the first-save/reveal/reload/selection/export path with a synthetic record. Human review is complete as of September 22: six clear targets, six first-result matches, four retained A selections and two uncertain final choices. See `reports/fresh-retrieval-v1/human-review-2026-09-22.md`.

The fixed six-case sample has 6/6 top-1 reference matches; keep this result, do not replace samples to manufacture gains. A larger automatic training batch must contain a checked mix of repairable and non-repairable retrieval cases before the first policy fit. New source groups for final evaluation will still be required.

The validated human export is preserved unchanged in ignored `outputs/human-reviews/fresh-retrieval-v1-human-answers-a0d3ccbf82ca.json`. The descriptive replay reports direct: 0 questions / 6 reference matches; always: 6 questions / 4 matches / 2 unresolved; gap: 1 question / 5 matches / 1 unresolved. Unresolved is not an incorrect segment. No improvement from asking was observed in this batch. This human-pilot checkpoint predates the automatic-policy stage. The generator and fitter are now implemented; current progress and audit/results are recorded in `docs/research-log.md` and `reports/policy-oracle-v1/`.
