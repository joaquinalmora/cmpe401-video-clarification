"""Verify the region CLI on generated receipts with independently controlled edits."""
import argparse
import base64
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REGION = '397,137,45,27'


class Videos(HTMLParser):
    def __init__(self):
        super().__init__()
        self.embedded = []
        self.outlines = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'video':
            self.embedded.append(base64.b64decode(attrs['src'].split(',', 1)[1]))
        if attrs.get('class') == 'region-outline':
            self.outlines += 1


def film(path, number, note=False, dimensions=(640, 360)):
    first = Image.new('RGB', dimensions, '#fffaf3')
    d = ImageDraw.Draw(first)
    d.text((40, 46), 'Dispatch receipt', fill='#202f3c', font=ImageFont.load_default(size=30))
    d.text((42, 145), 'Picked quantity', fill='#374a53', font=ImageFont.load_default(size=15))
    d.text((404, 144), '--', fill='#1c2436', font=ImageFont.load_default(size=14))
    saved = first.copy()
    d = ImageDraw.Draw(saved)
    d.rectangle((397, 137, 441, 163), fill='#fffaf3')
    d.text((404, 144), number, fill='#1c2436', font=ImageFont.load_default(size=14))
    if note:
        d.rectangle((30, 224, 280, 285), fill='#7baca8')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pixel_format', 'rgb24',
                    '-video_size', f'{dimensions[0]}x{dimensions[1]}', '-framerate', '2', '-i', 'pipe:',
                    '-c:v', 'libx264', '-threads', '2', '-crf', '14', '-pix_fmt', 'yuv420p', str(path)],
                   input=first.tobytes() * 4 + saved.tobytes() * 4, check=True)


def run(left, right, region, out, success=True):
    cmd = [sys.executable, '-B', str(HERE / 'compare_region.py'), str(left), str(right),
           '--out', str(out), '--region', region]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if success:
        assert proc.returncode == 0, proc.stderr
        return json.loads((out / 'result.json').read_text())
    assert proc.returncode == 2 and 'region' in proc.stderr.lower(), proc
    assert not (out / 'result.json').exists()
    return proc.stderr.strip().splitlines()[-1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    before, edited, outside, small = [out / f'{name}.mp4' for name in ('reference', 'field', 'outside', 'small')]
    film(before, '34')
    film(edited, '43')
    film(outside, '34', note=True)
    film(small, '34', dimensions=(620, 360))
    field = run(before, edited, REGION, out / 'field-change')
    assert field['status'] == 'difference' and field['selected_event'] == 0, field
    assert field['events'][0]['reference_s'] == field['events'][0]['candidate_s'] == 2.0
    assert {k:field['region'][k] for k in ('x','y','width','height')} == dict(x=397,y=137,width=45,height=27)
    page = Videos()
    page.feed((out / 'field-change' / 'report.html').read_text())
    assert page.embedded == [before.read_bytes(), edited.read_bytes()] and page.outlines == 2
    assert [record['size'] for record in field['inputs']] == [[640, 360], [640, 360]]
    ignore = run(before, outside, REGION, out / 'outside-change')
    assert ignore['status'] == 'no_change' and not ignore['events'], ignore
    errors = {r:run(before, edited, r, out / 'invalid', False) for r in
              ('wheel', '3,5,4', '2,2,0,4', '1,-1,3,4', '630,100,12,4')}
    errors['size_mismatch'] = run(before, small, REGION, out / 'invalid', False)
    control = out / 'full-screen'
    subprocess.run([sys.executable, '-B', str(HERE / 'compare.py'), str(before), str(edited),
                    '--out', str(control)], check=True)
    full = json.loads((control / 'result.json').read_text())
    receipt = {'source': 'generated receipt screen with a 34-to-43 edit',
               'field_change': field['status'], 'region': field['region'],
               'original_evidence_times_s': [field['events'][0][name] for name in ('reference_s', 'candidate_s')],
               'inputs_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in (before, edited, outside)},
               'outside_change': ignore['status'], 'whole_screen_on_field_change': full['status'],
               'original_videos_embedded_byte_for_byte': True, 'original_frame_outlines': page.outlines,
               'checks_rejected': errors,
               'whole_frame_method_sha256': hashlib.sha256((HERE / 'compare.py').read_bytes()).hexdigest()}
    (out / 'verification.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
