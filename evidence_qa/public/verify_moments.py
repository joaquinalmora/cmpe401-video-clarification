"""Process E2E for dev_moments.py, written before it. Failures to catch: spans outside the video, a query
variant missing, the per-choice variant not covering every choice, a FLV source silently accepted, and an
overwritten output."""

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from verify_curves import clip  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    out = ap.parse_args().out
    out.mkdir(parents=True, exist_ok=False)
    cohort, clips, curves = out / "cohort", out / "clips", out / "curves"
    for d in (cohort / "requests", clips, curves):
        d.mkdir(parents=True)
    manifest = []
    for vid, fmt in [("1001", "mp4"), ("1002", "flv")]:
        clip(clips / f"{vid}.mp4", fmt)
        request = {"question": "What color is the signal light?", "choices": ["blue", "red", "green"]}
        (cohort / "requests" / f"{vid}-0.json").write_text(json.dumps(request))
        manifest.append(dict(id=f"{vid}-0", video_id=vid))
    (cohort / "manifest.json").write_text(json.dumps(manifest))
    np.savez(curves / "1001-0.npz", windows=np.array([[0, 6], [6, 12]]), scores=np.array([[0, 1, 0], [0, 2, 0]]))
    soon = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    command = [sys.executable, "-B", str(HERE / "dev_moments.py"), str(cohort), str(clips), str(curves),
               str(out / "moments"), "--available-until", soon]
    proc = subprocess.run(command, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr[-2000:]
    receipt = json.loads((out / "moments" / "receipt.json").read_text())
    status = {r["id"]: r["status"] for r in receipt["sources"]}
    assert status == {"1001-0": "finished", "1002-0": "unsupported_container"}, status
    result = json.loads((out / "moments" / "1001-0.json").read_text())
    assert set(result["variants"]) == {"question", "question_clip_answer", "best_choice"}
    assert result["clip_answer_index"] == 1 and len(result["per_choice"]) == 3
    for variant in result["variants"].values():
        a, b = variant["span"]
        assert 0 <= a < b <= 12.01, variant
    assert result["variants"]["best_choice"]["answer_index"] in range(3)
    assert subprocess.run(command, capture_output=True).returncode != 0
    summary = dict(status="passed", checks=["three query variants", "one localization per choice",
                   "spans inside the video", "FLV recorded as unsupported", "overwrite refused"])
    (out / "verification.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
