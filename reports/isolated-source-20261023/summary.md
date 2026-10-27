# Isolated source verification — October 23, 2026

The verified source snapshot `outputs/cmpe401-intent-results-20261023/source` was copied to a disposable sibling-layout tree under the implementation directory. This project was checked from that tree; original source/data/final outcomes were not used as test fixtures. [Verification](verification.json) records exact scope and limits. Detailed commands, logs and artifacts remain locally at `../../../outputs/isolated-video-20261023/`.

All 340 selected snapshot file hashes remained unchanged. The copied video CLI, standard-library categorical-control checks, 17 preflight subprocess checks and all 62 required regressions passed. Package/module origins point into the copied tree. A wheel built from the copied source installed offline into a clean Python 3.12 environment with `--no-deps`; its installed console entrypoint and package origin passed. That verifies source packaging and CLI startup, not complete model dependency setup.

The fresh reporting-lock installation failed at public-PyPI DNS in the agent runtime. Numerical/regression checks explicitly reused installed project environments; no full clean-clone training is claimed. The historical October 17 reporting environment path no longer exists here, so it cannot be treated as a currently available runtime. No scientific model, dataset or participant artifact was loaded by these checks.

Historical outputs and protocols remain preserved. These checks improve evidence for portability but do not make ignored caches, weights or operational receipts part of a remote clone. Publication/submission remain separately authorized actions.
