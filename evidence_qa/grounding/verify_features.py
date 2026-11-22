"""Process E2E for features.py, written before it. Failures to catch: a Flash file skipped instead of converted,
frame embeddings that do not cover 1 s windows or are unnormalized, text embeddings misaligned with
questions or choices, the red frames not matching the red choice, and an overwritten output."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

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
        questions[vid] = [
            dict(qid="0", question="What color is the signal light?", choices=["blue", "red", "green"]),
            dict(qid="1", question="What is shown?", choices=["a dog", "a light", "a car", "a tree", "a cup"]),
        ]
    # Real NExT-GQA Flash files can have odd dimensions (500x375), which H.264 4:2:0 rejects without scaling.
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=161x91:rate=2:duration=6",
                    "-c:v", "flv", "-f", "flv", str(clips / "1003.mp4")], check=True)
    questions["1003"] = [dict(qid="0", question="What is shown?", choices=["bars", "a dog"])]
    (out / "questions.json").write_text(json.dumps(questions))
    command = [sys.executable, "-B", str(HERE / "features.py"), str(out / "questions.json"), str(clips),
               str(out / "features")]
    proc = subprocess.run(command, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr[-2000:]
    receipt = json.loads((out / "features" / "receipt.json").read_text())
    assert receipt["converted"] == ["1002", "1003"] and receipt["missing"] == [], receipt
    for vid in ("1001", "1002"):
        data = np.load(out / "features" / f"{vid}.npz")
        frames, windows = data["frames"], data["windows"]
        assert frames.shape == (12, 512) and windows.shape == (12, 2) and windows[-1, 1] == 12
        assert np.allclose(np.linalg.norm(frames, axis=1), 1, atol=1e-4)
        assert data["question"].shape == (2, 512) and data["answers"].shape == (2, 5, 512)
        assert data["choice_count"].tolist() == [3, 5] and not data["answers"][0, 3:].any()
        red = frames @ data["answers"][0, 1] - frames @ data["answers"][0, 0]
        assert 5 <= windows[red.argmax(), 0] < 7, (vid, red)
    assert subprocess.run(command, capture_output=True).returncode != 0
    result = dict(status="passed", checks=["Flash files converted and recorded, including odd dimensions", "12 normalized 1 s frame embeddings",
                  "question and padded choice embeddings aligned", "red frames match the red choice", "overwrite refused"])
    (out / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
