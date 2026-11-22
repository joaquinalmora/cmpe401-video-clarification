"""Grounding heads for docs/nextgqa-grounding-head-20261121.md: cv (grouped 5-fold selection), fit, predict.

Heads: full (frames, question, predicted answer, their cosines, time), text (question, answer, time) and
prior (time only). The answer is CLIP's zero-shot choice: the highest mean question+choice similarity.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import torch
from torch import nn

WIDTHS, DECAYS, EPOCHS, TAUS = [64, 128], [1e-4, 1e-3], [5, 10, 20, 40], [0.3, 0.5, 0.7]
HEADS = ("full", "text", "prior")


def merged(spans):
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def target(windows, spans):
    union = merged(spans)
    cover = np.array([sum(max(0, min(b, d) - max(a, c)) for c, d in union) for a, b in windows])
    y = (cover >= 0.5 * (windows[:, 1] - windows[:, 0])).astype(np.float32)
    if not y.any():
        y[cover.argmax()] = 1
    return y


def load(features, keys=None):
    labels = {(k["video_id"], k["qid"]): k for k in keys} if keys is not None else None
    samples = []
    for path in sorted(Path(features).glob("*.npz")):
        d = np.load(path)
        frames, windows = d["frames"], d["windows"]
        for i, qid in enumerate(d["qids"].tolist()):
            key = (path.stem, str(qid))
            if labels is not None and key not in labels:
                continue
            count = int(d["choice_count"][i])
            answer = int((frames @ d["answers"][i, :count].T).mean(0).argmax())
            sample = dict(case=f"{path.stem}-{qid}", video=path.stem, frames=frames, windows=windows,
                          question=d["question"][i], answer_vec=d["answers"][i, answer], answer=answer)
            if labels is not None:
                sample["spans"] = labels[key]["evidence_s"]
                sample["y"] = target(windows, sample["spans"])
            samples.append(sample)
    if labels is not None and len(samples) != len(labels):
        raise SystemExit(f"Features cover {len(samples)} of {len(labels)} labeled questions")
    return samples


def inputs(s, head):
    T = len(s["frames"])
    t = ((np.arange(T) + 0.5) / T)[:, None]
    log_t = np.full((T, 1), np.log(T))
    parts = [t, log_t]
    if head in ("full", "text"):
        parts = [np.tile(s["question"], (T, 1)), np.tile(s["answer_vec"], (T, 1))] + parts
    if head == "full":
        parts = [s["frames"], (s["frames"] @ s["question"])[:, None], (s["frames"] @ s["answer_vec"])[:, None]] + parts
    return np.concatenate(parts, axis=1).astype(np.float32)


class Head(nn.Module):
    def __init__(self, dim, width):
        super().__init__()
        self.project = nn.Linear(dim, width)
        self.conv = nn.Sequential(nn.ReLU(), nn.Conv1d(width, width, 5, padding=2), nn.ReLU(),
                                  nn.Conv1d(width, width, 5, padding=2), nn.ReLU())
        self.out = nn.Linear(width, 1)

    def forward(self, x):  # (B, T, D) -> (B, T)
        h = self.conv(self.project(x).transpose(1, 2)).transpose(1, 2)
        return self.out(h).squeeze(-1)


def batch(samples, head):
    xs = [torch.from_numpy(inputs(s, head)) for s in samples]
    T = max(len(x) for x in xs)
    x = torch.zeros(len(xs), T, xs[0].shape[1])
    mask = torch.zeros(len(xs), T)
    y = torch.zeros(len(xs), T)
    for i, (xi, s) in enumerate(zip(xs, samples)):
        x[i, :len(xi)], mask[i, :len(xi)] = xi, 1
        if "y" in s:
            y[i, :len(xi)] = torch.from_numpy(s["y"])
    return x, mask, y


def train(samples, head, width, decay, checkpoints):
    """Yield (epoch, model) at each requested epoch."""
    torch.manual_seed(401)
    rng = np.random.default_rng(401)
    model = Head(inputs(samples[0], head).shape[1], width)
    opt = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=decay)
    loss_fn = nn.BCEWithLogitsLoss(reduction="none")
    for epoch in range(1, max(checkpoints) + 1):
        model.train()
        order = rng.permutation(len(samples))
        for i in range(0, len(order), 32):
            x, mask, y = batch([samples[j] for j in order[i:i + 32]], head)
            loss = (loss_fn(model(x), y) * mask).sum() / mask.sum()
            opt.zero_grad()
            loss.backward()
            opt.step()
        if epoch in checkpoints:
            model.eval()
            yield epoch, model


@torch.no_grad()
def probabilities(model, samples, head):
    out = []
    for i in range(0, len(samples), 64):
        group = samples[i:i + 64]
        x, mask, _ = batch(group, head)
        p = torch.sigmoid(model(x)).numpy()
        out += [p[j, :len(s["frames"])] for j, s in enumerate(group)]
    return out


def decode(prob, windows, tau):
    peak = int(prob.argmax())
    lo = hi = peak
    while lo > 0 and prob[lo - 1] >= tau * prob[peak]:
        lo -= 1
    while hi + 1 < len(prob) and prob[hi + 1] >= tau * prob[peak]:
        hi += 1
    return [float(windows[lo][0]), float(windows[hi][1])]


def iou(span, refs):
    a, b = span
    return max(max(0.0, min(b, d) - max(a, c)) / (max(b, d) - min(a, c)) for c, d in refs)


def cv(args):
    samples = load(args.features, json.loads(args.keys.read_text()))
    videos = sorted({s["video"] for s in samples})
    order = np.random.default_rng(401).permutation(len(videos))
    folds = [sorted(videos[j] for j in order[f::5]) for f in range(5)]
    table = {}
    for width in args.widths:
        for decay in args.decays:
            for fold in folds:
                held = set(fold)
                fit = [s for s in samples if s["video"] not in held]
                test = [s for s in samples if s["video"] in held]
                for epoch, model in train(fit, args.head, width, decay, set(args.epochs)):
                    probs = probabilities(model, test, args.head)
                    for tau in args.taus:
                        key = f"{width}|{decay}|{epoch}|{tau}"
                        table.setdefault(key, []).extend(
                            iou(decode(p, s["windows"], tau), s["spans"]) for p, s in zip(probs, test))
    means = {k: float(np.mean(v)) for k, v in table.items()}
    width, decay, epoch, tau = max(means, key=means.get).split("|")
    best = dict(width=int(width), decay=float(decay), epochs=int(epoch), tau=float(tau),
                mean_iou=means[max(means, key=means.get)])
    report = dict(head=args.head, grid=dict(widths=args.widths, decays=args.decays, epochs=args.epochs, taus=args.taus),
                  questions=len(samples), videos=len(videos), folds=folds, mean_iou=means, best=best)
    args.output.write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(dict(head=args.head, **best)))


def fit(args):
    if args.output.exists():
        raise SystemExit(f"Refusing to overwrite {args.output}")
    chosen = json.loads(args.cv.read_text())
    head, best = chosen["head"], chosen["best"]
    samples = load(args.features, json.loads(args.keys.read_text()))
    for _, model in train(samples, head, best["width"], best["decay"], {best["epochs"]}):
        pass
    torch.save(dict(head=head, setting=best, dim=inputs(samples[0], head).shape[1], state=model.state_dict()),
               args.output)
    print(json.dumps(dict(head=head, questions=len(samples), **best)))


def predict(args):
    if args.output.exists():
        raise SystemExit(f"Refusing to overwrite {args.output}")
    saved = torch.load(args.model, weights_only=True)
    model = Head(saved["dim"], saved["setting"]["width"])
    model.load_state_dict(saved["state"])
    model.eval()
    samples = load(args.features)
    probs = probabilities(model, samples, saved["head"])
    out = {s["case"]: dict(answer_index=s["answer"], span=decode(p, s["windows"], saved["setting"]["tau"]))
           for p, s in zip(probs, samples)}
    args.output.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(dict(head=saved["head"], questions=len(out))))


def main():
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    c = sub.add_parser("cv")
    for name in ("features", "keys", "output"):
        c.add_argument(name, type=Path)
    c.add_argument("--head", choices=HEADS, required=True)
    c.add_argument("--widths", type=int, nargs="+", default=WIDTHS)
    c.add_argument("--decays", type=float, nargs="+", default=DECAYS)
    c.add_argument("--epochs", type=int, nargs="+", default=EPOCHS)
    c.add_argument("--taus", type=float, nargs="+", default=TAUS)
    f = sub.add_parser("fit")
    for name in ("features", "keys", "output"):
        f.add_argument(name, type=Path)
    f.add_argument("--cv", type=Path, required=True)
    p = sub.add_parser("predict")
    for name in ("features", "model", "output"):
        p.add_argument(name, type=Path)
    args = ap.parse_args()
    {"cv": cv, "fit": fit, "predict": predict}[args.command](args)


if __name__ == "__main__":
    main()
