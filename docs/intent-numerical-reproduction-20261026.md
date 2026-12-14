# Numerical mechanism reproduction — October 26, 2026

The historical wrapper requires a shared workspace with the video, YOLO and time-series projects as sibling directories. The original parent-level helpers are outside this repository. In that workspace, the controller uses the time-series Python environment with `psutil`, while numerical workers use the video environment. The scientific wrappers use Darwin's scoped process API and `caffeinate`; cross-platform execution of those wrappers is unverified. The mathematical solver process fixtures do not require models, media or participant data.

## Dependencies and synthetic verification

Install the unchanged video main lock, then the additive [optional numerical lock](../requirements-readout.lock.txt). Do this in a fresh environment, not by changing the frozen evidence environment:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt -r requirements-readout.lock.txt
.venv/bin/python -m pip install --no-deps --no-build-isolation -e .
```

These are prospective setup instructions for an independent source copy. Main-lock installation has an actual [fresh-environment receipt](../reports/fresh-main-environments-20261023/summary.md). The [October 26 public-PyPI optional installation attempt](../reports/intent-optional-install-20261026/summary.md) did not obtain a matching NumPy distribution, so fresh optional installation remains unverified. Local installed versions and their numerical libraries are hash-bound by the experiments; no version substitution is claimed.

Run the mathematical process suite from the video project, choosing a new output path on each invocation:

```sh
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 \
  .venv/bin/python -B tests/e2e_intent_newton_solver.py --output outputs/newton-math-NEW
```

It produces JSON/log artifacts for analytical optima, rank-deficient/ill-conditioned features, active-bound release, covariance derivatives, full-episode weighting, runtime/stall handling and Armijo/fallback recovery. The real stage's [seven-check receipt](../reports/intent-newton-20261026/solver-e2e.json) is retained. No real study inputs are needed.

On the documented macOS sibling setup, first create the shared coordination directory in the **independent copy**. Source exports omit operational output directories. This creates a fresh mutex location; it does not copy or reset an experiment ledger:

```sh
mkdir -p ../outputs/phase2-pilots-20261015
```

Then the full synthetic wrapper check is:

```sh
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 \
  ../time-series-benchmark/.venv/bin/python -B tests/e2e_intent_newton_stage.py --output outputs/newton-stage-NEW
```

It constructs synthetic parent checkpoints and exercises the numerical-only stage, including live phase limits, exact warm starts, immutable parent preservation, actual holdout refusal and absence of scoring. The [13-check receipt](../reports/intent-newton-20261026/stage-e2e.json) is evidence for the frozen implementation. These fixtures include small synthetic fits; they do not process real video/model assets or actual study targets.

## Scientific evidence and local assets

The [completed numerical report](../reports/intent-newton-20261026/summary.md) binds the fixed 70-source/140-episode problem and retained original 24-source internal holdout. Raw compact features/banks, coefficients, media/model caches, operational ledgers and copied supervision are ignored local assets. The source export supplies code, protocols, reports and explicit omitted-link classifications; it is not an asset-complete reproduction or proof of full scientific retraining.

Do not execute historical production invocations in the evidence checkout. Their activations are consumed and their parent/source identities are frozen. Independent scientific reproduction needs restored assets, reviewed new identities and source/input bindings, and its own current finite execution window. It must preserve all screening failures and fixed source choices. Copying or resetting an old ledger is not reproduction.

The [separate internal assessment protocol](intent-internal-assessment-20261026.md) retains its own prediction-before-label boundary, immutable exposure claim and unchanged scorer. A numerical certificate alone never releases labels. Confirmation, earlier final sets and participant/browser storage remain outside these reproduction commands.
