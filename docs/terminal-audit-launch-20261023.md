# Run the frozen audit from the network-enabled Terminal

The user's `outputs/intent-network-terminal-check/receipt.json` reports HTTP200 for the first pinned TRAIN media URL. The agent worker still fails DNS for the same mirror. These are different execution environments; the successful Terminal check does not change the worker sandbox's networking.

From the video project root, run this **in the same normal Terminal where the network check passed**:

```sh
../time-series-benchmark/.venv/bin/python -B scripts/launch_intent_audit.py
```

The launcher uses the accepted time-series supervisor environment, validates the existing source/input/runtime freeze and lifecycle receipt, creates a uniquely named output directory, and writes a fresh activation. Its initial JSON prints the exact `run_dir`. It then runs the original/crop audit in the foreground and prints a final JSON result. Keep that Terminal open; after it finishes, provide the final JSON (or its `run_dir`) for cached verification and Astra's scientific interpretation.

The cap is **2,400 charged seconds**, including a conservative600-second setup/QA debit and45-second ending reserve: at most1,755seconds remain for workers and intervening controller work. Numerical threads=2 and sampled process-tree RSS≤3GB. The absolute cutoff is at most45minutes after launch and never beyond the authorized local day. The current saved availability is October23,2026; the launcher refuses real execution on another date. Use a fresh independently authorized stage for later work, never a reset of this ledger.

Both stages use the fixed 197 annotation-eligible TRAIN/development sources within the original400-source plan. Source/query/intent choices, original/filter/crop controls, screening denominator and support thresholds remain unchanged. No learned fitting or confirmation is activated. Missing network, changed files/runtime, consumed activation, unexpected errors or resource stops preserve evidence and refuse automatic retry. On completion, the offline verifier checks the retained controls/provenance and ledger before launcher success is reported.

The launcher snapshots its own source/hash and the manifest identity in `terminal-launch.json`. All data, receipts and outputs remain under its new implementation output directory. Do not edit source/configuration while the real run is active. A successful scientific audit and Astra review determine whether a separate later study is worthwhile; user availability alone does not reopen confirmation or failed/closed studies.

Preparation can be checked without network, activation or model execution:

```sh
../time-series-benchmark/.venv/bin/python -B scripts/launch_intent_audit.py --prepare-only
../time-series-benchmark/.venv/bin/python -B tests/e2e_intent_terminal_launch.py --output outputs/intent-launch-check-NEW
```

These metadata checks do not establish real prediction quality or prove a successful full-cohort execution. The current agent-worker launch attempt produced `blocked_before_activation`, with no model worker/ledger or consumed activation; preserve that refusal instead of reusing it.
