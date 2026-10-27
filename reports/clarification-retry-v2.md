# Clarification retry v2 — prepared September 21, 2026

Status: built offline; zero v2 human responses. No server was started. The previous project listener was stopped at the user's request to keep preparation offline.

## Changes based on the first review

Two practice examples (train and wave-height map) explain useful versus unnecessary questions after the reviewer saves both stages. Inline instructions distinguish matching the original words, choosing an action, matching the disclosed target, visual grounding, and usefulness. Each case states a one-moment or all-matches search goal before the first response. The six reviews remain ungraded, with no answer preselected.

| New ID | Prior case | Purpose / revision |
| --- | --- | --- |
| P01 | C07 | Explained train practice: plausible ambiguity for a single intended moment. |
| P02 | C09 | Explained map practice: specific request; visible distinction need not justify a question. |
| R01 | C06 | Food preparation; clearer cutting-only intent, mixing preview narrowed to 85–88 seconds. |
| R02 | C12 | All beach views; explicit all-matches goal. |
| R03 | C04 | Rejected souvenirs example reframed as a particular shop display; visible hanging woven bags versus small items on white shelves; shelf preview narrowed to 7–9.5 seconds. Still unverified. |
| R04 | C08 | Previously missing food response; previews narrowed to 45–47 and 121–123 seconds. |
| R05 | C10 | Specific child request as a no-question control. |
| R06 | C05 | Water-view case with explicit single-moment goal. |

Practice order is fixed. Review order uses seed 401: R05, R03, R02, R06, R01, R04. Review sequence is chosen before new answers. Neither practice nor review author hypotheses are validated labels. The rationale should not be read before doing the retry.

## Provenance and limits

All eight source videos remain distinct and belong to the original 16-source adaptation training partition. No new downloads, model predictions, training updates, or held-out data were used. Existing contact sheets and new midpoint thumbnails were inspected for the revised food/shop previews; this is sampled-frame inspection, not full-motion human verification. Rejecting a distinction remains a valid outcome.

These are repeated/revised stimuli, not blind first impressions. Explicit search goals deliberately change the original ambiguity; do not compare v1 and v2 percentages as a measured improvement. Practice explanations also teach the task. The specific target is still revealed during stage two, so the review cannot measure interaction-effectiveness gains.

The unchanged v1 protocol and generated page are retained. V2 has its own protocol, output directory, set ID, revision-based browser key, and filename. Practice answers export as `practice_records`; only the six review cases enter `records`, `completed_count`, and `total_cases`. Exports with practice use schema 2 and include a prior-exposure warning. QA remains separately tagged `qa_synthetic`. No browser storage was reset and no first-round answers were edited.

## Checks

- New regression checks failed before implementation, then passed: practice/review export separation, gating reviews on saved practice, practice order, protocol validation, and separate build destinations.
- 27 Python tests and 7 JavaScript state tests passed; application JavaScript syntax checked.
- Offline build completed and all 16 thumbnails and eight media links resolve.
- First-round protocol and raw answer preservation checked before checkpoint.
- Interactive browser QA is deferred until a later authorized launch; no claim of new UI playback/export verification yet.

Next: run browser QA with synthetic answers at launch, then the human practice and retry. The learned clarification policy remains unimplemented.

## Launch verification — September 21

The retry server was started on localhost port 4012 at the user’s request. In-app browser QA verified hidden questions before first save, restoring a partial answer after reload, explanations after both practice saves, review unlocking, saving one review and advancing, and download export. Parsed QA export: schema 2, `qa_synthetic`, one review (R05) and two separate practice records (P01/P02). The QA export is retained in ignored `outputs/clarification-retry-v2/`. Candidate B selection showed the expected 1:58–2:06 interval in the train practice; full playback/codec behavior across all clips and Brave was not comprehensively tested.

Human mode was opened at http://127.0.0.1:4012 and visibly showed 0/2 practice and 0/6 reviews, with no answers prefilled. Desktop layout was inspected. The server runs separately from the temporary command session; no login service was installed.
