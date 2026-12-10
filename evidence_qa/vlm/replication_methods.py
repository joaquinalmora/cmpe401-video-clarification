"""Score-file input for the third-cohort replication (docs/nextgqa-timer1-replication-20261210.md).

Writes {method: {video-qid: {answer_index, span}}} for Time-R1 (kernel predictions at 2:p1) and the fixed
middle-half guess, whose span is [d/4, 3d/4] with d the duration the kernel measured. Reads no answer keys.
"""
import argparse
import json
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--predictions", type=Path, required=True, help="kernel predictions.json")
    ap.add_argument("--receipt", type=Path, required=True, help="kernel receipt.json")
    ap.add_argument("--questions", type=Path, required=True, help="label-free cohort questions.json")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    run = json.loads(args.predictions.read_text())["timer1_7b|2|p1"]
    sampled = json.loads(args.receipt.read_text())["sampled"]["2:p1"]
    questions = json.loads(args.questions.read_text())
    guess = {}
    for vid, items in questions.items():
        if vid not in sampled:  # protocol: an undecodable video is missing for every method, the guess included
            continue
        d = sampled[vid]["duration"]
        for q in items:
            guess[f"{vid}-{q['qid']}"] = dict(answer_index=0, span=[d / 4, 3 * d / 4])
    args.out.write_text(json.dumps(dict(timer1_7b=run["predictions"], middle_half=guess), indent=1) + "\n")
    print(len(run["predictions"]), "Time-R1 predictions,", len(run["missing"]), "missing,", len(guess), "guesses")


if __name__ == "__main__":
    main()
