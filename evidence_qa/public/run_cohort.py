"""Run the fixed visual requests in source order, without opening scoring keys."""

from datetime import datetime, timezone
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent.parent


def plan(cohort, media, out):
    jobs = []
    for row in json.loads((cohort / "manifest.json").read_text()):
        case = row["id"]
        request = cohort / "requests" / f"{case}.json"
        if hashlib.sha256(request.read_bytes()).hexdigest() != row["request_sha256"]:
            raise ValueError("Changed request " + case)
        jobs.append(
            dict(
                id=case,
                media=str(media / (row["video_id"] + ".mp4")),
                request=str(request),
                out=str(out / case),
            )
        )
    return jobs


def run_jobs(jobs, out, available_until, cli_root):
    deadline = datetime.fromisoformat(available_until)
    if deadline.tzinfo is None:
        raise ValueError("The availability deadline requires a UTC offset")
    out.mkdir(parents=True, exist_ok=False)
    rows = [dict(id=job["id"], status="unattempted") for job in jobs]

    def save():
        tmp = out / "coverage.tmp"
        tmp.write_text(json.dumps(rows, indent=2) + "\n")
        tmp.replace(out / "coverage.json")

    save()
    for job, row in zip(jobs, rows):
        if (deadline - datetime.now(timezone.utc)).total_seconds() <= 10:
            break
        common = [job["media"], "--request", job["request"], "--out", job["out"]]
        activation = str(out / (job["id"] + "-activation.json"))
        commands = [
            (
                "prepare",
                [
                    str(cli_root / "live.py"),
                    "prepare",
                    *common,
                    "--activation",
                    activation,
                    "--available-until",
                    available_until,
                ],
            ),
            (
                "inference",
                [
                    str(cli_root / "answer.py"),
                    *common,
                    "--method",
                    "clip",
                    "--activation",
                    activation,
                ],
            ),
        ]
        for stage, command in commands:
            row.update(status="started", stage=stage)
            save()
            proc = subprocess.run([sys.executable, "-B", *command])
            if proc.returncode:
                row.update(status="failed", returncode=proc.returncode)
                save()
                if proc.returncode < 0:
                    return 1
                break
        else:
            row.update(status="finished")
            save()
    return int(any(row["status"] != "finished" for row in rows))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ["cohort", "media", "out"]:
        ap.add_argument(name, type=Path)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--plan-only", action="store_true")
    group.add_argument(
        "--available-until",
        help="Owner-confirmed availability deadline, ISO 8601 with offset",
    )
    args = ap.parse_args()
    jobs = plan(args.cohort, args.media, args.out)
    if args.plan_only:
        print(json.dumps(jobs, indent=2))
    else:
        for job in jobs:
            if not Path(job["media"]).is_file():
                ap.error("Missing video: " + job["media"])
        raise SystemExit(run_jobs(jobs, args.out, args.available_until, HERE))
