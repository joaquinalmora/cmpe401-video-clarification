# Baseline diagnosis — September 21, 2026

## Numeric diagnosis

The original 30-query run is unchanged. At temporal IoU >= 0.5 against any individual annotated interval:

| Outcome | Queries |
| --- | --- |
| First-ranked hit | 14 |
| First-ranked miss, but a hit among ranks 2–3 | 5 |
| No hit among the first three | 11 |
| Hit anywhere among all retained candidates (up to ten) | 23 |

Four of the eleven top-three misses have a match farther down the ranking. Seven have no threshold-level match among any retained candidates. More choices increase oracle coverage, but this is not a measured interactive improvement. Offering ten choices could also impose unacceptable user effort.

Machine-readable results: [baseline_diagnostics.json](baseline_diagnostics.json). Reproduce with `python run.py analyze`.

## Six case inspections

These are **assistant inspections of sampled candidate/reference midpoint frames**, with references exposed. They are not human annotations, full-video reviews, ambiguity ground truth, or participant responses. The cases were deliberately selected to inspect two first-choice hits, two recoverable ranking errors, and two top-three misses. They do not estimate the frequency of visual failure types.

Local contact sheets are retained in ignored `outputs/diagnostic-frames/`. A single frame cannot establish action duration, unseen events, or a person's intent.

| Query ID | Observation | Working interpretation |
| --- | --- | --- |
| 1045 — food offerings in a green-roof building | First candidate and reference midpoint show the food-display area; alternate candidate shows a different food counter. The first interval reaches IoU 0.78. | Broad scene retrieval works here. Midpoints alone do not verify the roof or the whole browsing action. |
| 2721 — chef dices vegetables | First candidate and reference frames show vegetables being cut. Alternatives show a pot being stirred. First-candidate IoU is 0.63. | A concrete action cue distinguishes the matching scene. No evidence from these frames that clarification is necessary. |
| 7055 — looks inside the fridge | Candidate 2 and the reference show the open fridge. Candidate 1's midpoint shows a different part of the room; its 60–110s interval is overly broad relative to the 58–80s reference. Candidate 2 reaches IoU 0.67. | Ranking/boundary failure despite an already specific query. The wrong top candidate scores approximately 1.000 and the better candidate approximately 0.007: score-gap confidence alone can be misleading. |
| 6117 — toddler in car seat with yellow tablet | Candidate 1 shows a child near a play table; candidate 2 and reference show a child in a car seat. The tablet is not established by these midpoint frames. Candidate 2 reaches IoU 0.72. | A thumbnail choice could distinguish the scenes, but this does not prove the original request is ambiguous or that a learned policy would ask usefully. |
| 4029 — foot above glove compartment | Later candidate/reference midpoints show the same car scene with a raised leg. Candidate 2 spans 112.55–146.08s and overlaps both reference intervals, but its best IoU with either individual interval is about 0.48. | Threshold/boundary and multi-interval effects matter. A no-top-three-hit label does not establish semantic absence. Do not turn this automatically into an ambiguity example. |
| 8929 — man handles two-headed snake | Candidate 1 and reference midpoints show a man holding a snake. The sampled views do not establish the two-head attribute. Candidate 1 covers 131–150s versus the 108–146s reference, yielding IoU 0.36. | The correct scene may be partially retrieved but with poor boundaries. Choosing another existing candidate does not achieve the threshold here. |

## Decision

Proceed with a bounded localizer adaptation experiment before training an ask/choose policy. The baseline demonstrates useful candidate retrieval, but ranking, boundary quality, and multiple reference intervals all contribute to failures. Original benchmark captions must not be relabeled as ambiguous simply because the model misses them.

For clarification, the next data task is a small **human-checked** set of intentionally underspecified queries with an explicit intended target and distinct choices. Keep this separate from the six assistant diagnostic inspections. Start with one thumbnail choice; no language-model question generator is needed yet.
