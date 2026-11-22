"""Process E2E for baselines.py, written before it. Failures to catch: a Flash source missing from any method
instead of using its converted copy, a method or question absent from the predictions, spans outside the
video, the zero-shot method not coming from the original activation pipeline, and an overwritten output."""

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "public"))
from verify_curves import clip  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    out = ap.parse_args().out
    out.mkdir(parents=True, exist_ok=False)
    clips = out / "clips"
    clips.mkdir()
    questions = {}
    for vid, fmt in [("1001", "mp4"), ("1002", "flv")]:
        clip(clips / f"{vid}.mp4", fmt)
        questions[vid] = [dict(qid="0", question="What color is the signal light?", choices=["blue", "red", "green"])]
    (out / "questions.json").write_text(json.dumps(questions))
    subprocess.run([sys.executable, "-B", str(HERE / "features.py"), str(out / "questions.json"), str(clips),
                    str(out / "features")], check=True, capture_output=True)
    until = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    command = [sys.executable, "-B", str(HERE / "baselines.py"), str(out / "questions.json"), str(clips),
               str(out / "features"), str(out / "baselines"), "--available-until", until]
    proc = subprocess.run(command, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr[-3000:]
    predictions = json.loads((out / "baselines" / "predictions.json").read_text())
    assert set(predictions) == {"zero_shot_clip", "middle_half", "moment_detr_question"}, set(predictions)
    for method, cases in predictions.items():
        assert set(cases) == {"1001-0", "1002-0"}, (method, set(cases))
        for p in cases.values():
            a, b = p["span"]
            assert 0 <= a < b <= 12.01 and p["answer_index"] in range(3), (method, p)
    assert predictions["middle_half"]["1001-0"]["span"] == [3.0, 9.0]
    assert (out / "baselines" / "zero-shot" / "1002-0" / "worker-prediction.json").is_file()
    assert subprocess.run(command, capture_output=True).returncode != 0
    result = dict(status="passed", checks=["converted Flash source used by every method", "three methods, every question",
                  "spans inside the video", "zero-shot via activation pipeline", "overwrite refused"])
    (out / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
