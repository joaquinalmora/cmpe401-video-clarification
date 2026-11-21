"""Reproduce the public MDN rabbit example from original local video and VTT bytes."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
MEDIA_SOURCE = "https://github.com/mdn/learning-area/blob/main/html/multimedia-and-embedding/video-and-audio-content/rabbit320.mp4"
CAPTION_SOURCE = (
    "https://github.com/Pawper/HTML-Audio-Video-MDN/blob/master/captions_en.vtt"
)
PAIR_SOURCE = "https://github.com/Pawper/HTML-Audio-Video-MDN/blob/master/index.html"


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("media", type=Path)
    ap.add_argument("captions", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    media_hash = file_hash(args.media)
    caption_hash = file_hash(args.captions)
    if (
        media_hash != "d0502ba7824940e90424847cd6094c858bab778703e382a0fbb71db533e4ad30"
        or caption_hash
        != "1254dc10b5966e84b67dd6e5979405e7a89d2a5dfa15e9f6f3043d50ec1cb2e4"
    ):
        ap.error("The public source files differ from the documented example.")
    args.out.mkdir(parents=True, exist_ok=True)
    entries = [
        (
            "captions",
            "answer",
            "What is the rabbit doing in the captioned moment?",
            ["Running", "Keeping very still", "Jumping"],
            1,
            [1.25, 6.75],
        ),
        (
            "color",
            "color",
            "What color is the rabbit?",
            ["White", "Brown", "Blue"],
            0,
            None,
        ),
    ]
    rows = []
    for method, folder, question, choices, expected, reference in entries:
        request = args.out / (method + "-request.json")
        request.write_text(
            json.dumps(dict(question=question, choices=choices), indent=2) + "\n"
        )
        out = args.out / folder
        cmd = [
            sys.executable,
            "-B",
            str(HERE / "answer.py"),
            str(args.media),
            "--method",
            method,
            "--request",
            str(request),
            "--out",
            str(out),
            "--source-url",
            PAIR_SOURCE,
        ]
        if method == "captions":
            cmd += ["--captions", str(args.captions)]
        subprocess.run(cmd, check=True)
        result = json.loads((out / "prediction.json").read_text())
        passes = {}
        for name in ("coarse", "refined"):
            p = result[name]
            score = dict(
                answer=p["answer"],
                answer_correct=p["answer_index"] == expected,
                evidence_s=p["evidence_s"],
            )
            if reference is not None:
                a, b = p["evidence_s"]
                x, y = reference
                iou = max(0.0, min(y, b) - max(a, x)) / (max(b, y) - min(a, x))
                score.update(
                    cue_iou=round(iou, 5),
                    joint_at_cue_iou_05=bool(score["answer_correct"] and iou >= 0.5),
                )
            passes[name] = score
        rows.append(
            dict(
                method=method,
                question=question,
                choices=choices,
                expected_choice=choices[expected],
                reference_cue_s=reference,
                passes=passes,
            )
        )
    receipt = dict(
        source=MEDIA_SOURCE,
        caption_source=CAPTION_SOURCE,
        paired_example=PAIR_SOURCE,
        input_sha256=media_hash,
        captions_sha256=caption_hash,
        source_duration_s=result["duration_s"],
        authoring="The demonstration questions were written after inspecting the public cue or video. "
        "Caption IoU measures agreement with a cue supplied to retrieval. No independent event labels.",
        results=rows,
    )
    (args.out / "reference-receipt.json").write_text(
        json.dumps(receipt, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
