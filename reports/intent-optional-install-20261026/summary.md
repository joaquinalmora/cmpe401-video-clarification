# Optional numerical dependency installation — October 26, 2026

Fresh installation remains **unverified**. A new local Python environment was created, but an isolated public-PyPI binary-only installation of the exact optional NumPy/SciPy lock returned `No matching distribution found for numpy==2.5.3` in 0.534 seconds. This receipt does not establish whether the cause is index/network access or package availability; no dependency versions were changed. [Exact command/result](receipt.json), [installation log](install.log).

The existing numerical environment actually reports NumPy 2.5.3 and SciPy 1.18.1 and passed the new synthetic solver/stage checks. That is reused-environment evidence, not a fresh optional installation. The separate October 23 normal-Terminal main-lock installation remains valid in its original scope. No real data/model processing, fit or final scoring was performed by this installation check.

The failed new environment and logs are retained at `outputs/intent-optional-reproduction-20261026/`. A later environment with access to the exact packages is needed to finish this optional setup check. No scientific activation may be replayed to verify installation.
