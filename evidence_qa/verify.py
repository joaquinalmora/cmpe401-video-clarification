"""CLI acceptance checks with locally generated controls. Gold stays in the scorer."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def execute(media, request, output, method, *extra, ok=True):
    script = [
        sys.executable,
        "-B",
        str(HERE / "answer.py"),
        str(media),
        "--request",
        str(request),
        "--method",
        method,
        "--out",
        str(output),
        *map(str, extra),
    ]
    proc = subprocess.run(script, text=True, capture_output=True)
    if not ok:
        assert proc.returncode != 0 and not (output / "prediction.json").exists(), proc
        return proc.stderr.strip()
    assert proc.returncode == 0, proc.stderr
    html = (output / "report.html").read_text()
    assert "data:video/mp4;base64," in html and "Play evidence" in html
    return json.loads((output / "prediction.json").read_text())


def metric(p, choice, interval):
    a, b = p["evidence_s"]
    c, d = interval
    iou = max(0, min(b, d) - max(a, c)) / (max(b, d) - min(a, c))
    return dict(
        answer_correct=p["answer_index"] == choice,
        temporal_iou=iou,
        joint_at_05=(p["answer_index"] == choice and iou >= 0.5),
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    out = ap.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    media = out / "generated-color-signal.mp4"
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-s",
        "160x90",
        "-r",
        "2",
        "-pix_fmt",
        "rgb24",
        "-i",
        "pipe:",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-threads",
        "2",
        str(media),
    ]
    frames = [
        bytes([83, 84, 84]) * 160 * 90
        if not 5 <= i / 2 < 7
        else bytes([255, 0, 0]) * 160 * 90
        for i in range(24)
    ]
    subprocess.run(cmd, input=b"".join(frames), check=True)
    request = out / "visual-request.json"
    request.write_text(
        json.dumps(
            {
                "question": "What color is the signal light?",
                "choices": ["blue", "red", "green"],
            }
        )
    )
    visual = execute(media, request, out / "visual", "color")
    vmetrics = {s: metric(visual[s], 1, [5, 7]) for s in ("coarse", "refined")}
    assert (
        visual["refined"]["answer"] == "red" and vmetrics["refined"]["joint_at_05"]
    ), visual
    assert (
        vmetrics["refined"]["temporal_iou"] > vmetrics["coarse"]["temporal_iou"]
        or visual["refined"]["evidence_s"] != visual["coarse"]["evidence_s"]
    )
    # Audio outlasting the video track makes the container longer than the last frame,
    # as in NExT-GQA source 3462517143; the final window's midpoint then has no frame.
    padded = out / "generated-long-audio.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(media), "-f", "lavfi", "-t", "12.6",
         "-i", "anullsrc=r=16000:cl=mono", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
         "-c:a", "aac", "-threads", "2", str(padded)],
        check=True,
    )
    tail = execute(padded, out / "visual-request.json", out / "long-audio", "color")
    assert tail["refined"]["answer"] == "red", tail
    request = out / "caption-request.json"
    request.write_text(
        json.dumps(
            {
                "question": "Which material does the guide connect?",
                "choices": ["wool", "copper wire", "paper ribbon"],
            }
        )
    )
    subs = out / "captions.vtt"
    subs.write_text(
        "WEBVTT\n\n00:00:00.000 --> 00:00:03.000\nThe guide checks the meter.\n\n00:00:05.000 --> 00:00:07.000\nThe guide connects copper wire.\n"
    )
    transcript = execute(
        media, request, out / "caption", "captions", "--captions", subs
    )
    tmetrics = {s: metric(transcript[s], 1, [5, 7]) for s in ("coarse", "refined")}
    assert (
        tmetrics["refined"]["joint_at_05"]
        and "copper" in transcript["refined"]["explanation"].lower()
    ), transcript
    absent = execute(media, request, out / "unauthorized", "clip", ok=False)
    assert "activation" in absent.lower(), absent
    request = out / "invalid-request.json"
    request.write_text(
        json.dumps(
            {
                "question": "Which material?",
                "choices": ["metal", "wood"],
                "answer_index": 0,
            }
        )
    )
    denied = execute(
        media, request, out / "leak", "captions", "--captions", subs, ok=False
    )
    assert "request" in denied.lower(), denied
    receipt = dict(
        generated_controls={"color": vmetrics, "captions": tmetrics},
        missing_activation_rejected=True,
        reference_label_rejected=True,
        fixture_source="deterministic generated video and separately authored captions",
        new_clip_calls=0,
    )
    (out / "verification.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
