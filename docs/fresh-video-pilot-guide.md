# Fresh-video pilot

Open http://127.0.0.1:4013 after starting the server. Use human mode (no `?mode=qa` on the URL).

For each of six different videos:

1. Read the search description and imagine wanting that event. Say if the description is unclear.
2. Watch the first result. The quick preview is only a short sample; play the full predicted segment if needed. Judge the event and its timing, then save.
3. Check the retrieved alternatives. Keep A if the original was best, choose a better alternative if it fits, or choose “None of these” / “Not sure.” Save and move on.
4. Export your answers when finished: `fresh-retrieval-v1-human-answers.json`.

No explanations or invented targets appear midway. These are real model candidates, and keeping the first result is a useful outcome. Some full predictions are long; stop and mark “Not sure” rather than guessing if reviewing them is impractical. This is a prompted search exercise, not a test of your memory.

Preparation and launch:

```bash
.venv/bin/python run.py build-interaction
.venv/bin/python run.py serve-interaction
```

Preparation records the six-source manifest before downloading/predicting, caps downloads at 270 MB and 45 MB per clip, and reuses the saved run on subsequent builds. The first two review rounds on port 4012 stay separate. No new model downloads are required when using the existing environment.

After receiving a human export:

```bash
.venv/bin/python run.py analyze-interaction --answers /absolute/path/to/fresh-retrieval-v1-human-answers.json
```

The comparison is descriptive replay of direct/always/gap decisions using recorded choices; it does not turn synthetic answers into human evidence. QA uses `?mode=qa`, separate browser storage, and a separate filename.
