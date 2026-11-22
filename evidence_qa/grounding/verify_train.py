"""Process E2E for train.py, written before it, on synthetic features with planted evidence. Failures to catch:
cross-validation folds that split a video, the full head failing to use a planted visual signal that the
prior-only head cannot see, a setting chosen outside the grid, nondeterministic fitting under one seed,
spans outside the video, answers that do not follow the zero-shot CLIP rule, and an overwritten output."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent


def unit(x):
    return x / np.linalg.norm(x, axis=-1, keepdims=True)


def synthetic(root, videos, rng):
    root.mkdir(parents=True)
    keys = []
    for v in range(videos):
        T = int(rng.integers(20, 50))
        frames = unit(rng.normal(size=(T, 512)))
        qs, answers, qids = [], [], []
        for qid in range(2):
            q = unit(rng.normal(size=512))
            choices = unit(rng.normal(size=(5, 512)))
            start = int(rng.integers(0, T - 5))
            frames[start:start + 5] = unit(frames[start:start + 5] + 2.5 * q + 2.5 * choices[3])
            qs.append(q)
            answers.append(choices)
            qids.append(str(qid))
            keys.append(dict(video_id=f"v{v}", qid=str(qid), answer_index=3, evidence_s=[[start, start + 5]]))
        np.savez(root / f"v{v}.npz", frames=frames.astype(np.float32),
                 windows=np.array([[t, t + 1] for t in range(T)], float), question=np.array(qs, np.float32),
                 answers=np.array(answers, np.float32), choice_count=np.array([5, 5]), qids=np.array(qids))
    return keys


def run(*args, ok=True):
    proc = subprocess.run([sys.executable, "-B", str(HERE / "train.py"), *map(str, args)], capture_output=True, text=True)
    assert (proc.returncode == 0) == ok, proc.stderr[-3000:]
    return proc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    out = ap.parse_args().out
    out.mkdir(parents=True, exist_ok=False)
    rng = np.random.default_rng(7)
    keys = synthetic(out / "train-features", 240, rng)
    (out / "train-keys.json").write_text(json.dumps(keys))
    held = synthetic(out / "held-features", 10, rng)
    (out / "held-keys.json").write_text(json.dumps(held))
    grid = ["--widths", "32", "--decays", "1e-4", "--epochs", "10", "40", "--taus", "0.3", "0.5"]

    cv = {}
    for head in ("full", "prior"):
        run("cv", out / "train-features", out / "train-keys.json", out / f"cv-{head}.json", "--head", head, *grid)
        cv[head] = json.loads((out / f"cv-{head}.json").read_text())
    folds = cv["full"]["folds"]
    assert sorted(v for f in folds for v in f) == sorted({k["video_id"] for k in keys}) and len(folds) == 5
    best = cv["full"]["best"]
    assert best["width"] == 32 and best["epochs"] in (10, 40) and best["tau"] in (0.3, 0.5)
    assert best["mean_iou"] > cv["prior"]["best"]["mean_iou"] + 0.15, (best, cv["prior"]["best"])

    for name in ("a", "b"):
        run("fit", out / "train-features", out / "train-keys.json", out / f"model-{name}.pt", "--cv", out / "cv-full.json")
    # torch.save embeds the file name in the archive, so compare the saved tensors rather than file bytes.
    import torch
    weights = lambda p: hashlib.sha256(b"".join(t.numpy().tobytes() for t in torch.load(p, weights_only=True)["state"].values())).hexdigest()
    assert weights(out / "model-a.pt") == weights(out / "model-b.pt")
    run("fit", out / "train-features", out / "train-keys.json", out / "model-a.pt", "--cv", out / "cv-full.json", ok=False)

    run("predict", out / "held-features", out / "model-a.pt", out / "held-predictions.json")
    predictions = json.loads((out / "held-predictions.json").read_text())
    assert set(predictions) == {f"{k['video_id']}-{k['qid']}" for k in held}
    ious = []
    for k in held:
        p = predictions[f"{k['video_id']}-{k['qid']}"]
        T = len(np.load(out / "held-features" / f"{k['video_id']}.npz")["windows"])
        a, b = p["span"]
        assert 0 <= a < b <= T and p["answer_index"] == 3, p
        c, d = k["evidence_s"][0]
        ious.append(max(0, min(b, d) - max(a, c)) / (max(b, d) - min(a, c)))
    assert np.mean(ious) > 0.4, ious
    result = dict(status="passed", full_cv_iou=best["mean_iou"], prior_cv_iou=cv["prior"]["best"]["mean_iou"],
                  held_iou=float(np.mean(ious)), checks=["grouped folds cover every video once",
                  "full head uses planted signal beyond prior", "setting chosen inside grid", "deterministic fit",
                  "overwrite refused", "spans inside video", "zero-shot answer rule"])
    (out / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
