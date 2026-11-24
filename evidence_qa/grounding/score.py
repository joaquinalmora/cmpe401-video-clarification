"""Frozen scorer for docs/nextgqa-grounding-head-20261121.md.

IoU and IoP (intersection over the predicted span) are computed against each labeled span and maximized.
A missing prediction scores zero overlap and a wrong answer. Paired bootstrap over questions, seed 401.
"""

import argparse
import json
from pathlib import Path

import numpy as np


def overlap(span, refs):
    a, b = span
    iou = iop = 0.0
    for c, d in refs:
        inter = max(0.0, min(b, d) - max(a, c))
        iou = max(iou, inter / (max(b, d) - min(a, c)))
        iop = max(iop, inter / (b - a))
    return iou, iop


def per_question(keys, predictions):
    rows, missing = [], []
    for key in keys:
        case = f"{key['video_id']}-{key['qid']}"
        p = predictions.get(case)
        if p is None:
            missing.append(case)
            rows.append((0.0, 0.0, False))
            continue
        iou, iop = overlap(p["span"], key["evidence_s"])
        rows.append((iou, iop, p["answer_index"] == key["answer_index"]))
    return np.array(rows, dtype=float), missing


def summary(rows, missing):
    iou, iop, correct = rows.T
    return {"questions": len(rows), "missing": missing, "mean_iou": iou.mean(), "iou_at_0.3": (iou >= .3).mean(),
            "iou_at_0.5": (iou >= .5).mean(), "mean_iop": iop.mean(), "iop_at_0.5": (iop >= .5).mean(),
            "answer_accuracy": correct.mean(), "grounded_accuracy": (correct.astype(bool) & (iop >= .5)).mean()}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("keys", type=Path)
    ap.add_argument("predictions", type=Path, help="JSON: method -> {video-qid: {answer_index, span}}")
    ap.add_argument("--compare", nargs=2, action="append", default=[], metavar=("A", "B"))
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    keys = json.loads(args.keys.read_text())
    methods = json.loads(args.predictions.read_text())
    rows, report = {}, {"methods": {}, "comparisons": {}}
    for name, predictions in methods.items():
        rows[name], missing = per_question(keys, predictions)
        report["methods"][name] = summary(rows[name], missing)
    for a, b in args.compare:
        diff = rows[a][:, 0] - rows[b][:, 0]
        rng = np.random.default_rng(401)
        means = diff[rng.integers(0, len(diff), (10000, len(diff)))].mean(axis=1)
        report["comparisons"][f"{a}-{b}"] = {"mean_iou_difference": diff.mean(), "resamples": 10000,
                                             "ci95": np.percentile(means, [2.5, 97.5]).tolist(),
                                             "p_one_sided": float((means <= 0).mean())}  # share of resampled means at or below zero
    args.output.write_text(json.dumps(report, indent=2, default=float) + "\n")
    print(json.dumps({k: round(v["mean_iou"], 4) for k, v in report["methods"].items()}))


if __name__ == "__main__":
    main()
