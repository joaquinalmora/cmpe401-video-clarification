"""Render a cue desk and evaluate a predeclared region through both public commands."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

from render import encode

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent / 'workflow_compare'
REGION = '410,270,90,44'
CASES = [
    ('channel-only', '081', False, 3, 3),
    ('transport-only', '018', True, 3, None),
    ('channel-and-transport', '081', True, 2, 2),
]


def cue_screen(channel, held):
    image = Image.new('RGB', (960, 540), '#15202b')
    draw = ImageDraw.Draw(image)

    def label(x, y, value, size, color):
        draw.text((x, y), value, fill=color, font=ImageFont.load_default(size=size))

    label(44, 38, 'Cue desk', 34, '#eff5f6')
    label(44, 96, 'Concert hall   /   Main mix', 19, '#a4b9c9')
    draw.rounded_rectangle((42, 157, 918, 370), radius=15, fill='#213242')
    label(75, 189, 'Return patch', 26, '#eff5f6')
    label(75, 272, 'Monitor channel', 21, '#c3d6df')
    draw.rectangle((410, 270, 499, 313), fill='#101c26')
    label(430, 277, channel, 21, '#ffffff')
    draw.rectangle((42, 402, 918, 495), fill='#87352d' if held else '#244c47')
    label(75, 431, 'Transport held' if held else 'Transport ready', 24, '#ffffff')
    return image.tobytes()


def measure(ref, candidate, dest, region):
    tool = 'compare_region.py' if region else 'compare.py'
    args = [sys.executable, '-B', str(TOOLS / tool), str(ref), str(candidate), '--out', str(dest)]
    if region:
        args.extend(['--region', REGION])
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL)
    result = json.loads((dest / 'result.json').read_text())
    return dict(status=result['status'], candidate_s=next((e['candidate_s'] for e in result['events']), None))


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    ref = output / 'reference.mp4'
    blank = cue_screen('', False)
    encode([('initial', 2), ('final', 3)], {'initial': blank, 'final': cue_screen('018', False)}, ref)
    cases = []
    for name, channel, held, onset, expected in CASES:
        folder = output / name
        folder.mkdir()
        candidate = folder / 'candidate.mp4'
        encode([('initial', onset), ('final', 3)], {'initial': blank, 'final': cue_screen(channel, held)}, candidate)
        full = measure(ref, candidate, folder / 'whole', False)
        region = measure(ref, candidate, folder / 'region', True)
        if expected is None:
            passed = region['status'] == 'no_change'
        else:
            passed = (region['status'] == 'difference' and region['candidate_s'] is not None
                      and abs(region['candidate_s'] - expected) <= 1)
        cases.append(dict(case=name, expected_candidate_s=expected, whole=full, region=region, passed=passed))
    files = [HERE / 'REGION_PROTOCOL.md', TOOLS / 'compare.py', TOOLS / 'compare_region.py']
    receipt = dict(sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
                   region=REGION, cases=cases, passed=sum(row['passed'] for row in cases), denominator=len(cases))
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    run(parser.parse_args().output.resolve())
