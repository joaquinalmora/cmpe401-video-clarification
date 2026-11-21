"""A failed visual worker should leave its receipt and the next source should still run."""

import importlib.util
import json
from pathlib import Path
import tempfile
import time
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("runner", HERE / "run_cohort.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    # Child processes represent source-bound preparation and inference. No model is loaded.
    (root / "live.py").write_text("import sys\n")
    (root / "answer.py").write_text(
        'import sys\nraise SystemExit(3 if "bad" in sys.argv else 0)\n'
    )
    jobs = [
        dict(id=v, media=v, request="q", out=str(root / "run" / v))
        for v in ["bad", "good"]
    ]
    deadline = datetime.fromtimestamp(time.time() + 70, timezone.utc).isoformat()
    status = runner.run_jobs(jobs, root / "run", deadline, root)
    assert status == 1
    rows = json.loads((root / "run/coverage.json").read_text())
    assert [r["status"] for r in rows] == ["failed", "finished"]
    assert rows[0]["stage"] == "inference"
    expired = datetime.fromtimestamp(time.time() - 1, timezone.utc).isoformat()
    assert runner.run_jobs(jobs, root / "closed", expired, root) == 1
    rows = json.loads((root / "closed/coverage.json").read_text())
    assert all(r["status"] == "unattempted" for r in rows)
    print("One source failed, the next ran, and expired availability started neither.")
