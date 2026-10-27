# Durable collection for new runs

Use `clarify_video.durable_collection.collect(planned, identity, state_path,
result_path, config, process, max_cases=None)`. Each planned dictionary needs a
unique `qid`. `identity` contains the hashes or IDs of the frozen inputs that
the caller wants checked on resume. The collector also hashes the full plan
and config. Use new state and result paths for each experiment; existing v2
results are unchanged.

The processor is `process(row, ledger, persist)` and returns a completed row
with the same `qid`. It should call `persist()` whenever it changes the shared
ledger and before any network I/O. The existing `download_budgeted` function
uses this callback. Saved network reservations form a high-water mark, so
refunds of unread bytes are deliberately not subtracted. This can use budget
faster, but a crash cannot erase possible payload consumption.

The state file atomically stores the budget, completed rows, failures, and an
in-flight qid. A clean `max_cases` or low-disk pause can resume. Reaching the
payload or active-time cap writes a terminal result with unattempted rows. On
restart after a process dies in a case, that case becomes `failed_interrupted`;
the remaining active-time budget is charged and the other cases are reported
as unattempted. This is conservative because elapsed work since the last
durable save cannot be reconstructed. No interrupted or failed qid is retried.

Run `PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -p test_durable_collection.py -v`
to repeat the subprocess-kill recovery check.

The active-time guard is checked between cases and includes model initialization. It does not preempt an in-progress download/inference; a single case can cross the limit before remaining cases are finalized. HTTP read timeouts and per-clip payload bounds remain enforced.
