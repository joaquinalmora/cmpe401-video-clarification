"""Label-independent, two-pass retrieval over visible frames or timed captions."""

import json
import math
import re
import subprocess

import numpy as np


def bins(start, end, step):
    return [
        (round(start + i * step, 4), round(min(start + (i + 1) * step, end), 4))
        for i in range(math.ceil((end - start) / step))
    ]


def frame(path, time, size, center_crop=False):
    width, height = size
    scale = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}"
        if center_crop
        else f"scale={width}:{height}:flags=area"
    )
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-threads",
            "2",
            "-ss",
            f"{time:.5f}",
            "-i",
            str(path),
            "-map",
            "0:v:0",
            "-filter_threads",
            "1",
            "-vf",
            scale,
            "-frames:v",
            "1",
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "pipe:1",
        ]
    )
    if len(raw) != width * height * 3:
        raise ValueError(f"No decodable frame at {time:.3f} s.")
    return np.frombuffer(raw, np.uint8).reshape(height, width, 3)


def last_frame_s(path):
    """Start of the final video frame; audio can make the container run past it."""
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "packet=pts_time", "-of", "csv=p=0", str(path)],
        text=True,
    )
    return max(float(t) for t in out.split())


PALETTE = {
    "red": (255, 0, 0),
    "blue": (0, 0, 255),
    "green": (0, 165, 0),
    "yellow": (255, 255, 0),
    "orange": (255, 147, 0),
    "purple": (135, 0, 160),
    "pink": (255, 161, 192),
    "white": (255, 255, 255),
    "black": (0, 0, 0),
    "gray": (128, 128, 128),
    "brown": (134, 74, 36),
}


class Color:
    tolerance = 0.025

    def __init__(self, path, choices):
        self.path = path
        self.last_frame = last_frame_s(path)
        self.names = []
        for text in choices:
            found = (
                set(re.findall(r"[a-z]+", text.lower().replace("grey", "gray")))
                & PALETTE.keys()
            )
            if len(found) != 1:
                raise ValueError(
                    "Color mode requires one named palette color per choice."
                )
            self.names.append(found.pop())
        if len(set(self.names)) != len(choices):
            raise ValueError("Color mode requires distinct colors in the choices.")
        self.colors = np.asarray([PALETTE[k] for k in self.names], np.float32)

    def score(self, windows):
        rows = []
        for a, b in windows:
            image = frame(self.path, min((a + b) / 2, self.last_frame), (64, 36)).astype(np.float32)
            # Soft area of matching pixels rewards visible coverage and tolerates compression.
            d2 = ((image[:, :, None, :] - self.colors) ** 2).sum(axis=-1)
            rows.append(np.exp(-d2 / (2 * 65**2)).mean(axis=(0, 1)))
        return np.asarray(rows)

    def explain(self, answer, score):
        return f"The sampled frame has the strongest visible {self.names[answer]} coverage among the offered colors (soft area score {score:.3f})."


STOP = set(
    "a an the this that these those which what is are was were do does did has have he she it they with at for in of on to and or by as from after before video camera person shown most likely how why when who where then next".split()
)


def words(text):
    return {
        w.rstrip("s") if len(w) > 3 and not w.endswith("ss") else w
        for w in re.findall(r"[a-z0-9]+", text.lower())
        if w not in STOP
    }


def stamp(text):
    parts = text.replace(",", ".").split(":")
    return sum(float(n) * 60**i for i, n in enumerate(reversed(parts)))


def captions(path):
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text())
        rows = [(r["start_s"], r["end_s"], r["text"]) for r in data]
    else:
        rows = []
        for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8-sig").strip()):
            lines = block.splitlines()
            timing = next((i for i, line in enumerate(lines) if "-->" in line), None)
            if timing is None:
                continue
            a, b = lines[timing].split("-->")
            text = re.sub(r"<[^>]+>", "", " ".join(lines[timing + 1 :]))
            rows.append((stamp(a.strip()), stamp(b.strip().split()[0]), text))
    if not rows or any(
        not isinstance(t, str)
        or not t.strip()
        or not 0 <= a < b
        or not math.isfinite(b)
        for a, b, t in rows
    ):
        raise ValueError(
            "Supply timed captions with nonempty text and finite increasing timestamps."
        )
    return sorted(rows)


class Captions:
    tolerance = None

    def __init__(self, path, question, choices):
        self.rows = captions(path)
        self.question = words(question)
        self.answers = [words(text) for text in choices]

    def content(self, window):
        a, b = window
        return " ".join(t for x, y, t in self.rows if x < b and y > a)

    def score(self, windows):
        rows = []
        for win in windows:
            text = words(self.content(win))
            context = len(text & self.question) / max(1, len(self.question))
            # Context only breaks near-ties between windows with answer evidence.
            rows.append(
                [
                    len(text & ans) / max(1, len(ans)) * (0.7 + 0.3 * context)
                    for ans in self.answers
                ]
            )
        return np.asarray(rows)

    def fine_windows(self, a, b):
        return [(max(a, x), min(b, y)) for x, y, _ in self.rows if x < b and y > a]

    def explain_window(self, window, answer):
        text = self.content(window)
        support = sorted(words(text) & self.answers[answer])
        return (
            "Caption match on "
            + ", ".join(support)
            + ". The cue reads “"
            + " ".join(text.split()[:18])
            + "”."
        )


def rank(scorer, choices, windows):
    if not windows:
        raise ValueError("No evidence candidates within the search interval.")
    scores = scorer.score(windows)
    if scores.shape != (len(windows), len(choices)) or not np.isfinite(scores).all():
        raise ValueError("Invalid evidence scores.")
    row, col = map(int, np.unravel_index(scores.argmax(), scores.shape))
    peak = float(scores[row, col])
    return scores, row, col, peak


def prediction(scorer, choices, windows, mode):
    scores, row, answer, peak = rank(scorer, choices, windows)
    a, b = windows[row]
    if isinstance(scorer, Captions) and peak == 0:
        return {
            "answer_index": None,
            "answer": None,
            "evidence_s": None,
            "score": 0,
            "explanation": "No answer terms appear in the available caption evidence.",
            "windows_scored": len(windows),
        }, row
    if mode == "refined" and scorer.tolerance is not None:
        lo = hi = row
        eligible = (scores.argmax(axis=1) == answer) & (
            scores[:, answer] >= peak - scorer.tolerance
        )
        while lo > 0 and eligible[lo - 1]:
            lo -= 1
        while hi + 1 < len(windows) and eligible[hi + 1]:
            hi += 1
        a, b = windows[lo][0], windows[hi][1]
    reason = (
        scorer.explain_window(windows[row], answer)
        if isinstance(scorer, Captions)
        else scorer.explain(answer, peak)
    )
    return {
        "answer_index": answer,
        "answer": choices[answer],
        "evidence_s": [a, b],
        "score": round(peak, 6),
        "explanation": reason,
        "windows_scored": len(windows),
        "peak_window_s": list(windows[row]),
    }, row


def answer(scorer, choices, interval):
    start, end = interval
    coarse_windows = bins(start, end, 4)
    coarse, row = prediction(scorer, choices, coarse_windows, "coarse")
    a = max(start, coarse_windows[row][0] - 4)
    b = min(end, coarse_windows[row][1] + 4)
    fine = scorer.fine_windows(a, b) if isinstance(scorer, Captions) else bins(a, b, 1)
    if not fine:
        fine = bins(a, b, 1)
    refined, _ = prediction(scorer, choices, fine, "refined")
    return {"coarse": coarse, "refined": refined, "refinement_search_s": [a, b]}
