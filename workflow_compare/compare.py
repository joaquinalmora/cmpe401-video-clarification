"""Locate persistent visual changes between two short recordings of the same screen."""
import argparse
import base64
from dataclasses import dataclass
import hashlib
from html import escape
import json
from pathlib import Path
import re
import subprocess

import numpy as np

HERE = Path(__file__).resolve().parent
RATE = 2
WIDTH, HEIGHT = 144, 80
MATCH = 0.060
GAP = 0.24


@dataclass
class State:
    start: float
    end: float
    image: np.ndarray


def distance(a, b):
    # Measure the most changed 2% of the screen to retain small, localized changes.
    difference = np.abs(a - b).mean(axis=-1).ravel()
    k = max(1, int(0.02 * difference.size))
    return float(np.partition(difference, -k)[-k:].mean()) / 255


def decode(path):
    if not path.is_file() or path.stat().st_size > 48 * 1024**2:
        raise ValueError('Choose local MP4 files of at most 48 MiB each.')
    info = subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
        'format=format_name,duration:stream=codec_name,pix_fmt,width,height', '-of', 'json', str(path)])
    info = json.loads(info)
    duration = float(info['format']['duration'])
    if 'mp4' not in info['format']['format_name'].split(',') or not info['streams']:
        raise ValueError('Each input must contain an MP4 video stream.')
    if not 1 <= duration <= 120:
        raise ValueError('Choose recordings between 1 and 120 seconds.')
    raw = subprocess.check_output([
        'ffmpeg', '-nostdin', '-v', 'error', '-threads', '2', '-i', str(path), '-map', '0:v:0',
        '-filter_threads', '1', '-vf', f'fps={RATE},scale={WIDTH}:{HEIGHT}:flags=area',
        '-frames:v', str(120 * RATE), '-f', 'rawvideo', '-pix_fmt', 'rgb24', 'pipe:1'])
    frames = np.frombuffer(raw, np.uint8).reshape(-1, HEIGHT, WIDTH, 3).astype(np.int16)
    if len(frames) < RATE:
        raise ValueError('Each input must contain at least one second of video.')
    stream = info['streams'][0]
    meta = {'name': path.name, 'duration_s': round(duration, 3), 'size': [stream['width'], stream['height']],
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'codec': stream['codec_name'],
            'pixel_format': stream['pix_fmt']}
    return frames, meta


def stable_states(frames, duration):
    runs = []
    start = 0
    for i in range(1, len(frames) + 1):
        if i == len(frames) or distance(frames[start], frames[i]) > MATCH:
            end = min(i / RATE, duration)
            if end - start / RATE >= 1:
                runs.append(State(start / RATE, end, frames[start]))
            start = i
    # A short animation between two holds on the same screen is not another attempt.
    states = []
    for run in runs:
        if states and distance(states[-1].image, run.image) <= MATCH:
            states[-1].end = run.end
        else:
            states.append(run)
    return states


def align(left, right):
    n, m = len(left), len(right)
    costs = np.zeros((n + 1, m + 1))
    costs[:, 0] = np.arange(n + 1) * GAP
    costs[0, :] = np.arange(m + 1) * GAP
    moves = {}
    distances = {}
    for i, a in enumerate(left, 1):
        for j, b in enumerate(right, 1):
            d = distance(a.image, b.image)
            distances[i - 1, j - 1] = d
            # A substitution remains cheaper than two gaps. A single displaced matching
            # screen can still win through insertion/deletion and an exact visual match.
            sub = 0 if d <= MATCH else min(0.44, GAP + d / 3)
            cost, move = min((costs[i - 1, j - 1] + sub, 0),
                             (costs[i - 1, j] + GAP, 1),
                             (costs[i, j - 1] + GAP, 2))
            costs[i, j], moves[i, j] = cost, move
    path = []
    i, j = n, m
    while i or j:
        move = moves[i, j] if i and j else (1 if i else 2)
        if move == 0:
            i, j = i - 1, j - 1
            path.append((i, j, distances[i, j]))
        elif move == 1:
            i -= 1
            path.append((i, None, None))
        else:
            j -= 1
            path.append((None, j, None))
    return path[::-1]


