"""Process E2E for score.py, written before it, on hand-computed cases. Failures to catch: IoU or IoP wrong,
multiple labeled spans not maximized, missing predictions dropped instead of scored as zero, grounded accuracy
using IoU instead of IoP, a bootstrap interval that is not paired or not seeded."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    out = ap.parse_args().out
    out.mkdir(parents=True, exist_ok=False)
    keys = [
        dict(video_id="a", qid="0", answer_index=1, evidence_s=[[0, 4], [6, 10]]),
        dict(video_id="b", qid="0", answer_index=0, evidence_s=[[2, 6]]),
        dict(video_id="c", qid="0", answer_index=2, evidence_s=[[5, 7]]),
    ]
    predictions = {
        # a: span [6, 8] -> IoU with [6,10] = 0.5, IoP = 1; b: [2, 4] -> IoU 0.5, IoP 1, wrong answer; c missing
        "good": {"a-0": dict(answer_index=1, span=[6, 8]), "b-0": dict(answer_index=1, span=[2, 4])},
        # a: [0, 10] -> IoU 0.4 with either span, IoP 0.4; b: [0, 8] -> IoU 0.5, IoP 0.5; c: [5, 7] exact
        "wide": {"a-0": dict(answer_index=1, span=[0, 10]), "b-0": dict(answer_index=0, span=[0, 8]),
                 "c-0": dict(answer_index=2, span=[5, 7])},
    }
    (out / "keys.json").write_text(json.dumps(keys))
    (out / "predictions.json").write_text(json.dumps(predictions))
    command = [sys.executable, "-B", str(HERE / "score.py"), str(out / "keys.json"), str(out / "predictions.json"),
               "--compare", "wide", "good", "--output", str(out / "scores.json")]
    proc = subprocess.run(command, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    scores = json.loads((out / "scores.json").read_text())
    good, wide = scores["methods"]["good"], scores["methods"]["wide"]
    close = lambda a, b: abs(a - b) < 1e-9
    assert good["missing"] == ["c-0"] and wide["missing"] == []
    assert close(good["mean_iou"], 1 / 3) and close(good["mean_iop"], 2 / 3) and close(good["iou_at_0.5"], 2 / 3)
    assert close(good["answer_accuracy"], 1 / 3) and close(good["grounded_accuracy"], 1 / 3)
    assert close(wide["mean_iou"], (0.4 + 0.5 + 1) / 3) and close(wide["iop_at_0.5"], 2 / 3)
    assert close(wide["grounded_accuracy"], 2 / 3) and close(wide["iou_at_0.3"], 1)
    diff = scores["comparisons"]["wide-good"]
    assert close(diff["mean_iou_difference"], wide["mean_iou"] - good["mean_iou"])
    assert diff["ci95"][0] <= diff["mean_iou_difference"] <= diff["ci95"][1] and diff["resamples"] == 10000
    again = out / "again.json"
    subprocess.run(command[:-1] + [str(again)], check=True, capture_output=True)
    assert json.loads(again.read_text())["comparisons"] == scores["comparisons"]
    result = dict(status="passed", checks=["IoU and IoP hand values", "max over labeled spans", "missing scored as zero",
                  "grounded accuracy uses IoP", "paired seeded bootstrap reproducible"])
    (out / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
