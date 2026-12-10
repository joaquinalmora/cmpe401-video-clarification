"""LoRA fine-tune of Time-R1-7B on NExT-GQA validation grounding labels (docs/nextgqa-timer1-lora-20261210.md).

Built by evidence_qa/vlm/lora_build.py. Frames, prompt P1 and the time-step fix are the ones of kernel_template.py.
--smoke trains a few steps and reports memory and step time; the real run trains in the fixed example order until
the pass ends or the time cap is reached, then saves the adapter.
"""
import argparse
import json
import math
import os
import random
import subprocess
import sys
import time
from pathlib import Path

EXTRACT_SOURCE = None  # replaced by lora_build.py
EXAMPLES = None
MANIFEST = None
DEFAULT_ARGS = None
REPO, REVISION = "Boshenxx/Time-R1-7B", "9cdff40f6253b306e7dc59af12ba1701ebce479a"
PROMPT = ("Answer the multiple-choice question about this video, and give the time span in seconds of the part of "
          "the video that shows the evidence for your answer. The video is {duration:.1f} seconds long.\n\n"
          "Question: {question}\nOptions:\n{options}\n\n"
          'Reply with JSON only: {{"answer": "<letter>", "start": <seconds>, "end": <seconds>}}')
FPS, FRAME_SIZE, MAX_FRAMES = 2.0, (224, 168), 128
LETTERS = "ABCDE"
CONVERT = ["-map", "0:v:0", "-vf", "crop=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-preset", "medium",
           "-crf", "18", "-pix_fmt", "yuv420p", "-an"]
LORA_TARGETS = ("q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj")


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,format_name", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    fmt = json.loads(out)["format"]
    return float(fmt["duration"]), "mp4" in fmt["format_name"].split(",")


