"""Build the private Kaggle kernel for the Time-R1 LoRA fine-tune (docs/nextgqa-timer1-lora-20261210.md).

Examples come from the November 21 grounding-head training set: the frozen prompt's question and choices, and a
target reply with the correct answer and the longest labeled evidence span. Order is a fixed hash.
"""
import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TRAIN = ROOT / 'outputs/grounding-20261121/train'
VIDEO_MAP = ROOT / 'outputs/grounding-test-20261121/inputs/map_vid_vidorID.json'
LETTERS = 'ABCDE'


def examples(train=TRAIN, video_map=VIDEO_MAP):
    questions = json.loads((train / 'questions.json').read_text())
    keys = {f"{k['video_id']}-{k['qid']}": k for k in json.loads((train / 'keys.json').read_text())}
    paths = json.loads(video_map.read_text())
    rows = []
    for vid, items in questions.items():
        for q in items:
            key = keys[f'{vid}-{q["qid"]}']
            span = max(key['evidence_s'], key=lambda s: (s[1] - s[0], -s[0]))
            order = hashlib.sha256(json.dumps(['cmpe401-lora-v1', vid, str(q['qid'])]).encode()).hexdigest()
            rows.append(dict(order=order, length=key['label_duration_s'], video_id=vid, qid=q['qid'], question=q['question'], choices=q['choices'],
                             path=paths[vid] + '.mp4', answer=LETTERS[key['answer_index']], span=list(span)))
    rows.sort(key=lambda r: r['order'])
    return [{k: v for k, v in r.items() if k not in ('order', 'length')} for r in rows], max(rows, key=lambda r: r['length'])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--username', required=True)
    ap.add_argument('--slug', required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--kernel-args', default='')
    ap.add_argument('--train', type=Path, default=TRAIN, help='folder with questions.json and keys.json')
    ap.add_argument('--video-map', type=Path, default=VIDEO_MAP)
    ap.add_argument('--smoke', action='store_true', help='20 examples: the first 19 and one from the longest video')
    args = ap.parse_args()
    rows, longest = examples(args.train, args.video_map)
    if args.smoke:
        longest = {k: v for k, v in longest.items() if k not in ('order', 'length')}
        rows = rows[:19] + [longest]
    manifest = sorted({(r['video_id'], r['path']) for r in rows})
    template = (HERE / 'lora_kernel_template.py').read_text()
    for name, value in [('EXTRACT_SOURCE', (HERE.parent / 'public' / 'extract_media.py').read_text()), ('EXAMPLES', rows),
                        ('MANIFEST', [dict(video_id=v, path=p) for v, p in manifest]),
                        ('DEFAULT_ARGS', args.kernel_args.split())]:
        line = f'{name} = None'
        if template.count(line) != 1:
            raise SystemExit(f'Template must contain one {line!r} line')
        template = template.replace(line, f'{name} = {value!r}', 1)
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / 'kernel.py').write_text(template)
    (args.out / 'manifest.json').write_text(json.dumps([dict(video_id=v, path=p) for v, p in manifest], indent=1) + '\n')
    meta = dict(id=f'{args.username}/cmpe401-{args.slug}', title=f'cmpe401-{args.slug}', code_file='kernel.py',
                language='python', kernel_type='script', is_private=True, enable_gpu=True, enable_internet=True,
                dataset_sources=[], competition_sources=[], kernel_sources=[])
    (args.out / 'kernel-metadata.json').write_text(json.dumps(meta, indent=2) + '\n')
    print(len(rows), 'examples,', len(manifest), 'videos')


if __name__ == '__main__':
    main()
