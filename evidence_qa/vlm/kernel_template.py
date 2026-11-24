"""Zero-shot video-language models on a NExT-GQA cohort (docs/nextgqa-vlm-20261124.md). Built by evidence_qa/vlm/build.py.

The cohort's questions and the unchanged clip extractor are embedded; answer keys never are. --fake swaps in a
stand-in model and --clips skips the download, for the local process E2E.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

EXTRACT_SOURCE = None  # replaced by build.py
QUESTIONS = None
MANIFEST = None
DEFAULT_ARGS = None  # arguments baked in by build.py; Kaggle runs scripts without any
MODELS = {"qwen25vl7b": "Qwen/Qwen2.5-VL-7B-Instruct", "timer1_7b": "Boshenxx/Time-R1-7B"}
PROMPTS = {
    "p1": ("Answer the multiple-choice question about this video, and give the time span in seconds of the part of "
           "the video that shows the evidence for your answer. The video is {duration:.1f} seconds long.\n\n"
           "Question: {question}\nOptions:\n{options}\n\n"
           'Reply with JSON only: {{"answer": "<letter>", "start": <seconds>, "end": <seconds>}}'),
    "p2": ("First find when in the video the evidence for this question happens, then choose the answer. "
           "The video is {duration:.1f} seconds long.\n\n"
           "Question: {question}\nOptions:\n{options}\n\n"
           'Reply with JSON only: {{"answer": "<letter>", "start": <seconds>, "end": <seconds>}}'),
}
FRAME_SIZE = (224, 168)  # multiples of 28, 4:3; 392x280 ran out of memory on a T4 in the smoke run
MAX_FRAMES = 128
CONVERT = ["-map", "0:v:0", "-vf", "crop=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-preset", "medium",
           "-crf", "18", "-pix_fmt", "yuv420p", "-an"]
LETTERS = "ABCDE"


def parse_reply(text, n_choices, duration):
    """Return {answer_index, span}, the span clipped to [0, duration], or None when no valid answer and nonempty span remain."""
    for block in reversed(re.findall(r"\{[^{}]*\}", text)):
        try:
            data = json.loads(block)
            letter = re.sub(r"[^A-Za-z]", "", str(data["answer"])).upper()
            start, end = float(data["start"]), float(data["end"])
        except (ValueError, KeyError, TypeError):
            continue
        if len(letter) != 1 or letter not in LETTERS[:n_choices]:
            return None
        if end <= start:
            return None
        start, end = max(0.0, start), min(end, duration)
        if end <= start:
            return None
        return dict(answer_index=LETTERS.index(letter), span=[start, end])
    return None


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,format_name", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    fmt = json.loads(out)["format"]
    return float(fmt["duration"]), "mp4" in fmt["format_name"].split(",")


def frames(path, duration, fps):
    """Frames at `fps`, uniformly thinned to at most MAX_FRAMES (an even count); returns (uint8 array, effective fps)."""
    import numpy as np
    effective = min(fps, MAX_FRAMES / duration)
    w, h = FRAME_SIZE
    raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-vf", f"fps={effective},scale={w}:{h}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"], capture_output=True, check=True).stdout
    video = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)[:MAX_FRAMES]
    return video[: len(video) // 2 * 2], effective


class Fake:
    revision = "fake"

    def answer(self, video, fps, prompt):
        return '{"answer": "B", "start": 5, "end": 7}' if "signal light" in prompt else "I cannot tell."


class Qwen:
    def __init__(self, repo, vision_fp32=False):
        import torch
        from huggingface_hub import HfApi
        from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
        self.torch = torch
        self.revision = HfApi().model_info(repo).sha
        self.processor = AutoProcessor.from_pretrained(repo, revision=self.revision)
        self.model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
            repo, revision=self.revision, torch_dtype=torch.float16, device_map="auto", attn_implementation="sdpa").eval()
        if vision_fp32:  # protocol fallback for float16 overflow in the vision tower
            self.model.visual.float()

    def answer(self, video, fps, prompt):
        messages = [{"role": "user", "content": [{"type": "video"}, {"type": "text", "text": prompt}]}]
        text = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        clip = self.torch.from_numpy(video.copy()).permute(0, 3, 1, 2)
        inputs = self.processor(text=[text], videos=[clip], fps=fps, return_tensors="pt").to(self.model.device)
        # The processor ignores `fps` for frames passed as arrays and assumes 24 fps, which compresses the video's
        # timeline (found in the first development run). Set the seconds per temporal patch from the sampled rate.
        step = self.processor.video_processor.temporal_patch_size / fps
        inputs["second_per_grid_ts"] = self.torch.tensor([step], device=self.model.device)
        with self.torch.inference_mode():
            out = self.model.generate(**inputs, max_new_tokens=256, do_sample=False, use_cache=True)
        if not hasattr(self, "time_check"):  # confirm the frame rate reaches the model's time encoding
            self.time_check = dict(fps=fps, second_per_grid_ts=inputs["second_per_grid_ts"].tolist())
        return self.processor.batch_decode(out[:, inputs["input_ids"].shape[1]:], skip_special_tokens=True)[0]


def main():
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("/kaggle/working/vlm"))
    ap.add_argument("--clips", type=Path, help="local clips instead of downloading (E2E)")
    ap.add_argument("--fake", action="store_true", help="stand-in model (E2E)")
    ap.add_argument("--models", nargs="+", default=list(MODELS))
    ap.add_argument("--configs", nargs="+", default=["1:p1", "1:p2", "2:p1", "2:p2"], help="fps:prompt")
    ap.add_argument("--vision-fp32", action="store_true")
    args = ap.parse_args(sys.argv[1:] or DEFAULT_ARGS)
    args.out.mkdir(parents=True, exist_ok=False)
    started = time.time()
    clips = args.clips
    if clips is None:
        work = Path("/tmp/vlm")
        work.mkdir(parents=True, exist_ok=True)
        (work / "extract_media.py").write_text(EXTRACT_SOURCE)
        (work / "manifest.json").write_text(json.dumps(MANIFEST))
        clips = work / "clips"
        subprocess.run([sys.executable, "-B", str(work / "extract_media.py"), str(work / "manifest.json"), str(clips)], check=True)
    converted, media = [], {}
    for vid in QUESTIONS:
        path = clips / f"{vid}.mp4"
        duration, is_mp4 = probe(path)
        if not is_mp4:
            target = args.out / "converted" / f"{vid}.mp4"
            target.parent.mkdir(exist_ok=True)
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), *CONVERT, str(target)], check=True)
            path, converted = target, converted + [vid]
            duration, _ = probe(path)
        media[vid] = (path, duration)

    results, revisions, sampled, time_checks = {}, {}, {}, {}
    for name in (["fake"] if args.fake else args.models):
        model = Fake() if args.fake else Qwen(MODELS[name], args.vision_fp32)
        revisions[name] = model.revision
        for config in args.configs:
            fps, prompt_id = config.split(":")
            run = dict(predictions={}, missing=[], raw={}, seconds={})
            sampled.setdefault(config, {})
            for vid, questions in QUESTIONS.items():
                path, duration = media[vid]
                video, effective = frames(path, duration, float(fps))
                sampled[config][vid] = dict(frames=len(video), fps=round(effective, 4), duration=duration)
                for q in questions:
                    case = f"{vid}-{q['qid']}"
                    options = "\n".join(f"({LETTERS[i]}) {c}" for i, c in enumerate(q["choices"]))
                    prompt = PROMPTS[prompt_id].format(question=q["question"], options=options, duration=duration)
                    t0 = time.time()
                    try:
                        reply = model.answer(video, effective, prompt)
                    except Exception as error:  # protocol: OOM or a failed generation is missing, never retried
                        reply = f"ERROR {type(error).__name__}: {error}"[:500]
                        if not args.fake:
                            import torch
                            torch.cuda.empty_cache()
                    run["seconds"][case] = round(time.time() - t0, 2)
                    run["raw"][case] = reply
                    parsed = parse_reply(reply, len(q["choices"]), duration)
                    if parsed is None:
                        run["missing"].append(case)
                    else:
                        run["predictions"][case] = parsed
            results[f"{name}|{fps}|{prompt_id}"] = run
            time_checks[name] = getattr(model, "time_check", None)
            print(name, config, len(run["predictions"]), "parsed", len(run["missing"]), "missing", flush=True)
        del model
    (args.out / "predictions.json").write_text(json.dumps(results, indent=1) + "\n")
    versions = {}
    if not args.fake:
        import torch
        import transformers
        versions = dict(torch=torch.__version__, transformers=transformers.__version__,
                        gpus=[torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())])
    receipt = dict(protocol="docs/nextgqa-vlm-20261124.md", fake=args.fake, models={n: MODELS.get(n) for n in revisions},
                   revisions=revisions, configs=args.configs, vision_fp32=args.vision_fp32, frame_size=FRAME_SIZE, max_frames=MAX_FRAMES,
                   converted=converted, sampled=sampled, time_check=time_checks, videos=len(QUESTIONS), questions=sum(map(len, QUESTIONS.values())),
                   wall_seconds=round(time.time() - started, 1), versions=versions, python=sys.version.split()[0])
    (args.out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
