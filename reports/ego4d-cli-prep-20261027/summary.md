# Ego4D CLI preparation, October 27, 2026

Access-independent preparation only. `ego4d==1.7.3` (latest on PyPI) was installed into a separate `.venv-ego4d` (Python 3.12, 18 packages, [lock](requirements-ego4d.lock.txt)). Only `--help` was run, plus a source read. **No credentials, AWS profile, manifest, annotation or media were accessed or downloaded.**

Findings from the installed CLI ([help](ego4d-help.txt) and `ego4d/cli/config.py`, `download.py`, `manifest.py`) that corrected the M4 download plan:

- **Benchmark filter values are `EM`, `FHO`, `AV`.** NLQ belongs to Episodic Memory, so the plan uses `--benchmarks EM`. The earlier draft's `nlq` was not a valid value.
- **Video datasets are `full_scale`, `clips`, `components/videos` and `video_540ss`.** There is no downscaled *clip* dataset, so the M4 rendition is `clips`.
- **The default version is `v2_1`.**
- **`--video_uid_file` exists** and is mutually exclusive with `--video_uids`. For video datasets, any requested UID missing from the manifest raises an error, and uppercase UIDs are rejected. A mistaken list therefore fails loudly instead of widening the download. UID filtering does not apply to file datasets such as `annotations`.
- **`-y` skips the confirmation prompt;** the plan omits it, so the size estimate is shown first.
- **`--aws_profile_name`** selects credentials from `~/.aws/credentials`. The user sets this up outside chat.

Still unverified until access: whether the clips manifest's UID column holds NLQ `clip_uid` values, and whether `--benchmarks EM` narrows the annotations download. The M4 study-path E2E (9/9) checks the corrected plan; see the [study-path guide](../../docs/nlq-study-path.md).
