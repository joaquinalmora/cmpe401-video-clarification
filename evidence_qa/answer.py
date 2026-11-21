"""Answer a multiple-choice question and export the video segment supporting each pass."""

import argparse
import hashlib
from html import escape
import json
import math
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "workflow_compare"))
from compare import data_video  # noqa: E402
from retrieval import Captions, Color, answer  # noqa: E402

METHODS = {
    "color": "Pixel color coverage. This method compares one named color per answer with the sampled frames. It cannot identify an object referred to by the question.",
    "captions": "Lexical retrieval from supplied timed captions. Evidence comes from the transcript. Overlap with an answer choice and question words sets the score.",
    "clip": "Frozen OpenAI CLIP ViT-B/32. Each frame is compared with a prompt containing the question and each answer choice using cosine similarity.",
}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load_request(path):
    req = json.loads(path.read_text())
    if (
        not isinstance(req, dict)
        or set(req) - {"question", "choices", "interval"}
        or not {"question", "choices"} <= set(req)
    ):
        raise ValueError(
            "Request accepts only question, choices and optional search interval."
        )
    q = req["question"]
    choices = req["choices"]
    if (
        not isinstance(q, str)
        or not q.strip()
        or len(q) > 500
        or not isinstance(choices, list)
        or not 2 <= len(choices) <= 8
    ):
        raise ValueError("Request requires a question and two to eight answer choices.")
    if any(
        not isinstance(c, str) or not c.strip() or len(c) > 250 for c in choices
    ) or len(set(choices)) != len(choices):
        raise ValueError(
            "Request requires distinct nonempty answer choices of at most 250 characters."
        )
    return req


def inspect_video(path):
    if not path.is_file() or path.stat().st_size > 128 * 1024**2:
        raise ValueError("Supply a local video file of at most 128 MiB.")
    data = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-of",
                "json",
                "-show_entries",
                "format=duration,format_name:stream=codec_name,pix_fmt,width,height",
                str(path),
            ]
        )
    )
    if not data["streams"] or "mp4" not in data["format"]["format_name"].split(","):
        raise ValueError("Supply an MP4 video stream.")
    duration = float(data["format"]["duration"])
    if not math.isfinite(duration) or not 0.5 <= duration <= 1800:
        raise ValueError("Supply an MP4 between 0.5 seconds and 30 minutes long.")
    stream = data["streams"][0]
    return dict(
        duration_s=duration,
        codec=stream["codec_name"],
        pixel_format=stream["pix_fmt"],
        size=[stream["width"], stream["height"]],
    )


def get_interval(req, meta):
    interval = req.get("interval", [0, meta["duration_s"]])
    if (
        not isinstance(interval, list)
        or len(interval) != 2
        or any(type(t) not in (int, float) or not math.isfinite(t) for t in interval)
        or not 0 <= interval[0] < interval[1] <= meta["duration_s"] + 0.001
        or interval[1] - interval[0] > 300
    ):
        raise ValueError(
            "The request interval must lie within the video and cover at most 300 seconds."
        )
    return [interval[0], min(interval[1], meta["duration_s"])]


def render(out, media, meta, result):
    source = escape(media.name)
    if result.get("source_url"):
        url = escape(result["source_url"], quote=True)
        source += f' · <a href="{url}">Original source</a>'
    p = result["refined"]
    items = {
        "QUESTION": escape(result["question"]),
        "ANSWER": escape(p["answer"] or "Insufficient evidence"),
        "WHY": escape(p["explanation"]),
        "METHOD": escape(METHODS[result["method"]]),
        "JSON": json.dumps(result, allow_nan=False).replace("<", r"\u003c"),
        "MEDIA": data_video(media, meta),
        "SOURCE": source,
        "CHOICES": "".join(f"<li>{escape(c)}</li>" for c in result["choices"]),
    }
    page = re.sub(
        r"__([A-Z]+)__", lambda m: items[m[1]], (HERE / "view.html").read_text()
    )
    (out / "report.html").write_text(page)
    (out / "prediction.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )


def run(args):
    media = args.media.resolve()
    req = load_request(args.request)
    if args.source_url and (
        urlsplit(args.source_url).scheme not in ("http", "https")
        or not urlsplit(args.source_url).netloc
    ):
        raise ValueError("Source link must be an HTTP(S) URL.")
    if args.method == "clip" and not args.activation:
        raise ValueError(
            "CLIP needs a new source-bound activation and current laptop availability."
        )
    if (args.method == "captions") != bool(args.captions):
        raise ValueError("Supply --captions only with the captions method.")
    if args.method != "clip" and args.activation:
        raise ValueError("Activations apply only to the CLIP method.")
    meta = inspect_video(media)
    interval = get_interval(req, meta)
    if args.method == "clip":
        from live import supervise

        result = supervise(
            media, args.request.resolve(), args.out.resolve(), args.activation.resolve()
        )
    else:
        scorer = (
            Color(media, req["choices"])
            if args.method == "color"
            else Captions(args.captions, req["question"], req["choices"])
        )
        result = answer(scorer, req["choices"], interval)
        args.out.mkdir(parents=True, exist_ok=True)
    result.update(
        question=req["question"],
        choices=req["choices"],
        method=args.method,
        input_sha256=digest(media),
        duration_s=meta["duration_s"],
        source_url=args.source_url,
        search_s=interval,
    )
    if args.captions:
        result["captions_sha256"] = digest(args.captions)
    render(args.out, media, meta, result)
    print(f"{args.method}: {args.out / 'report.html'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("media", type=Path)
    ap.add_argument("--request", type=Path, required=True)
    ap.add_argument("--method", choices=METHODS, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--activation", type=Path)
    ap.add_argument("--captions", type=Path)
    ap.add_argument(
        "--source-url", help="Optional public provenance link displayed in the report."
    )
    try:
        run(ap.parse_args())
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        ap.exit(2, f"Video QA failed: {error}\n")


if __name__ == "__main__":
    main()
