"""Localize NExT-GQA development questions with the released Moment-DETR checkpoint. Never for a final cohort.

Three query variants per source: the question alone, the question with the CLIP curve's answer, and every
question+choice query, keeping the most confident one (which also yields an answer).
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(ROOT / "src"))

from answer import inspect_video, load_request  # noqa: E402


def top(prediction):
    best = prediction["candidates"][0]
    return dict(span=[best["start"], best["end"]], score=best["score"])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("cohort", "clips", "curves", "out"):
        ap.add_argument(name, type=Path)
    ap.add_argument("--available-until", required=True)
    args = ap.parse_args()
    deadline = datetime.fromisoformat(args.available_until)
    if (deadline - datetime.now(timezone.utc)).total_seconds() <= 10:
        raise SystemExit("Supply a current availability deadline.")
    args.out.mkdir(parents=True, exist_ok=False)
    import torch
    from clarify_video.inference import Localizer

    localizer = Localizer()
    torch.set_num_threads(2)
    sources, started = [], time.time()
    for row in json.loads((args.cohort / "manifest.json").read_text()):
        if (deadline - datetime.now(timezone.utc)).total_seconds() <= 10:
            sources.append(dict(id=row["id"], status="unattempted"))
            continue
        media = args.clips / (row["video_id"] + ".mp4")
        if not media.is_file():
            raise SystemExit(f"Missing extracted clip: {media}")
        try:
            inspect_video(media)
        except ValueError:
            sources.append(dict(id=row["id"], status="unsupported_container"))
            continue
        request = load_request(args.cohort / "requests" / f"{row['id']}.json")
        q, choices = request["question"], request["choices"]
        clip_answer = int(np.load(args.curves / f"{row['id']}.npz")["scores"].mean(0).argmax())
        per_choice = [top(localizer.predict(media, f"{q} {c}")) for c in choices]
        best = int(np.argmax([p["score"] for p in per_choice]))
        result = dict(
            id=row["id"], clip_answer_index=clip_answer, per_choice=per_choice,
            variants=dict(
                question=top(localizer.predict(media, q)),
                question_clip_answer=per_choice[clip_answer],
                best_choice=dict(per_choice[best], answer_index=best),
            ),
        )
        (args.out / f"{row['id']}.json").write_text(json.dumps(result, indent=2) + "\n")
        sources.append(dict(id=row["id"], status="finished"))
    receipt = dict(cohort=str(args.cohort.resolve()), checkpoint_sha256=localizer.checkpoint_sha,
                   available_until=args.available_until, wall_seconds=round(time.time() - started, 1),
                   sources=sources)
    (args.out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(dict(finished=sum(s["status"] == "finished" for s in sources), total=len(sources))))


if __name__ == "__main__":
    main()
