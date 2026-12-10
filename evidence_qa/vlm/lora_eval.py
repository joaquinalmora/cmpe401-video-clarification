"""Test for the Time-R1 LoRA fine-tune (docs/nextgqa-timer1-lora-20261210.md): base and fine-tuned on one cohort.

Uses the frozen kernel_template.py frames, prompt P1, time-step fix and parsing. One model is loaded once; the
base arm runs with the adapter disabled and the fine-tuned arm with it enabled, unmerged. Writes predictions.json
({"timer1_base": {...}, "timer1_lora": {...}}) and receipt.json.
"""
import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kernel_template as K  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--questions", type=Path, required=True)
    ap.add_argument("--clips", type=Path, required=True)
    ap.add_argument("--adapter", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    import torch
    from peft import PeftModel
    started = time.time()
    qwen = K.Qwen(K.MODELS["timer1_7b"])
    qwen.model = PeftModel.from_pretrained(qwen.model, args.adapter)
    qwen.model.eval()
    questions = json.loads(args.questions.read_text())
    media = {}
    for vid in questions:
        path = args.clips / f"{vid}.mp4"
        duration, is_mp4 = K.probe(path)
        if not is_mp4:
            target = args.out / "converted" / f"{vid}.mp4"
            target.parent.mkdir(exist_ok=True)
            import subprocess
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), *K.CONVERT, str(target)], check=True)
            path = target
            duration, _ = K.probe(path)
        media[vid] = (path, duration)
    results, raw = {}, {}
    for arm in ["timer1_base", "timer1_lora"]:
        results[arm], raw[arm] = {}, {}
        for vid, items in questions.items():
            path, duration = media[vid]
            video, fps = K.frames(path, duration, 2.0)
            for q in items:
                case = f"{vid}-{q['qid']}"
                options = "\n".join(f"({K.LETTERS[i]}) {c}" for i, c in enumerate(q["choices"]))
                prompt = K.PROMPTS["p1"].format(question=q["question"], options=options, duration=duration)
                try:
                    if arm == "timer1_base":
                        with qwen.model.disable_adapter():
                            reply = qwen.answer(video, fps, prompt)
                    else:
                        reply = qwen.answer(video, fps, prompt)
                except Exception as error:  # protocol: a failed generation is missing, never retried
                    reply = f"ERROR {type(error).__name__}: {error}"[:500]
                    torch.cuda.empty_cache()
                raw[arm][case] = reply
                parsed = K.parse_reply(reply, len(q["choices"]), duration)
                if parsed is not None:
                    results[arm][case] = parsed
        print(arm, len(results[arm]), "parsed", flush=True)
    (args.out / "predictions.json").write_text(json.dumps(results, indent=1) + "\n")
    (args.out / "raw.json").write_text(json.dumps(raw, indent=1) + "\n")
    import transformers
    import peft
    receipt = dict(protocol="docs/nextgqa-timer1-lora-20261210.md", revision=qwen.revision, adapter=str(args.adapter),
                   questions=sum(map(len, questions.values())), parsed={a: len(r) for a, r in results.items()},
                   time_check=getattr(qwen, "time_check", None), wall_seconds=round(time.time() - started, 1),
                   versions=dict(torch=torch.__version__, transformers=transformers.__version__, peft=peft.__version__,
                                 gpus=[torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]))
    (args.out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
