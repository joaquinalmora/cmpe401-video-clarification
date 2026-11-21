"""Create separate evaluation clips from offline dispatch fixtures and retained UI screenshots."""
import argparse
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent / 'reports/studio-browser-fix-20261026'
SUCCESS = [('draft', 2), ('confirm', 2), ('saved', 3)]
ERROR = [('draft', 2), ('confirm', 2), ('failed', 3)]
SCRIPTS = {
    'pace': (SUCCESS, [('draft', 4), ('confirm', 3), ('saved', 3)]),
    'save-failure': (SUCCESS, [('draft', 3), ('confirm', 2), ('failed', 3)]),
    'same-failure': (ERROR, ERROR),
    'wrong-detail': (SUCCESS, [('draft', 2), ('confirm', 2), ('incorrect', 3)]),
    'browser-pace': ([('browser-initial', 3), ('browser-recovered', 3)],
                     [('browser-initial', 5), ('browser-recovered', 3)]),
}
TITLES = {'draft': 'Dispatch queue', 'confirm': 'Review shipment', 'saved': 'Shipment confirmed',
          'incorrect': 'Shipment confirmed', 'failed': 'Shipment on hold'}


def screen(state):
    err = state == 'failed'
    accent = '#9d3c2a' if err else '#1e695a'
    tint = '#f6dacf' if err else '#d9eae3'
    description = {'draft': 'Select the shipment to review its allocation.',
                   'confirm': 'Review the allocation before releasing this shipment.',
                   'saved': 'The allocation has been recorded.',
                   'incorrect': 'The allocation has been recorded.',
                   'failed': 'The carrier declined this allocation. Review and try again.'}[state]
    stage = {'draft':'Queue', 'confirm':'Review','saved':'Receipt','incorrect':'Receipt','failed':'Hold'}[state]
    fields = [('Destination', 'Pacific depot'), ('Quantity', '62 crates' if state == 'incorrect' else '26 crates'),
              ('Carrier', 'North Line'), ('Service', 'Regional freight')]
    rows = ''.join(f'<g transform="translate(268,{274+i*47})"><text class="key">{key}</text><text x="305">{value}</text><path d="M0 17h590" stroke="#e2e5dc"/></g>' for i,(key,value) in enumerate(fields))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540">
<style>text{{font-family:Arial,sans-serif;font-size:17px;fill:#203d39}}.key{{fill:#63756d}}.nav{{fill:#d9e8da;font-size:16px}}.small{{font-size:13px;letter-spacing:1px}}.title{{font-size:32px;font-weight:700}}</style>
<rect width="960" height="540" fill="#f5f5ed"/><rect width="202" height="540" fill="#193a33"/>
<text x="24" y="50" style="font-weight:bold;font-size:23px;fill:#f4f4d9">North Harbour</text>
<text x="25" y="76" style="fill:#aad0b9;font-size:14px">Freight operations</text>
<path d="M24 103h148" stroke="#54736a"/><text class="nav" x="25" y="145">Dispatch queue</text>
<text class="nav" x="25" y="189">Carriers</text><text class="nav" x="25" y="233">Manifests</text>
<rect x="202" width="758" height="63" fill="#fff"/><text x="247" y="39" class="key">Operations   /   Shipments   /   NH–204</text>
<text x="245" y="123" class="title">{TITLES[state]}</text>
<rect x="245" y="146" width="650" height="71" rx="5" fill="{tint}"/><rect x="245" y="146" width="5" height="71" fill="{accent}"/>
<text x="265" y="173" class="small" style="fill:{accent};font-weight:bold">{stage.upper()}   ·   NH–204</text>
<text x="265" y="199">{description}</text><rect x="245" y="235" width="650" height="201" rx="5" fill="#fff"/>{rows}
<rect x="245" y="458" width="195" height="46" rx="5" fill="{accent}"/><text x="265" y="487" style="fill:#fff">{ {'draft':'Open shipment','confirm':'Confirm shipment','saved':'Return to queue','incorrect':'Return to queue','failed':'Review shipment'}[state] }</text></svg>"""


def encode(sequence, images, dest):
    args = ['ffmpeg', '-nostdin', '-v', 'error', '-n', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
            '-s', '960x540', '-r', '10', '-i', '-', '-an', '-c:v', 'libx264', '-threads', '2',
            '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(dest)]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
        for state, seconds in sequence:
            for _ in range(seconds * 10):
                proc.stdin.write(images[state])
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError('ffmpeg could not encode ' + str(dest))


def render(directory):
    directory.mkdir(parents=True, exist_ok=False)
    pngs = {}
    for state in TITLES:
        target = directory / (state + '.png')
        subprocess.run(['rsvg-convert', '-o', str(target)], input=screen(state).encode(), check=True)
        pngs[state] = target
    for suffix in ['initial', 'recovered']:
        pngs['browser-'+suffix] = STUDIO / ('desktop-'+suffix+'.png')
    rgb = {}
    for state, png in pngs.items():
        rgb[state] = subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(png),'-vf',
            'scale=960:540:force_original_aspect_ratio=decrease,pad=960:540:(ow-iw)/2:(oh-ih)/2',
            '-frames:v','1','-threads','2','-f','rawvideo','-pix_fmt','rgb24','-'])
    for case, pair in SCRIPTS.items():
        out = directory / case
        out.mkdir()
        for name, sequence in zip(['reference','candidate'], pair):
            encode(sequence, rgb, out / (name + '.mp4'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    render(parser.parse_args().output)
