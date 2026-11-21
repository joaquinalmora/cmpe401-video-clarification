"""Verify compound scoring with two references, a miss, and missing predictions."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / "keys.json").write_text(
        json.dumps(
            [
                dict(
                    id="a", answer_index=2, evidence_s=[[0, 1], [4, 8]], duration_s=10
                ),
                dict(id="b", answer_index=1, evidence_s=[[0, 2]], duration_s=10),
            ]
        )
    )
    dest = root / "preds/a"
    dest.mkdir(parents=True)
    (dest / "prediction.json").write_text(
        json.dumps(
            dict(
                coarse=dict(answer_index=2, evidence_s=[1, 2]),
                refined=dict(answer_index=2, evidence_s=[5, 7]),
            )
        )
    )
    raw = subprocess.check_output(
        [
            sys.executable,
            "-B",
            str(HERE / "score.py"),
            str(root / "keys.json"),
            str(root / "preds"),
        ]
    )
    r = json.loads(raw)
    assert r["planned"] == 2 and r["observed"] == 1 and r["missing"] == ["b"]
    assert r["coarse"]["answer"] == 1 and r["coarse"]["joint"] == 0
    assert r["refined"]["time"] == 1 and r["refined"]["joint"] == 1
    print("Compound scoring and missing-data checks passed.")
