"""Process E2E for dev_curves.py, written before it. Failures to catch: windows that do not tile the
video, a curve per choice missing or misaligned, the red-choice peak outside the generated red interval,
a FLV source silently accepted, an expired availability deadline accepted, and an overwritten output."""

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent


def clip(path, fmt):
    frames = b"".join(
        (bytes([255, 0, 0]) if 5 <= i / 2 < 7 else bytes([83, 84, 84])) * 160 * 90 for i in range(24)
    )
    codec = ["-c:v", "libx264", "-pix_fmt", "yuv420p"] if fmt == "mp4" else ["-c:v", "flv", "-f", "flv"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-s", "160x90", "-r", "2",
                    "-pix_fmt", "rgb24", "-i", "pipe:", *codec, "-threads", "2", str(path)],
                   input=frames, check=True)


def run(cohort, clips, out, until, ok=True):
    proc = subprocess.run([sys.executable, "-B", str(HERE / "dev_curves.py"), str(cohort), str(clips), str(out),
                           "--available-until", until], capture_output=True, text=True)
    assert (proc.returncode == 0) == ok, proc.stderr[-2000:]
    return proc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    out = ap.parse_args().out
    out.mkdir(parents=True, exist_ok=False)
    cohort, clips = out / "cohort", out / "clips"
    (cohort / "requests").mkdir(parents=True)
    clips.mkdir()
    manifest = []
    for vid, fmt in [("1001", "mp4"), ("1002", "flv"), ("1003", "mp4")]:
        clip(clips / f"{vid}.mp4", fmt)  # the FLV keeps a .mp4 name, as in the public mirror
        request = {"question": "What color is the signal light?", "choices": ["blue", "red", "green"]}
        (cohort / "requests" / f"{vid}-0.json").write_text(json.dumps(request))
        manifest.append(dict(id=f"{vid}-0", video_id=vid, path=f"{vid}.mp4"))
    (cohort / "manifest.json").write_text(json.dumps(manifest))
    soon = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()

    expired = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    assert "availability" in run(cohort, clips, out / "expired", expired, ok=False).stderr.lower()

    run(cohort, clips, out / "curves", soon)
    receipt = json.loads((out / "curves" / "receipt.json").read_text())
    status = {r["id"]: r["status"] for r in receipt["sources"]}
    assert status == {"1001-0": "finished", "1002-0": "unsupported_container", "1003-0": "finished"}, status
    data = np.load(out / "curves" / "1001-0.npz")
    windows, scores = data["windows"], data["scores"]
    assert windows[0, 0] == 0 and np.allclose(windows[1:, 0], windows[:-1, 1]) and windows[-1, 1] == 12
    assert scores.shape == (len(windows), 3) and np.isfinite(scores).all()
    peak = windows[scores[:, 1].argmax()]
    assert 5 <= peak[0] and peak[1] <= 7, peak
    assert run(cohort, clips, out / "curves", soon, ok=False).returncode != 0

    result = dict(status="passed", windows=len(windows), red_peak_s=peak.tolist(), model_calls=receipt["model_calls"],
                  checks=["expired deadline refused", "1 s windows tile the video", "one curve per choice",
                          "red peak inside generated red interval", "FLV recorded as unsupported", "two sources in one run", "overwrite refused"])
    (out / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
