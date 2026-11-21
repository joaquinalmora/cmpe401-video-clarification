"""Process checks on generated UI recordings. Only this producer sees state labels."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
START = [('workspace', 2), ('form', 2), ('success', 2)]
CASES = {
    'same': (START, START, 'no_change', []),
    'slower': (START, [('workspace', 4), ('form', 1), ('success', 3)], 'no_change', []),
    'difference': (START, [('workspace', 3), ('form', 2), ('error', 2)], 'difference', [(4, 5)]),
    'retry': ([('form', 2), ('success', 2), ('form', 2), ('success', 2)],
              [('form', 3), ('error', 2), ('form', 1), ('blocked', 3)],
              'clarification_required', [(2, 3), (6, 6)]),
    'alternate_layout': ([('workspace', 2), ('form', 2), ('success', 3)],
                         [('workspace', 1), ('form', 4), ('blocked', 2)], 'difference', [(4, 5)]),
    'extra_step': (START, [('workspace', 2), ('form', 2), ('review', 2), ('success', 2)],
                   'difference', [(4, 4)]),
}
STATES = {
    'workspace': ('My workspace', 'Project folders', '#c6d8f8'),
    'form': ('Export project', 'Review settings', '#e4ddf6'),
    'success': ('Export complete', 'Download ready', '#abdcca'),
    'error': ('Export failed', 'Try again', '#f2b9a5'),
    'blocked': ('Access denied', 'Request permission', '#f6d48c'),
    'review': ('Needs review', 'Confirm export', '#c2d9e2'),
}


def render(state, alternate):
    image = Image.new('RGB', (480, 270), '#edeae2' if alternate else '#edf1f0')
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 479, 41), fill='#222c35')
    def label(xy, text, size, color):
        draw.text(xy, text, font=ImageFont.load_default(size=size), fill=color)
    label((15, 11), 'FIELD OFFICE  /  project tools', 15, 'white')
    x = 26 if alternate else 96
    title, subtitle, color = STATES[state]
    draw.rounded_rectangle((x, 68, x + 286, 217), radius=12, fill='white')
    draw.rounded_rectangle((x + 12, 82, x + 274, 153), radius=8, fill=color)
    label((x + 24, 100), title, 24, '#152c39')
    label((x + 23, 177), subtitle, 18, '#324750')
    label((15, 241), 'Generated screen fixture', 13, '#47616b')
    return image.tobytes()


def save_video(path, timeline, alternate):
    cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt',
           'rgb24', '-s', '480x270', '-r', '2', '-i', 'pipe:', '-c:v', 'libx264', '-threads', '2',
           '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(path)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for state, seconds in timeline:
            frame = render(state, alternate)
            for _ in range(seconds * 2):
                proc.stdin.write(frame)
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError('fixture encoder failed')


def run(left, right, out, args=()):
    subprocess.run([sys.executable, '-B', str(HERE / 'compare.py'), str(left), str(right),
                    '--out', str(out), *args], check=True)
    return json.loads((out / 'result.json').read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    options = parser.parse_args()
    rows = {}
    for name, (a, b, status, times) in CASES.items():
        dest = options.out / name
        dest.mkdir(parents=True, exist_ok=True)
        left, right = dest / 'reference.mp4', dest / 'candidate.mp4'
        save_video(left, a, name == 'alternate_layout')
        save_video(right, b, name == 'alternate_layout')
        result = run(left, right, dest)
        assert result['status'] == status, (name, result)
        events = [(e['reference_s'], e['candidate_s']) for e in result['events']]
        assert events == times, (name, times, events)
        if name == 'retry':
            assert result['selected_event'] is None
            chosen = run(left, right, dest / 'answer', ['--attempt', '2'])
            assert chosen['status'] == 'difference' and chosen['selected_event'] == 1
            assert chosen['events'][1]['candidate_s'] == 6
        html = (dest / 'report.html').read_text()
        assert html.count('data:video/mp4;base64,') == 2
        rows[name] = {'expected_status': status, 'status': result['status'], 'evidence_times': events,
                      'baseline': result['baseline'], 'input_sha256': [
                          hashlib.sha256(p.read_bytes()).hexdigest() for p in (left, right)]}
    receipt = {'source': 'deterministically rendered UI recordings', 'cases': rows,
               'second_attempt_cli_verified': True}
    (options.out / 'verification.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print('Six generated scenarios passed.')


if __name__ == '__main__':
    main()
