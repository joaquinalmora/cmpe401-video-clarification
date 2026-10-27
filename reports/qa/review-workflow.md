# Review workflow check — September 21, 2026

Checked in the Codex in-app browser at localhost port 4011, separate from the user-facing port 4010 browser-storage origin.

1. Entered `Unsure / cannot judge`, candidate `Unsure`, and the note `QA ONLY — saving, reload, and export test. Not a research annotation.` for query 4029.
2. Saved the review and reloaded the page.
3. Confirmed the visible progress was 1/30, the entry was marked previously saved, both choices were restored, and the QA note was intact.
4. Clicked Export review labels. Parsed the resulting `qv-val-30-seed-401-human-review.json` in the local Downloads folder and verified its run ID, one label, saved field values, false reference-exposed flag, and QA note.

The current exporter calls browser reviews `human_manual_review`; this QA entry is synthetic testing, not human research data, despite that generic export field. It is not imported into training or scored as a participant response. The test label remains only in the QA browser origin and its marked export. No research labels have been collected.

Timestamp seeking was separately fixed and visually verified at the September 19 checkpoint. Mobile layout and multi-browser compatibility have not been comprehensively tested.
