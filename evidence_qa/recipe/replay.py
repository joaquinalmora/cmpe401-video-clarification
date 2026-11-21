"""Audit real annotated step starts, then use the separate error file for scoring."""

import argparse
import csv
import json
from pathlib import Path

from order import violations


def save(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def run(source, out):
    out.mkdir(parents=True, exist_ok=False)
    graph = json.loads((source / "cook-graph.json").read_text())
    links = json.loads((source / "cook-links.json").read_text())
    val = json.loads((source / "cook-split.json").read_text())["val"]
    ids = sorted(
        (v for v in val if v.startswith("1_")), key=lambda v: int(v.split("_")[1])
    )
    inputs = {v: [] for v in ids}
    with (source / "cook-steps.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            v = row["recording_id"]
            if v in inputs:
                inputs[v].append(
                    [
                        int(row["step_id"]),
                        float(row["start_time"]),
                        float(row["end_time"]),
                    ]
                )
    results = {}
    for v, actions in inputs.items():
        # An omitted step may have no observed interval. It cannot supply video evidence.
        real_actions = [a for a in actions if 0 <= a[1] < a[2]]
        found = violations(graph, real_actions)
        results[v] = dict(
            predicted=found[:1],
            observed_steps=len(real_actions),
            unlocalized_rows=len(actions) - len(real_actions),
        )
    save(out / "predictions.json", results)
    gold = {v: [] for v in ids}
    with (source / "cook-errors.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            v = row["recording_id"]
            if v in gold and row["Order Error"] == "1":
                gold[v].append(
                    [
                        int(row["step_id"]),
                        float(row["start_time"]),
                        float(row["end_time"]),
                    ]
                )
    tp = fp = fn = 0
    for v, item in results.items():
        guesses = [[r["step_id"], r["start_s"], r["end_s"]] for r in item["predicted"]]
        hits = sum(g in gold[v] for g in guesses)
        tp += hits
        fp += len(guesses) - hits
        fn += len(gold[v]) - hits
    save(
        out / "result.json",
        dict(
            recordings=len(ids),
            observed_steps=sum(r["observed_steps"] for r in results.values()),
            correct_alerts=tp,
            false_alerts=fp,
            missed_order_errors=fn,
            predictions=results,
            annotated_order_errors=gold,
        ),
    )
    example = next((v for v in ids if results[v]["predicted"]), ids[0])
    payload = dict(example=example, graph=graph["steps"], recordings=[])
    for v in ids:
        actions = [a for a in inputs[v] if 0 <= a[1] < a[2]]
        payload["recordings"].append(
            dict(
                id=v,
                video=links[v]["gopro_360p"],
                steps=actions,
                alert=results[v]["predicted"],
            )
        )
    template = Path(__file__).with_name("viewer.html").read_text()
    (out / "recipe.html").write_text(
        template.replace("__RECORDINGS__", json.dumps(payload).replace("<", r"\u003c"))
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    run(args.source, args.out)
