"""Process E2E for dataset.py, written before it. Failures to catch: ineligible questions kept, eligible ones
dropped, the wrong question chosen in first-per-video mode, answers or spans leaking into the question file,
excluded videos selected, and a video shared with another split accepted."""

import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def build(out, *extra, ok=True):
    proc = subprocess.run([sys.executable, "-B", str(HERE / "dataset.py"), str(out / "q.csv"), str(out / "spans.json"),
                           *map(str, extra)], capture_output=True, text=True)
    assert (proc.returncode == 0) == ok, proc.stderr[-2000:]
    return proc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    out = ap.parse_args().out
    out.mkdir(parents=True, exist_ok=False)
    rows = [  # video, qid, answer present, span
        ("v1", "0", True, [2, 5]), ("v1", "1", True, [6, 9]),
        ("v2", "0", False, [1, 3]), ("v2", "1", True, [4, 4]), ("v2", "2", True, [7, 8]),
        ("v3", "0", True, [0, 2]), ("v4", "0", True, [3, 6]),
    ]
    spans = {}
    with (out / "q.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, ["video_id", "qid", "question", "answer", "a0", "a1", "a2", "a3", "a4"])
        writer.writeheader()
        for video, qid, has, span in rows:
            choices = [f"{video}{qid}c{i}" for i in range(5)]
            writer.writerow(dict(video_id=video, qid=qid, question=f"q {video} {qid}",
                                 answer=choices[2] if has else "absent", **{f"a{i}": c for i, c in enumerate(choices)}))
            spans.setdefault(video, dict(duration=10.0, location={}))["location"][qid] = [span]
    (out / "spans.json").write_text(json.dumps(spans))

    build(out, out / "all", "--mode", "all")
    keys = json.loads((out / "all" / "keys.json").read_text())
    assert [(k["video_id"], k["qid"]) for k in keys] == [("v1", "0"), ("v1", "1"), ("v2", "2"), ("v3", "0"), ("v4", "0")]
    assert all(k["answer_index"] == 2 for k in keys) and keys[2]["evidence_s"] == [[7, 8]]
    questions = json.loads((out / "all" / "questions.json").read_text())
    assert list(questions) == ["v1", "v2", "v3", "v4"] and len(questions["v1"]) == 2
    assert not any(set(q) - {"qid", "question", "choices"} for qs in questions.values() for q in qs)

    (out / "used.json").write_text(json.dumps([dict(video_id="v3")]))
    build(out, out / "first", "--mode", "first", "--count", "2", "--exclude", out / "used.json")
    keys = json.loads((out / "first" / "keys.json").read_text())
    assert [(k["video_id"], k["qid"]) for k in keys] == [("v1", "0"), ("v2", "2")]

    (out / "other.json").write_text(json.dumps([dict(video_id="v2")]))
    refused = build(out, out / "shared", "--mode", "all", "--disjoint-from", out / "other.json", ok=False)
    assert "shared" in refused.stderr.lower()
    build(out, out / "all", "--mode", "all", ok=False)
    result = dict(status="passed", checks=["ineligible questions dropped", "all eligible questions kept",
                  "first eligible question per video in CSV order", "no answers or spans in the question file",
                  "excluded videos skipped", "shared video refused", "overwrite refused"])
    (out / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
