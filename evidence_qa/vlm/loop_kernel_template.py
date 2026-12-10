"""Time-R1 as the localizer of the interactive loop (docs/timer1-loop-20261210.md). Built by evidence_qa/vlm/loop.py.

Each embedded job is a query on a video region; targets are never embedded. --fake swaps in a stand-in model and
--clips points at local media, for the local process E2E. The Qwen class is the one validated on NExT-GQA
(kernel_template.py), including the time-step fix.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

JOBS = None  # replaced by loop.py: [{case, vid, query, duration, region: [start, end]}]
STAGE = None
DATASET = None
MODEL = "Boshenxx/Time-R1-7B"
PROMPT = ("Find the moment in this video described by the query, and give its start and end time in seconds. "
          "The video is {duration:.1f} seconds long.\n\nQuery: {query}\n\n"
          'Reply with JSON only: {{"start": <seconds>, "end": <seconds>}}')
FPS = 2.0
FRAME_SIZE = (224, 168)
MAX_FRAMES = 128


def parse_span(text, duration):
    """The last JSON object with numeric start and end, clipped to [0, duration]; None if no nonempty span remains."""
    for block in reversed(re.findall(r"\{[^{}]*\}", text)):
        try:
            data = json.loads(block)
            start, end = float(data["start"]), float(data["end"])
        except (ValueError, KeyError, TypeError):
            continue
        start, end = max(0.0, start), min(end, duration)
        return [start, end] if end > start else None
    return None


def frames(path, region):
    """Frames of [start, end) at FPS, thinned uniformly to at most MAX_FRAMES (even count); returns (array, fps)."""
    import numpy as np
    start, end = region
    length = end - start
    effective = min(FPS, MAX_FRAMES / length)
    w, h = FRAME_SIZE
    raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", str(path),
                          "-vf", f"fps={effective},scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"],
                         capture_output=True, check=True).stdout
    video = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)[:MAX_FRAMES]
    return video[: len(video) // 2 * 2], effective


class Fake:
    revision = "fake"
    temporal_patch_size = 2

    def answer(self, video, fps, prompt):
        self.last_step = self.temporal_patch_size / fps
        length = len(video) / fps
        return f'{{"start": {length * 0.25:.1f}, "end": {length * 0.5:.1f}}}' if "street" in prompt else "no idea"


class Qwen:
    def __init__(self, repo):
        import torch
        from huggingface_hub import HfApi
        from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
        self.torch = torch
        self.revision = HfApi().model_info(repo).sha
        self.processor = AutoProcessor.from_pretrained(repo, revision=self.revision)
        self.model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
            repo, revision=self.revision, torch_dtype=torch.float16, device_map="auto", attn_implementation="sdpa").eval()

    def answer(self, video, fps, prompt):
        messages = [{"role": "user", "content": [{"type": "video"}, {"type": "text", "text": prompt}]}]
        text = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        clip = self.torch.from_numpy(video.copy()).permute(0, 3, 1, 2)
        inputs = self.processor(text=[text], videos=[clip], fps=fps, return_tensors="pt").to(self.model.device)
        # Frames passed as arrays are assumed to be 24 fps; set the seconds per temporal patch from the real rate.
        step = self.processor.video_processor.temporal_patch_size / fps
        inputs["second_per_grid_ts"] = self.torch.tensor([step], device=self.model.device)
        with self.torch.inference_mode():
            out = self.model.generate(**inputs, max_new_tokens=256, do_sample=False, use_cache=True)
        self.last_step = step
        return self.processor.batch_decode(out[:, inputs["input_ids"].shape[1]:], skip_special_tokens=True)[0]


def main():
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("/kaggle/working/loop"))
    ap.add_argument("--clips", type=Path, help="local media folder instead of the Kaggle dataset (E2E)")
    ap.add_argument("--fake", action="store_true", help="stand-in model (E2E)")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    started = time.time()
    # Kaggle has mounted datasets at /kaggle/input/<slug> and deeper; find the folder that holds the clips.
    clips = args.clips or next(Path("/kaggle/input").rglob(f"{JOBS[0]['vid']}.mp4")).parent
    model = Fake() if args.fake else Qwen(MODEL)
    predictions, raw, seconds, sampled = {}, {}, {}, {}
    stopped = None
    for job in JOBS:
        if time.time() - started > 2 * 3600:  # protocol: stop starting new calls after 2 hours
            stopped = job["case"]
            break
        start, end = job["region"]
        video, fps = frames(clips / f"{job['vid']}.mp4", job["region"])
        sampled[job["case"]] = dict(frames=len(video), fps=round(fps, 4), region=job["region"])
        prompt = PROMPT.format(duration=end - start, query=job["query"])
        t0 = time.time()
        try:
            reply = model.answer(video, fps, prompt)
        except Exception as error:  # protocol: a failed generation is missing, never retried
            reply = f"ERROR {type(error).__name__}: {error}"[:500]
            if not args.fake:
                import torch
                torch.cuda.empty_cache()
        seconds[job["case"]] = round(time.time() - t0, 2)
        step = getattr(model, "last_step", None)
        length = end - start
        sampled[job["case"]]["second_per_grid_ts"] = step
        if step is not None and abs(len(video) / 2 * step - length) > step:  # protocol: the timeline must match
            raise SystemExit(f"Time-step check failed for {job['case']}: {len(video)} frames x {step}/2 vs {length} s")
        raw[job["case"]] = reply
        span = parse_span(reply, end - start)
        predictions[job["case"]] = None if span is None else [span[0] + start, span[1] + start]
    (args.out / "predictions.json").write_text(json.dumps(dict(stage=STAGE, predictions=predictions, raw=raw), indent=1) + "\n")
    versions = {}
    if not args.fake:
        import torch
        import transformers
        versions = dict(torch=torch.__version__, transformers=transformers.__version__,
                        gpus=[torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())])
    receipt = dict(protocol="docs/timer1-loop-20261210.md", stage=STAGE, fake=args.fake, model=MODEL, revision=model.revision,
                   fps=FPS, frame_size=FRAME_SIZE, max_frames=MAX_FRAMES, jobs=len(JOBS),
                   missing=sum(v is None for v in predictions.values()), sampled=sampled, seconds=seconds,
                   stopped_before=stopped, short_regions=[c for c, v in sampled.items() if v["region"][1] - v["region"][0] < 4],
                   wall_seconds=round(time.time() - started, 1),
                   versions=versions, python=sys.version.split()[0])
    (args.out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({k: receipt[k] for k in ["stage", "jobs", "missing", "wall_seconds", "stopped_before"]}, indent=2))


if __name__ == "__main__":
    main()
