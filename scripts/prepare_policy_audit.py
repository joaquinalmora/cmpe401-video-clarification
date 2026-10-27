"""Create reference-exposed training contact sheets; never approve labels automatically.

Run from the repository with its Python environment. This uses completed collection
progress, so the first three training cases encountered per category can be checked
while the rest of the fixed batch runs. Selection is fixed in manifest order.
"""
import io
import json
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from clarify_video.data import ROOT, digest, write_json


def main():
    folder = ROOT / 'outputs/policy-oracle-v1'
    progress = json.loads((folder / 'collection-progress.json').read_text())
    font = ImageFont.load_default(size=16)
    selection = []
    for category in ['first_correct', 'repairable', 'unrepairable']:
        rows = [row for row in progress['rows']
                if row['split'] == 'train' and row['oracle']['category'] == category][:3]
        if len(rows) != 3:
            raise ValueError('Wait for three completed training cases per category')
        sheet = Image.new('RGB', (1080, 300 * len(rows)), 'white')
        draw = ImageDraw.Draw(sheet)
        for index, row in enumerate(rows):
            video = ROOT / 'data/videos' / (row['vid'] + '.mp4')
            if digest(video) != row['video_sha256']:
                raise ValueError('Video changed since inference')
            y = 300 * index
            title = f"qid {row['qid']} | {category} | {row['query']}"
            draw.text((8, y + 6), '\n'.join(textwrap.wrap(title, width=110)), fill='black', font=font)
            windows = [(f"{c['id']} IoU={iou:.3f}", c['start'], c['end'])
                       for c, iou in zip(row['choices'], row['oracle']['candidate_ious'])]
            windows += [('FIRST REFERENCE', *row['references'][0])]
            for column, (label, start, end) in enumerate(windows):
                timestamp = (start + end) / 2
                raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(timestamp), '-i', str(video),
                                      '-frames:v', '1', '-vf', 'scale=260:160:force_original_aspect_ratio=decrease',
                                      '-f', 'image2pipe', '-vcodec', 'png', '-'],
                                     check=True, capture_output=True).stdout
                frame = Image.open(io.BytesIO(raw)).convert('RGB')
                x = column * 270
                sheet.paste(frame, (x + 4, y + 88))
                draw.text((x + 4, y + 250), f'{label}\n{start:.1f}-{end:.1f}s; midpoint', fill='black', font=font)
            selection.append({'qid': row['qid'], 'category': category, 'query': row['query'],
                              'vid': row['vid'], 'source_video_id': row['source_video_id'],
                              'candidate_ious': row['oracle']['candidate_ious'], 'references': row['references']})
        sheet.save(folder / f'audit-{category}.png')
    write_json(folder / 'audit-selection.json', {
        'method': 'First three successful training rows per category in original manifest order; midpoint frames only, reference-exposed.',
        'selection': selection,
        'status': 'prepared_for_inspection; no automatic approval or semantic label verification'})
    print(json.dumps(selection, indent=2))


if __name__ == '__main__':
    main()
