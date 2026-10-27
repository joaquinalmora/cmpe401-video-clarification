# Draft clarification examples — September 21, 2026

**Status: ready for human validation; zero human research responses collected at preparation time.** Author hypotheses in the protocol are not verified labels. Read these author notes after doing the review to avoid seeing the draft categories in advance.

## Selection and provenance

Twelve examples use twelve distinct source videos from the 16-source adaptation training partition. They inherit its official-training-only provenance and exclusion of every official-validation source. No new media downloads were needed. Source query IDs identify the video provenance; the new requests, intended targets, questions, and preview boundaries are assistant drafts, not the original QVHighlights annotations.

The draft mix is eight intended ambiguity examples, two intended clear-request controls, and two explicit all-matches controls. This mix is a design choice to be checked, not an observed distribution. Choices were manually selected, not retrieved by the model. Review order is shuffled deterministically with seed 401; neutral A/B labels appear before the proposed question. Total offered preview duration across all 24 choices is 160.5 seconds, excluding replay and full-video viewing.

Broad video contact sheets and then three frames per proposed choice were inspected by the assistant. Several boundaries were shortened to avoid adjacent montage shots. This is sampled-frame visual inspection, not full-video human verification. Initial candidate inspection sheets are retained locally under ignored `outputs/clarification-inspection/`; the authoritative final intervals are in `protocols/clarification-draft-v1.json`.

| Case | Source query | Draft design |
| --- | --- | --- |
| C01 | 3023 | An order: sandwich or drink |
| C02 | 61 | A room: bedroom or piano room |
| C03 | 1684 | Storage: clothes drawer or bathroom shelves |
| C04 | 2074 | Shop souvenirs: bags or items on wall shelves |
| C05 | 3223 | Water view: darker balcony view or daylight cliffs |
| C06 | 8550 | Preparing food: cutting or mixing |
| C07 | 7764 | A train: full-size carriage or model |
| C08 | 2249 | Food: display case or plated meal |
| C09 | 9343 | Clear control: wave-height forecast map |
| C10 | 7536 | Clear control: child beside toys |
| C11 | 7462 | All-matches control: YouTube pages |
| C12 | 2186 | All-matches control: aerial beach views |

## Two-stage protocol

First, record which shown choices match the request and whether the reviewer would ask, answer directly, return all matches, or report no match. No question, intended target, or expected category is shown. Save that first impression before revealing the next stage.

Second, reveal the proposed question, neutral-option descriptions, and invented target scenario. Collect target support, whether distinctions are visually grounded, perceived usefulness, and optional corrections. The first impression is locked after exposure; the second-stage review remains editable. Neither answers nor expected labels are preselected.

Because the intended target is disclosed for example validation, second-stage choices **must not be reported as measured interactive retrieval improvement**. A later effectiveness experiment needs its own participant protocol and held-out source groups. All derived examples from the same source must remain in one partition. Do not treat a rejected or unsure example as accepted training data.

## Separation and persistence

Assistant hypotheses stay in `protocols/clarification-draft-v1.json` as `assistant_draft`, with `human_verified: false`. The served payload omits expected target/category labels. The intended target text exists in the payload for stage two but is not displayed until the first impression is saved; this is a UI sequencing protocol, not cryptographic blinding. No model or policy consumes reviewer answers in this exercise.

Human exports use `human_manual_review`; `?mode=qa` uses a different storage key and exports `qa_synthetic`. The storage key also includes a hash of the complete draft specification, so changing requests or intervals creates a fresh review revision instead of silently reusing old answers.

## Verification

- 25 Python regression tests and five JavaScript state tests passed.
- Browser QA confirmed the question and target were hidden initially; saving revealed them and locked the first response.
- Reloading a partially completed example restored the correct phase and first response.
- Saving stage two advanced to the next example with 1/12 completed.
- The downloaded QA export was parsed and checked: `qa_synthetic`, one completed C01 entry, retained initial response, and a QA-only note.
- Candidate playback at the selected moment and desktop layout were visually checked. No claim of comprehensive mobile or cross-browser testing.

QA records are not human research data. The human-mode page is delivered with no prefilled responses.
