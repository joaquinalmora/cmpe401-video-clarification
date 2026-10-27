# Short retry — ready when needed

Two practice examples, then six reviews. Allow roughly 5–10 minutes including practice; this estimate has not been timed with a participant. Nothing needs to be running until it is time to do the exercise.

## What to do

1. Read the **search goal**: one particular moment, or every matching moment.
2. Watch both A and B. First select every clip that fits the original words. Then decide whether to ask, answer directly, or return all matches. Choose “Not sure” whenever needed.
3. Save your first impression. Now the draft question and an invented specific target appear. The target is new information; your second answer may differ from your first.
4. Judge which clips fit that target, whether the question mentions things you can actually see, and whether asking would help with the original request and goal. A visible difference does not automatically make a question useful.
5. Save. During practice, read the explanation and press **I understand — continue**. It explains the draft's reasoning, not a score. Disagree if the clips do not support it. Review examples unlock after both practice examples are saved.
6. Finish the six reviews and export. The file is `clarification-retry-v2-human-answers.json`. Partial export is allowed. Practice responses are in a separate section and do not count toward the six reviews.

Your first-round export stays unchanged. This is a retry with previously seen footage, not a fresh independent test. No answers are preselected; no model training happens here.

## Preparation and later launch

Files are already built under `outputs/clarification-retry-v2/`. To rebuild without a server:

```bash
.venv/bin/python run.py build-clarification --set retry-v2
```

Only when ready to run the exercise:

```bash
.venv/bin/python run.py review-clarification --set retry-v2
```

Then open http://127.0.0.1:4012. Stop with Ctrl+C. Developer QA uses `?mode=qa` with separate storage and synthetic export provenance. The first round remains available separately using `--set draft-v1`.

The new page has not yet been tested interactively in a browser: preparation was deliberately offline. Check practice explanations, saving/reloading, video seeking, and export in QA mode before the human retry.
