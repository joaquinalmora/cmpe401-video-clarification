"""The inference plan must reconstruct eight requests without opening scoring keys."""

import json
from pathlib import Path
import hashlib
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as work:
    root = Path(work)
    requests = root / "requests"
    requests.mkdir()
    manifest = []
    for i in range(8):
        case = f"{i}-1"
        raw = json.dumps(
            {"question": f"Question {i}?", "choices": ["a", "b", "c", "d", "e"]}
        ).encode()
        (requests / f"{case}.json").write_bytes(raw)
        manifest.append(
            dict(
                id=case, video_id=str(i), request_sha256=hashlib.sha256(raw).hexdigest()
            )
        )
    (root / "manifest.json").write_text(json.dumps(manifest))

    def plan():
        return subprocess.run(
            [
                sys.executable,
                "-B",
                str(HERE / "run_cohort.py"),
                str(root),
                str(root / "media"),
                str(root / "out"),
                "--plan-only",
            ],
            capture_output=True,
        )

    result = plan()
    assert result.returncode == 0, result.stderr
    rows = json.loads(result.stdout)
    assert len(rows) == 8 and len({row["id"] for row in rows}) == 8
    assert not (root / "out").exists()
    p = next((root / "requests").iterdir())
    p.write_text("{}")
    assert plan().returncode != 0
    print("Eight blind requests planned; changed request refused.")
