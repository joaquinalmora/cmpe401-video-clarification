"""Source-bound, single-use execution of the local CLIP evidence QA backend."""

import argparse
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from answer import HERE, ROOT, digest, get_interval, inspect_video, load_request
from retrieval import answer, frame, last_frame_s

CHECKPOINT = ROOT / ".cache/ViT-B-32.pt"
CLIP_SHA = "40d365715913c9da98579312b702a82c18be219cc2a73407c4526f58eba950af"
SCHEMA = "evidence-qa-clip-v1"


def save_new(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write("\n")


def code_hashes():
    files = [HERE / n for n in ("answer.py", "retrieval.py", "live.py", "view.html")]
    files.extend(
        ROOT / p
        for p in (
            "workflow_compare/compare.py",
            "scripts/verify_portfolio_browser.py",
            "src/clarify_video/scoped_supervision.py",
            "vendor/moment_detr/run_on_video/clip/clip.py",
            "vendor/moment_detr/run_on_video/clip/model.py",
            "vendor/moment_detr/run_on_video/clip/simple_tokenizer.py",
            "vendor/moment_detr/run_on_video/clip/bpe_simple_vocab_16e6.txt.gz",
        )
    )
    return {str(p.relative_to(ROOT)): digest(p) for p in files}


def deadline(value):
    end = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if end.tzinfo is None:
        raise ValueError("Availability deadline must include its time zone.")
    return end.timestamp()


def prepare(args):
    if args.out.exists() or args.activation.exists():
        raise ValueError("Use a new output directory and new activation path.")
    available = deadline(args.available_until) - time.time()
    if not 10 < available <= 86400:
        raise ValueError(
            "Supply a current availability deadline within the next 24 hours."
        )
    if digest(CHECKPOINT) != CLIP_SHA:
        raise ValueError("The pinned local CLIP checkpoint is unavailable.")
    get_interval(load_request(args.request), inspect_video(args.media))
    receipt = dict(
        schema=SCHEMA,
        activation=str(args.activation.resolve()),
        out=str(args.out.resolve()),
        media=str(args.media.resolve()),
        request=str(args.request.resolve()),
        source_sha256=digest(args.media),
        request_sha256=digest(args.request),
        files=code_hashes(),
        checkpoint_sha256=CLIP_SHA,
        available_until=args.available_until,
        created_utc=datetime.now(timezone.utc).isoformat(),
        time_cap_s=180,
    )
    args.activation.parent.mkdir(parents=True, exist_ok=True)
    save_new(args.activation, receipt)


class Clip:
    tolerance = 0.008

    def __init__(self, path, question, choices, progress):
        import torch
        import torch.nn.functional as F

        sys.path.insert(0, str(ROOT / "vendor/moment_detr"))
        from run_on_video import clip
        from run_on_video.clip.clip import _tokenizer

        torch.set_num_threads(2)
        torch.set_num_interop_threads(2)
        self.torch = torch
        self.F = F
        self.media = path
        self.last_frame = last_frame_s(path)
        self.progress = progress
        self.choices = choices
        prompts = [f"Question: {question} Answer: {choice}." for choice in choices]
        if any(len(_tokenizer.encode(p)) > 75 for p in prompts):
            raise ValueError(
                "Question plus each choice must fit the 75-content-token CLIP context."
            )
        self.model, _ = clip.load(str(CHECKPOINT), device="cpu", jit=False)
        self.model.float().eval()
        self.calls = 0
        with torch.inference_mode():
            tokens = clip.tokenize(prompts, context_length=77, max_valid_length=77)
            embeds = self.forward(
                "text",
                len(prompts),
                lambda: self.model.encode_text(tokens)["pooler_output"],
            )
            self.text = F.normalize(embeds.float(), dim=-1)
        self.mean = torch.tensor([0.48145466, 0.4578275, 0.40821073]).reshape(
            1, 3, 1, 1
        )
        self.std = torch.tensor([0.26862954, 0.26130258, 0.27577711]).reshape(
            1, 3, 1, 1
        )

    def forward(self, kind, n, operation):
        event = f"{self.calls:03}-{kind}"
        self.calls += 1
        save_new(self.progress / (event + "-issued.json"), {"items": n})
        result = operation()
        save_new(self.progress / (event + "-confirmed.json"), {"items": n})
        return result

    def score(self, windows):
        import numpy as np

        outputs = []
        with self.torch.inference_mode():
            for i in range(0, len(windows), 4):
                group = windows[i : i + 4]
                images = [
                    frame(
                        self.media,
                        min((a + b) / 2, self.last_frame),
                        (224, 224),
                        center_crop=True,
                    )
                    for a, b in group
                ]
                x = (
                    self.torch.from_numpy(np.stack(images)).permute(0, 3, 1, 2).float()
                    / 255
                )
                x = (x - self.mean) / self.std
                embedding = self.forward(
                    "image", len(group), lambda: self.model.encode_image(x)
                )
                outputs.append(
                    (self.F.normalize(embedding.float(), dim=-1) @ self.text.T)
                    .cpu()
                    .numpy()
                )
        return np.concatenate(outputs, axis=0)

    def explain(self, choice, score):
        return (
            f"The sampled frame gave the prompt ending in “{self.choices[choice]}” the highest "
            f"image–text cosine similarity ({score:.3f}). Play the interval to inspect its visual support."
        )


def validate(plan, activation, media, request, out):
    expected = {
        "schema": SCHEMA,
        "activation": str(activation),
        "media": str(media),
        "request": str(request),
        "out": str(out),
        "source_sha256": digest(media),
        "request_sha256": digest(request),
        "checkpoint_sha256": CLIP_SHA,
        "files": code_hashes(),
        "time_cap_s": 180,
    }
    if (
        any(plan.get(k) != v for k, v in expected.items())
        or digest(CHECKPOINT) != CLIP_SHA
    ):
        raise ValueError(
            "CLIP activation does not match these sources, code, output and local checkpoint."
        )
    if deadline(plan["available_until"]) <= time.time() + 5:
        raise ValueError("CLIP activation availability has expired.")


def supervise(media, request, out, activation):
    import psutil

    sys.path.insert(0, str(ROOT / "scripts"))
    from verify_portfolio_browser import watched

    plan = json.loads(activation.read_text())
    validate(plan, activation, media, request, out)
    lock_path = ROOT.parent / "outputs/phase2-pilots-20261015/compute.lock"
    with lock_path.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if out.exists():
            raise ValueError("CLIP activation requires its fresh output directory.")
        out.mkdir(parents=True)
        consumed = activation.with_name(activation.name + ".consumed.json")
        save_new(
            consumed,
            {
                "activation_sha256": digest(activation),
                "output": str(out),
                "controller_pid": os.getpid(),
                "controller_created": psutil.Process().create_time(),
            },
        )
        command = [
            "/usr/bin/caffeinate",
            "-i",
            sys.executable,
            "-B",
            str(HERE / "live.py"),
            "worker",
            "--activation",
            str(activation),
        ]
        remaining = deadline(plan["available_until"]) - time.time()
        result = watched(
            command,
            out / "control",
            min(remaining, plan["time_cap_s"]),
            lambda: time.time() >= deadline(plan["available_until"]),
        )
        if result["status"] != "passed":
            raise ValueError(
                f"CLIP worker stopped ({result['reason']}); see {out / 'control'}."
            )
    return json.loads((out / "worker-prediction.json").read_text())


def worker(activation):
    import psutil

    plan = json.loads(activation.read_text())
    media, request, out = [Path(plan[k]) for k in ("media", "request", "out")]
    consumed = json.loads(
        activation.with_name(activation.name + ".consumed.json").read_text()
    )
    if (
        consumed["activation_sha256"] != digest(activation)
        or consumed["output"] != str(out)
        or not any(
            p.pid == consumed["controller_pid"]
            and abs(p.create_time() - consumed["controller_created"]) < 0.01
            for p in psutil.Process().parents()
        )
    ):
        raise ValueError(
            "Worker must be launched by the live controller for this consumed activation."
        )
    validate(plan, activation, media, request, out)
    progress = out / "model-calls"
    progress.mkdir()
    os.environ.update(
        OMP_NUM_THREADS="2",
        OPENBLAS_NUM_THREADS="2",
        MKL_NUM_THREADS="2",
        VECLIB_MAXIMUM_THREADS="2",
    )
    req = load_request(request)
    interval = get_interval(req, inspect_video(media))
    model = Clip(media, req["question"], req["choices"], progress)
    result = answer(model, req["choices"], interval)
    result["activation_sha256"] = digest(activation)
    result["checkpoint_sha256"] = CLIP_SHA
    save_new(out / "worker-prediction.json", result)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare")
    prep.add_argument("media", type=Path)
    prep.add_argument("--request", required=True, type=Path)
    prep.add_argument("--out", required=True, type=Path)
    prep.add_argument("--activation", required=True, type=Path)
    prep.add_argument("--available-until", required=True)
    work = sub.add_parser("worker")
    work.add_argument("--activation", required=True, type=Path)
    args = ap.parse_args()
    try:
        if args.command == "prepare":
            prepare(args)
        else:
            worker(args.activation.resolve())
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
        ap.exit(2, f"CLIP activation failed: {e}\n")


if __name__ == "__main__":
    main()