def locate(left, right):
    events, anchors = [], []
    last_left = last_right = None
    previous_match = None
    for i, j, score in align(left, right):
        if score is not None and score <= MATCH:
            previous_match = (i, j)
        else:
            # For a gap, the opposite video points at its neighboring state boundary.
            a = left[i].start if i is not None else (left[last_left].end if last_left is not None else 0)
            b = right[j].start if j is not None else (right[last_right].end if last_right is not None else 0)
            kind = 'inserted' if i is None else 'omitted' if j is None else 'changed'
            events.append({'kind': kind, 'reference_s': a, 'candidate_s': b,
                           'reference_end_s': left[i].end if i is not None else a,
                           'candidate_end_s': right[j].end if j is not None else b,
                           'distance': round(score, 4) if score is not None else None})
            anchors.append(previous_match)
            previous_match = None
        if i is not None:
            last_left = i
        if j is not None:
            last_right = j
    # Clarify only when distinct candidate divergences follow the same matched screen.
    for k, current in enumerate(anchors):
        if current is None:
            continue
        grouped = [k]
        for l in range(k + 1, len(anchors)):
            other = anchors[l]
            if other is not None and distance(left[current[0]].image, left[other[0]].image) <= MATCH:
                grouped.append(l)
        if len(grouped) > 1:
            return events, grouped
    return events, []


def baseline(a, b):
    """Clock-aligned fraction of full-frame pixels differing by over 20 levels."""
    streak = 0
    for i, (x, y) in enumerate(zip(a, b)):
        changed = (np.abs(x - y).mean(axis=-1) > 20).mean()
        streak = streak + 1 if changed >= 0.02 else 0
        if streak == RATE:
            return {'status': 'difference', 'time_s': (i - RATE + 1) / RATE}
    return {'status': 'no_change', 'time_s': None}


def data_video(path, meta):
    if meta['codec'] == 'h264' and meta['pixel_format'] in ('yuv420p', 'yuvj420p'):
        content = path.read_bytes()
    else:
        content = subprocess.check_output([
            'ffmpeg', '-nostdin', '-v', 'error', '-threads', '2', '-i', str(path), '-map', '0:v:0',
            '-an', '-filter_threads', '1', '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2',
            '-c:v', 'libx264', '-threads', '2', '-pix_fmt', 'yuv420p', '-movflags',
            'frag_keyframe+empty_moov', '-f', 'mp4', 'pipe:1'])
    return 'data:video/mp4;base64,' + base64.b64encode(content).decode()


def make_report(out, result, paths):
    template = (HERE / 'viewer.html').read_text()
    labels = {'difference': 'Visible difference found', 'no_change': 'No persistent difference found',
              'clarification_required': 'Which attempt do you mean?'}
    evidence = ' '.join(f"Reference {e['reference_s']:.1f} s, candidate {e['candidate_s']:.1f} s."
                        for e in result['events'])
    replacements = {'__HEADLINE__': labels[result['status']], '__FALLBACK__': evidence,
                    '__DATA__': json.dumps(result).replace('<', r'\u003c')}
    for index, (path, meta) in enumerate(zip(paths, result['inputs']), 1):
        replacements[f'__VIDEO{index}__'] = data_video(path, meta)
        replacements[f'__NAME{index}__'] = escape(path.name)
    # Single-pass substitution: a user-controlled filename cannot become a template token.
    html = re.sub(r'__(?:DATA|VIDEO[12]|NAME[12]|HEADLINE|FALLBACK)__', lambda m: replacements[m.group()], template)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'report.html').write_text(html)
    (out / 'result.json').write_text(json.dumps(result, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--attempt', type=int, help='Choose one of the numbered clarification options.')
    args = parser.parse_args()
    paths = [args.reference.resolve(), args.candidate.resolve()]
    if any(p in (args.out.resolve() / 'report.html', args.out.resolve() / 'result.json') for p in paths):
        parser.error('Choose an output directory distinct from the inputs.')
    try:
        (a, ma), (b, mb) = [decode(path) for path in paths]
        left, right = stable_states(a, ma['duration_s']), stable_states(b, mb['duration_s'])
        if not left or not right:
            raise ValueError('Insufficient stable screen evidence: each input needs a one-second hold.')
        events, choices = locate(left, right)
        if args.attempt is not None and not 1 <= args.attempt <= len(choices):
            raise ValueError(f'No such clarification option ({len(choices)} available).')
        status = 'no_change'
        selected = None
        if events:
            status, selected = 'difference', 0
        if choices:
            if args.attempt is None:
                status, selected = 'clarification_required', None
            else:
                selected = choices[args.attempt - 1]
        result = {'status': status, 'selected_event': selected, 'events': events,
                  'clarification_options': choices, 'inputs': [ma, mb],
                  'states': [len(left), len(right)], 'baseline': baseline(a, b),
                  'parameters': {'fps': RATE, 'dimensions': [WIDTH, HEIGHT], 'minimum_hold_s': 1,
                                 'top_pixel_fraction': 0.02, 'match_threshold': MATCH, 'gap_cost': GAP}}
        make_report(args.out, result, paths)
        print(f'{status}: {args.out / "report.html"}')
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(2, f'Comparison failed: {error}\n')


if __name__ == '__main__':
    main()