def frames(path, duration):
    import numpy as np
    effective = min(FPS, MAX_FRAMES / duration)
    w, h = FRAME_SIZE
    raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-vf", f"fps={effective},scale={w}:{h}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"], capture_output=True, check=True).stdout
    video = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)[:MAX_FRAMES]
    return video[: len(video) // 2 * 2], effective


def main():
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("/kaggle/working/lora"))
    ap.add_argument("--clips", type=Path)
    ap.add_argument("--smoke", type=int, default=0, help="train only this many examples and report memory/time")
    ap.add_argument("--limit", type=int, default=0, help="train the first N examples (set from the smoke step time)")
    ap.add_argument("--hours", type=float, default=10.5, help="hard stop: save and end after this many hours")
    args = ap.parse_args(sys.argv[1:] or DEFAULT_ARGS)
    args.out.mkdir(parents=True, exist_ok=False)
    started = time.time()
    clips = args.clips
    if clips is None:
        work = Path("/tmp/lora")
        work.mkdir(parents=True, exist_ok=True)
        (work / "extract_media.py").write_text(EXTRACT_SOURCE)
        (work / "manifest.json").write_text(json.dumps(MANIFEST))
        clips = work / "clips"
        subprocess.run([sys.executable, "-B", str(work / "extract_media.py"), str(work / "manifest.json"), str(clips)], check=True)
    download_seconds = time.time() - started

    # Kaggle's image ships an old torchao that peft refuses to load beside; this study does not use it.
    subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"], check=False)
    try:
        import peft  # noqa: F401
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "peft"], check=True)
    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
    torch.manual_seed(401)
    random.seed(401)
    processor = AutoProcessor.from_pretrained(REPO, revision=REVISION)
    model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
        REPO, revision=REVISION, torch_dtype=torch.float16, device_map="auto", attn_implementation="sdpa",
        # On two 16 GB T4s keep headroom on the first card; one large GPU needs no split.
        max_memory={0: "13GiB", 1: "15GiB"} if torch.cuda.device_count() == 2 else None)
    model.config.use_cache = False
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
    names = [n for n, _ in model.named_modules() if n.endswith(LORA_TARGETS) and "visual" not in n]
    if not names or any("visual" in n for n in names):
        raise SystemExit("LoRA targets must be language-model projections only")
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, target_modules=names, bias="none"))
    for p in model.parameters():
        if p.requires_grad:
            p.data = p.data.float()
    trainable = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(trainable, lr=1e-4, weight_decay=0.0)
    examples = EXAMPLES[: args.smoke or args.limit or len(EXAMPLES)]
    accumulation = 2 if args.smoke else 8
    total_steps = max(1, math.ceil(len(examples) / accumulation))
    schedule = torch.optim.lr_scheduler.LambdaLR(
        optimizer, lambda s: min(1.0, (s + 1) / 20) * max(0.0, 1 - s / total_steps))
    scaler = torch.amp.GradScaler("cuda")
    first_device = next(model.parameters()).device
    log, media, skipped = [], {}, []
    model.train()
    seen = 0
    for i, ex in enumerate(examples):
        if time.time() - started > args.hours * 3600:  # hard stop; the adapter is saved below
            break
        try:
            if ex["video_id"] not in media:
                path = clips / f"{ex['video_id']}.mp4"
                duration, is_mp4 = probe(path)
                if not is_mp4:
                    converted = Path("/tmp/lora/converted") / path.name
                    converted.parent.mkdir(parents=True, exist_ok=True)
                    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), *CONVERT, str(converted)], check=True)
                    path = converted
                    duration, _ = probe(path)
                media[ex["video_id"]] = (path, duration)
            path, duration = media[ex["video_id"]]
            video, fps = frames(path, duration)
            options = "\n".join(f"({LETTERS[k]}) {c}" for k, c in enumerate(ex["choices"]))
            prompt = PROMPT.format(duration=duration, question=ex["question"], options=options)
            start, end = max(0.0, ex["span"][0]), min(duration, ex["span"][1])  # clipped like the scorer
            target = json.dumps({"answer": ex["answer"], "start": round(start, 1), "end": round(end, 1)})
            user = [{"role": "user", "content": [{"type": "video"}, {"type": "text", "text": prompt}]}]
            full = user + [{"role": "assistant", "content": [{"type": "text", "text": target}]}]
            clip = torch.from_numpy(video.copy()).permute(0, 3, 1, 2)
            prompt_text = processor.apply_chat_template(user, tokenize=False, add_generation_prompt=True)
            full_text = processor.apply_chat_template(full, tokenize=False)
            prompt_ids = processor(text=[prompt_text], videos=[clip], fps=fps, return_tensors="pt")["input_ids"]
            batch = processor(text=[full_text], videos=[clip], fps=fps, return_tensors="pt")
            ids = batch["input_ids"]
            keep = ids.shape[1] - prompt_ids.shape[1] + 1  # logits only for the reply positions
            targets = ids[:, -keep + 1:]
            batch["second_per_grid_ts"] = torch.tensor([processor.video_processor.temporal_patch_size / fps])
            batch = {k: v.to(first_device) for k, v in batch.items()}
            with torch.autocast("cuda", dtype=torch.float16):
                logits = model(**batch, logits_to_keep=keep).logits
            logits = logits[:, :-1].float()
            loss = torch.nn.functional.cross_entropy(logits.reshape(-1, logits.shape[-1]),
                                                     targets.to(logits.device).reshape(-1)) / accumulation
            if not torch.isfinite(loss):
                raise FloatingPointError("Nonfinite loss")
            scaler.scale(loss).backward()
            seen += 1
            entry = dict(i=i, case=f"{ex['video_id']}-{ex['qid']}", loss=float(loss) * accumulation,
                         tokens=int(batch["input_ids"].shape[1]), seconds=round(time.time() - started, 1))
        except Exception as error:  # an example that cannot be loaded or overflows is skipped and logged
            skipped.append(dict(i=i, case=f"{ex['video_id']}-{ex['qid']}", reason=f"{type(error).__name__}: {error}"[:300]))
            optimizer.zero_grad(set_to_none=True)
            torch.cuda.empty_cache()
            continue
        if seen % accumulation == 0:
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(trainable, 1.0)
            before = scaler.get_scale()
            scaler.step(optimizer)
            scaler.update()
            entry["scale"] = scaler.get_scale()
            entry["skipped_step"] = scaler.get_scale() < before  # the scaler skipped this step on inf/NaN
            if (seen // accumulation) % 50 == 0:
                model.save_pretrained(args.out / "adapter-checkpoint")
            optimizer.zero_grad(set_to_none=True)
            schedule.step()
            entry["step"] = seen // accumulation
            entry["lr"] = schedule.get_last_lr()[0]
        log.append(entry)
        if i % 25 == 0 or args.smoke:
            print(json.dumps(entry), flush=True)
    model.save_pretrained(args.out / "adapter")
    memory = [torch.cuda.max_memory_allocated(d) / 2**30 for d in range(torch.cuda.device_count())]
    import peft
    import transformers
    steps = [e for e in log if "step" in e]
    receipt = dict(protocol="docs/nextgqa-timer1-lora-20261210.md", smoke=args.smoke, limit=args.limit,
                   examples_planned=len(examples), optimizer_steps=len(steps),
                   skipped_steps=sum(e["skipped_step"] for e in steps),
                   mean_seconds_per_example=round((log[-1]["seconds"] - log[0]["seconds"]) / max(1, len(log) - 1), 2) if log else None,
                   videos_trained=len({e["case"].split("-")[0] for e in log}),
                   examples_trained=seen, skipped=skipped, accumulation=accumulation, total_steps=total_steps,
                   lora_targets=len(names), trainable_parameters=sum(p.numel() for p in trainable),
                   peak_memory_gib=[round(m, 2) for m in memory], download_seconds=round(download_seconds, 1),
                   wall_seconds=round(time.time() - started, 1), revision=REVISION,
                   versions=dict(torch=torch.__version__, transformers=transformers.__version__, peft=peft.__version__,
                                 gpus=[torch.cuda.get_device_name(d) for d in range(torch.cuda.device_count())]))
    (args.out / "log.json").write_text(json.dumps(log) + "\n")
    (args.out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({k: receipt[k] for k in ["examples_trained", "peak_memory_gib", "wall_seconds"]}))


if __name__ == "__main__":
    main()
