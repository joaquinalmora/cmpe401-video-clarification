"""Frozen CLIP features for grounding heads (docs/nextgqa-grounding-head-20261121.md).

Matches evidence_qa/live.py: pinned ViT-B/32, one 224-pixel center crop per 1 s window at its midpoint (capped
at the last decodable frame), prompts `Question: {q} Answer: {choice}.`, plus a question-only prompt.
Flash files with an .mp4 name are converted once with a fixed ffmpeg command, then treated like any MP4.
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from answer import ROOT, inspect_video  # noqa: E402
from retrieval import bins, frame, last_frame_s  # noqa: E402

# H.264 4:2:0 needs even dimensions; real Flash sources include 500x375. Crop drops at most one row or column.
CONVERT = ["-map", "0:v:0", "-vf", "crop=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-preset", "medium",
           "-crf", "18", "-pix_fmt", "yuv420p", "-an"]
MEAN = np.array([0.48145466, 0.4578275, 0.40821073], np.float32).reshape(1, 3, 1, 1)
STD = np.array([0.26862954, 0.26130258, 0.27577711], np.float32).reshape(1, 3, 1, 1)


def readable(path, converted):
    try:
        inspect_video(path)
        return path, False
    except ValueError:
        target = converted / path.name
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-threads", "2", "-i", str(path), *CONVERT, str(target)],
                       check=True)
        inspect_video(target)
        return target, True


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("questions", type=Path, help="JSON: video id -> [{qid, question, choices}]")
    ap.add_argument("clips", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "converted").mkdir()
    import torch
    import torch.nn.functional as F

    torch.set_num_threads(2)
    torch.set_num_interop_threads(2)
    sys.path.insert(0, str(ROOT / "vendor/moment_detr"))
    from run_on_video import clip
    import live

    if hashlib.sha256(live.CHECKPOINT.read_bytes()).hexdigest() != live.CLIP_SHA:
        raise SystemExit("The pinned local CLIP checkpoint is unavailable.")
    model, _ = clip.load(str(live.CHECKPOINT), device="cpu", jit=False)
    model.float().eval()

    def text(prompts):
        tokens = clip.tokenize(prompts, context_length=77, max_valid_length=77)
        return F.normalize(model.encode_text(tokens)["pooler_output"].float(), dim=-1).numpy()

    converted, missing, started = [], [], time.time()
    for vid, questions in json.loads(args.questions.read_text()).items():
        source = args.clips / f"{vid}.mp4"
        if not source.is_file():
            missing.append(vid)
            continue
        try:
            media, was_converted = readable(source, args.out / "converted")
        except (subprocess.CalledProcessError, ValueError):
            missing.append(vid)
            continue
        if was_converted:
            converted.append(vid)
        windows = bins(0, inspect_video(media)["duration_s"], 1)
        last = last_frame_s(media)
        try:
            images = np.stack([frame(media, min((a + b) / 2, last), (224, 224), center_crop=True) for a, b in windows])
        except ValueError:  # protocol: a source that cannot be decoded is missing for every method
            missing.append(vid)
            continue
        with torch.inference_mode():
            x = (torch.from_numpy(images).permute(0, 3, 1, 2).float() / 255 - torch.from_numpy(MEAN)) / torch.from_numpy(STD)
            frames = np.concatenate([F.normalize(model.encode_image(x[i:i + 16]).float(), dim=-1).numpy()
                                     for i in range(0, len(x), 16)])
            question = text([f"Question: {q['question']}" for q in questions])
            answers = np.zeros((len(questions), 5, frames.shape[1]), np.float32)
            for i, q in enumerate(questions):
                answers[i, :len(q["choices"])] = text([f"Question: {q['question']} Answer: {c}." for c in q["choices"]])
        np.savez_compressed(args.out / f"{vid}.npz", frames=frames, windows=np.asarray(windows), question=question,
                            answers=answers, choice_count=np.array([len(q["choices"]) for q in questions]),
                            qids=np.array([q["qid"] for q in questions]))
    receipt = dict(questions=str(args.questions.resolve()), checkpoint_sha256=live.CLIP_SHA, convert_args=CONVERT,
                   converted=converted, missing=missing, wall_seconds=round(time.time() - started, 1),
                   code_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in [Path(__file__), HERE.parent / "retrieval.py"]})
    (args.out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(dict(videos=len(json.loads(args.questions.read_text())), converted=len(converted),
                          missing=len(missing))))


if __name__ == "__main__":
    main()
