"""Record CLIP score curves (1 s windows, every choice) for a development cohort. Never for a final cohort.

Development only: the curves let span rules be compared offline without new model calls per rule.
Each source runs in its own process because live.Clip sets PyTorch's thread pools once per process.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from answer import inspect_video, load_request  # noqa: E402
from retrieval import bins  # noqa: E402


def one(media, request_path, out, case):
    import live

    request = load_request(request_path)
    progress = out / "model-calls" / case
    progress.mkdir(parents=True)
    model = live.Clip(media, request["question"], request["choices"], progress)
    windows = bins(0, inspect_video(media)["duration_s"], 1)
    np.savez_compressed(out / f"{case}.npz", windows=np.asarray(windows), scores=model.score(windows))
    print(json.dumps(dict(windows=len(windows), calls=model.calls)))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cohort", type=Path)
    ap.add_argument("clips", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--available-until", required=True)
    ap.add_argument("--one", help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.one:
        one(args.clips / (args.one.split("-")[0] + ".mp4"), args.cohort / "requests" / f"{args.one}.json",
            args.out, args.one)
        return
    deadline = datetime.fromisoformat(args.available_until)
    if (deadline - datetime.now(timezone.utc)).total_seconds() <= 10:
        raise SystemExit("Supply a current availability deadline.")
    args.out.mkdir(parents=True, exist_ok=False)
    import live

    if hashlib.sha256(live.CHECKPOINT.read_bytes()).hexdigest() != live.CLIP_SHA:
        raise SystemExit("The pinned local CLIP checkpoint is unavailable.")
    sources, calls, started = [], 0, time.time()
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
        proc = subprocess.run([sys.executable, "-B", __file__, str(args.cohort), str(args.clips), str(args.out),
                               "--available-until", args.available_until, "--one", row["id"]],
                              capture_output=True, text=True, timeout=180)
        if proc.returncode:
            sys.stderr.write(proc.stderr)
            sources.append(dict(id=row["id"], status="failed", returncode=proc.returncode))
            continue
        done = json.loads(proc.stdout.strip().splitlines()[-1])
        calls += done["calls"]
        sources.append(dict(id=row["id"], status="finished", windows=done["windows"]))
    receipt = dict(cohort=str(args.cohort.resolve()), checkpoint_sha256=live.CLIP_SHA, model_calls=calls,
                   available_until=args.available_until, wall_seconds=round(time.time() - started, 1),
                   code_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in [Path(__file__), HERE.parent / "live.py", HERE.parent / "retrieval.py"]},
                   sources=sources)
    (args.out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(dict(finished=sum(s["status"] == "finished" for s in sources), total=len(sources))))


if __name__ == "__main__":
    main()
