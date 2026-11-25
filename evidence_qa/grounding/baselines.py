"""Non-learned methods for the grounding final (docs/nextgqa-grounding-head-20261121.md):
the current zero-shot CLIP method through its original activation pipeline (coarse span), the fixed middle
half of the video, and Moment-DETR with the question as query. Flash sources use features.py's converted copy.
The middle half and Moment-DETR take CLIP's zero-shot answer, as the learned heads do.
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))


def zero_shot_answer(data, i):
    count = int(data["choice_count"][i])
    return int((data["frames"] @ data["answers"][i, :count].T).mean(0).argmax())


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("questions", "clips", "features", "out"):
        ap.add_argument(name, type=Path)
    ap.add_argument("--available-until", required=True)
    ap.add_argument("--zero-shot-from", type=Path, help="reuse an earlier run_cohort output instead of running it again")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    questions = json.loads(args.questions.read_text())
    media, cohort = args.out / "media", args.out / "cohort"
    media.mkdir()
    (cohort / "requests").mkdir(parents=True)
    manifest = []
    for vid, qs in questions.items():
        converted = args.features / "converted" / f"{vid}.mp4"
        (media / f"{vid}.mp4").symlink_to((converted if converted.is_file() else args.clips / f"{vid}.mp4").resolve())
        for q in qs:
            case = f"{vid}-{q['qid']}"
            request = cohort / "requests" / f"{case}.json"
            request.write_text(json.dumps(dict(question=q["question"], choices=q["choices"])))
            manifest.append(dict(id=case, video_id=vid, request_sha256=hashlib.sha256(request.read_bytes()).hexdigest()))
    (cohort / "manifest.json").write_text(json.dumps(manifest, indent=1))
    zero_shot = args.zero_shot_from or args.out / "zero-shot"
    if not args.zero_shot_from:
        subprocess.run([sys.executable, "-B", str(HERE.parent / "public" / "run_cohort.py"), str(cohort), str(media),
                        str(zero_shot), "--available-until", args.available_until])

    import torch
    from clarify_video.inference import Localizer

    localizer = Localizer()
    torch.set_num_threads(2)
    predictions = {"zero_shot_clip": {}, "middle_half": {}, "moment_detr_question": {}}
    for vid, qs in questions.items():
        if not (args.features / f"{vid}.npz").is_file():
            continue  # missing for every method, as the protocol requires
        data = np.load(args.features / f"{vid}.npz")
        duration = float(data["windows"][-1, 1])
        qids = data["qids"].tolist()
        for q in qs:
            case = f"{vid}-{q['qid']}"
            answer = zero_shot_answer(data, qids.index(q["qid"]))
            result = zero_shot / case / "prediction.json"
            if result.is_file():
                coarse = json.loads(result.read_text())["coarse"]
                predictions["zero_shot_clip"][case] = dict(answer_index=coarse["answer_index"], span=coarse["evidence_s"])
            predictions["middle_half"][case] = dict(answer_index=answer, span=[duration / 4, 3 * duration / 4])
            try:
                top = localizer.predict(media / f"{vid}.mp4", q["question"])["candidates"][0]
            except ValueError:  # the released checkpoint refuses clips over 150 s; missing for Moment-DETR only
                continue
            predictions["moment_detr_question"][case] = dict(answer_index=answer, span=[top["start"], top["end"]])
    (args.out / "predictions.json").write_text(json.dumps(predictions, indent=1) + "\n")
    print(json.dumps({k: len(v) for k, v in predictions.items()}))


if __name__ == "__main__":
    main()
