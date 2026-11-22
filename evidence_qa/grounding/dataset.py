"""Build NExT-GQA grounding splits: a label-free question file for features and inference, and a separate key file.

--mode all keeps every eligible question of each selected video (training); --mode first keeps the first
eligible question per video in CSV order (evaluation cohorts). Eligible: the answer is one of the five
choices and the question has at least one positive-duration labeled span.
"""

import argparse
import csv
import json
from pathlib import Path


def video_ids(path):
    return {row["video_id"] for row in json.loads(Path(path).read_text())}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv", type=Path)
    ap.add_argument("spans", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--mode", choices=["all", "first"], required=True)
    ap.add_argument("--count", type=int, help="number of videos to select")
    ap.add_argument("--videos", type=Path, help="manifest restricting the selection to its videos")
    ap.add_argument("--exclude", type=Path, nargs="*", default=[], help="manifests whose videos are skipped")
    ap.add_argument("--disjoint-from", type=Path, nargs="*", default=[], help="manifests that must share no video")
    args = ap.parse_args()
    spans = json.loads(args.spans.read_text())
    allowed = video_ids(args.videos) if args.videos else None
    excluded = set().union(*(video_ids(p) for p in args.exclude))
    keys, questions = [], {}
    with args.csv.open(newline="") as stream:
        for row in csv.DictReader(stream):
            video, qid = row["video_id"], row["qid"]
            if video in excluded or video not in spans or (allowed is not None and video not in allowed):
                continue
            if args.mode == "first" and video in questions:
                continue
            refs = [r for r in spans[video]["location"].get(qid, []) if r[1] > r[0]]
            choices = [row[f"a{i}"] for i in range(5)]
            if not refs or row["answer"] not in choices:
                continue
            if video not in questions:
                if args.count is not None and len(questions) == args.count:
                    break
                questions[video] = []
            questions[video].append(dict(qid=qid, question=row["question"], choices=choices))
            keys.append(dict(video_id=video, qid=qid, answer_index=choices.index(row["answer"]), evidence_s=refs,
                             label_duration_s=spans[video]["duration"]))
    if args.count is not None and len(questions) != args.count:
        raise SystemExit(f"Expected {args.count} eligible videos; got {len(questions)}")
    for other in args.disjoint_from:
        shared = set(questions) & video_ids(other)
        if shared:
            raise SystemExit(f"Videos shared with {other}: {sorted(shared)[:5]}")
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "questions.json").write_text(json.dumps(questions, indent=1) + "\n")
    (args.out / "keys.json").write_text(json.dumps(keys, indent=1) + "\n")
    (args.out / "manifest.json").write_text(json.dumps([dict(video_id=v) for v in questions], indent=1) + "\n")
    print(json.dumps(dict(videos=len(questions), questions=len(keys))))


if __name__ == "__main__":
    main()
