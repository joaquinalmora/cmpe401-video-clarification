"""Prepare official NExT-GQA requests separately from their scoring keys (eight by default)."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

from score import evaluate


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def prepare(source, out, count=8, exclude=()):
    out.mkdir(parents=True, exist_ok=False)
    (out / "requests").mkdir()
    spans = json.loads((source / "next-spans.json").read_text())
    media = json.loads((source / "next-map.json").read_text())
    keys, manifest, seen = [], [], set()
    with (source / "next-val.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            video, qid = row["video_id"], row["qid"]
            if video in seen or video in exclude or video not in spans:
                continue
            refs = [r for r in spans[video]["location"].get(qid, []) if r[1] > r[0]]
            choices = [row[f"a{i}"] for i in range(5)]
            if not refs or row["answer"] not in choices:
                continue
            case = f"{video}-{qid}"
            request = {"question": row["question"], "choices": choices}
            write(out / "requests" / f"{case}.json", request)
            keys.append(
                dict(
                    id=case,
                    answer_index=choices.index(row["answer"]),
                    evidence_s=refs,
                    duration_s=spans[video]["duration"],
                )
            )
            manifest.append(
                dict(
                    id=case,
                    video_id=video,
                    path=media[video] + ".mp4",
                    request_sha256=hashlib.sha256(
                        (out / "requests" / f"{case}.json").read_bytes()
                    ).hexdigest(),
                )
            )
            seen.add(video)
            if len(keys) == count:
                break
    if len(keys) != count:
        raise ValueError(f"Expected {count} eligible videos; got {len(keys)}")
    write(out / "keys.json", keys)
    write(out / "manifest.json", manifest)
    control = {}
    for key in keys:
        fixed = dict(answer_index=0, evidence_s=[0, key["duration_s"]])
        control[key["id"]] = dict(coarse=fixed, refined=fixed)
    write(out / "whole-video-control.json", evaluate(keys, control))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--count", type=int, default=8)
    ap.add_argument("--exclude", type=Path, help="earlier manifest whose videos are skipped")
    args = ap.parse_args()
    used = {r["video_id"] for r in json.loads(args.exclude.read_text())} if args.exclude else set()
    prepare(args.source, args.out, args.count, used)
