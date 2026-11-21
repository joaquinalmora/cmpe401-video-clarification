# Project instructions

- On takeover, read [the current course handoff](../HANDOFF.md), then [the project roadmap](docs/roadmap.md). For an explicitly requested participant task only, use [the preserved human-study checkpoint](docs/checkpoint-human-review.md). Dated protocols and result receipts are evidence, not current launch authorization.

- Working project: CMPE 401 interactive video localization. Music is parked.
- Keep the small pretrained baseline reproducible. Do not silently change model, encoder, sampling, or preprocessing and compare results as if they were the same experiment.
- Distinguish measured baseline results, manual human labels, simulated answers, and learned-policy results. Never report manual candidate selection or in-sample fitting as held-out improvement.
- Do not train on validation/test data. Group new splits by original source video, including all derived questions and segments.
  - Exception (owner decision, November 21, 2026): the NExT-GQA grounding heads in `docs/nextgqa-grounding-head-20261121.md` train on NExT-GQA validation labels and are scored once on the untouched test split; report them as not comparable with weakly supervised NExT-GQA results.
- No target intervals or future user answers in the policy's inference inputs.
- Keep media, weights, environments, generated pages, and caches out of Git. Preserve original upstream sources and licenses.
  - Exception (owner decision, November 21, 2026): the self-contained demo pages linked from the READMEs (`evidence_qa/reports/mdn-rabbit/`, `reports/evidence-qa-20261118/recipe.html`, `workflow_compare/reports/`, `workflow_recordings/*.html`) stay committed so they open from GitHub. Embedded footage must be generated or openly licensed and credited.
- Run `python run.py test` for logic changes. Use the local review page to verify interface changes.
- Start with short clips and one grounded clarification choice. Check the experiment plan before adding long-video search or free-form generation.
- Do not publish, push, create a remote, or contact anyone unless requested.
