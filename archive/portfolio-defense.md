# Explaining the project in an interview

Use this as an authorship review aid, then explain the implementation in your own words. The [résumé draft](portfolio-description.md), [method](../docs/studio-method-and-replay.md), [verified comparison](../reports/studio-routing-20261027/summary.md) and [reproduction guide](../docs/studio-routing-reproduction.md) contain the supporting evidence.

## What did you build?

The project wraps attributed, frozen Moment-DETR/CLIP retrieval in a local interactive studio. The project code implements the session state machine, one-reply routing, physical crop requests, model adapter, interface, process supervision, immutable provenance, replay and evaluation. The pretrained encoders and localizer are upstream work; do not imply that you invented or trained them.

## Why compare routing with filtering?

A categorical reply can eliminate incompatible proposals without another model call. Recovery should justify its extra computation against that cheap control. The comparison therefore holds the sources, queries, simulated replies and common media preparation fixed, and measures original ranking, filtering, recovery only when filtering is empty, and always searching.

Filtering and conditional recovery each obtained 83 hits out of 140 intents. Compatible originals existed for 139 intents, so conditional recovery searched only once. Its replacement had IoU 0.309886 and remained a miss. Another 56 filtering errors already had compatible originals; the empty-support trigger cannot address them. This explains the trigger's limitation without claiming a better confidence estimate. Always searching rescued five filtering failures and harmed nine successes, yielding 79 hits.

These are reused fitting sources with perfect simulated replies, not held-out or human effectiveness evidence. Earlier learned extensions failed their locked advancement conditions. Preserve those findings rather than presenting the studio as a successful learned accuracy improvement.

## What makes the systems work substantive?

Requests carry source, clip, query, checkpoint and crop identities. Initial predictions are locked before fitting annotations are opened by a separate worker; simulated replies and crop plans are then locked before crop execution. Sharing identical crop requests saves physical work while retaining per-intent accounting. The actual comparison used 70 initial and 137 distinct crop requests, all cold.

Workers and helpers are tracked by PID plus creation time, avoiding ownership claims based on a recycled PID. Immutable activations, persistent call claims, resource ledgers and explicit failure dispositions prevent silent retries or pool replacement. The completed run stayed under its fixed two-thread recipe and recorded a 1.581 GB sampled process-tree peak. Sampling is not a proof of the instantaneous maximum, and cooperative supervision is not an operating-system security boundary.

## What does replay prove?

The nine-file snapshot includes recorded prediction-only inputs and copied decision-engine source. An isolated Python process without numerical libraries reproduced all 560 policy traces. This checks deterministic recorded decisions, identity joins and portability. It does not rerun encoders, independently authenticate an unsigned archive, reproduce retrieval quality without targets, or establish clean-clone scientific retraining.

## What remains yours to do?

Walk through an actual session and locate the routing, crop-coordinate mapping, ownership checks and replay entrypoint in source. Rehearse the three-minute narration aloud, record its duration and make the recording. Review every résumé and paper claim against evidence before publication. If you cannot yet explain a mechanism, study and exercise it before claiming ownership in an interview.
