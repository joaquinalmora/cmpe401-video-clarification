"""Score visual answers and evidence separately, and together at temporal IoU >= 0.5."""

import argparse
import hashlib
import json
import math
from pathlib import Path


def overlap(interval, reference):
    a, b = interval
    c, d = reference
    return max(0, min(b, d) - max(a, c)) / (max(b, d) - min(a, c))


def evaluate(keys, predictions):
    rows = []
    for key in keys:
        pred = predictions.get(key["id"])
        if pred is None:
            continue
        row = {"id": key["id"]}
        for name in ["coarse", "refined"]:
            answer = pred[name]["answer_index"]
            a, b = pred[name]["evidence_s"]
            # An invalid prediction cannot earn credit by clipping it to the label.
            if not (
                isinstance(answer, int)
                and 0 <= answer < 5
                and math.isfinite(b)
                and 0 <= a < b
            ):
                raise ValueError(f"Invalid {name} prediction for {key['id']}")
            iou = max(overlap([a, b], ref) for ref in key["evidence_s"])
            correct, localized = answer == key["answer_index"], iou >= 0.5
            row[name] = dict(
                answer=correct, time=localized, joint=correct and localized, iou=iou
            )
        rows.append(row)
    totals = {
        p: {k: sum(row[p][k] for row in rows) for k in ("answer", "time", "joint")}
        for p in ("coarse", "refined")
    }
    return dict(
        planned=len(keys),
        observed=len(rows),
        missing=[k["id"] for k in keys if k["id"] not in predictions],
        cases=rows,
        **totals,
    )


def verify_sources(cohort, predictions, sources_path):
    manifest = json.loads((cohort / "manifest.json").read_text())
    sources = {
        row["video_id"]: row["sha256"] for row in json.loads(sources_path.read_text())
    }
    for row in manifest:
        if row["id"] not in predictions:
            continue
        prediction = predictions[row["id"]]
        raw = (cohort / "requests" / f"{row['id']}.json").read_bytes()
        request = json.loads(raw)
        if hashlib.sha256(raw).hexdigest() != row["request_sha256"]:
            raise ValueError(f"Changed request for {row['id']}")
        if prediction["input_sha256"] != sources[row["video_id"]]:
            raise ValueError(f"Source mismatch for {row['id']}")
        if any(request[k] != prediction[k] for k in ("question", "choices")):
            raise ValueError(f"Question or choices differ for {row['id']}")
        if prediction["method"] != "clip" or prediction["search_s"] != [
            0,
            prediction["duration_s"],
        ]:
            raise ValueError(f"Expected a full-video CLIP search for {row['id']}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("keys", type=Path)
    p.add_argument("predictions", type=Path, help="CASE_ID/prediction.json directories")
    p.add_argument("--sources", type=Path, help="sources.json from extract_media.py")
    args = p.parse_args()
    keys = json.loads(args.keys.read_text())
    predictions = {}
    for key in keys:
        path = args.predictions / key["id"] / "prediction.json"
        if path.is_file():
            predictions[key["id"]] = json.loads(path.read_text())
    if predictions and (args.keys.parent / "manifest.json").is_file():
        if not args.sources:
            p.error("Provide --sources for visual predictions on a prepared cohort")
        verify_sources(args.keys.parent, predictions, args.sources)
    print(json.dumps(evaluate(keys, predictions), indent=2))
