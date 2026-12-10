"""Time-R1 inside the interactive loop on the routing cohort (docs/timer1-loop-20261210.md).

media:   copy the 70 configured clips, hash-checked, into a folder for a private Kaggle dataset.
build:   write a private Kaggle kernel for the first results (70 whole clips) or for the crops; targets never enter.
replies: privileged; derive each intent's reply from its target and the shared first result, and its crop region.
score:   privileged; score the three Time-R1 rules against the Moment-DETR routing results.
"""
import argparse
import csv
import hashlib
import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from clarify_video.feedback_protocol import crop_plan, relation  # noqa: E402
from clarify_video.metrics import temporal_iou  # noqa: E402

ROUTING = ROOT / 'outputs/studio-routing-main-20261027'
COHORT = dict(sources=ROUTING / 'inputs/source-index.json', identities=ROUTING / 'inputs/identities.json',
              labels=ROOT / 'outputs/intent-newton-main-20261026/inputs/fit-supervision.json',
              routing=ROUTING / 'scoring/episode-policy.csv')
DATASET = 'cmpe401-timer1-loop-media'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=1, sort_keys=True) + '\n')


def sources(cohort):
    rows = json.loads(Path(cohort['sources']).read_text())
    return {r['vid']: r for r in (rows.values() if isinstance(rows, dict) else rows)}


def media(cohort, out):
    out.mkdir(parents=True, exist_ok=False)
    manifest = {}
    for vid, row in sources(cohort).items():
        if sha(row['media_path']) != row['media_sha256']:
            raise SystemExit(f'Media hash changed for {vid}')
        shutil.copyfile(row['media_path'], out / f'{vid}.mp4')
        manifest[vid] = row['media_sha256']
    return manifest


def build(stage, jobs, username, out, dataset=DATASET, slug='timer1-loop'):
    if any(set(job) != {'case', 'vid', 'query', 'region'} for job in jobs):
        raise SystemExit('Kernel jobs carry only case, clip, query and region')
    template = (HERE / 'loop_kernel_template.py').read_text()
    for name, value in [('JOBS', jobs), ('STAGE', stage), ('DATASET', dataset)]:
        line = f'{name} = None'
        if template.count(line) != 1:
            raise SystemExit(f'Template must contain one {line!r} line')
        template = template.replace(line, f'{name} = {value!r}', 1)
    out.mkdir(parents=True, exist_ok=False)
    (out / 'kernel.py').write_text(template)
    meta = dict(id=f'{username}/cmpe401-{slug}-{stage}', title=f'cmpe401-{slug}-{stage}', code_file='kernel.py',
                language='python', kernel_type='script', is_private=True, enable_gpu=True, enable_internet=True,
                dataset_sources=[f'{username}/{dataset}'], competition_sources=[], kernel_sources=[])
    write(out / 'kernel-metadata.json', meta)
    write(out / 'jobs.json', jobs)


def first_jobs(cohort):
    return [dict(case=vid, vid=vid, query=row['query'], region=[0.0, float(row['duration'])])
            for vid, row in sorted(sources(cohort).items())]


def replies(cohort, first):
    """Privileged: one reply and crop support per intent from its target and the source's shared first result."""
    identities = json.loads(Path(cohort['identities']).read_text())
    labels = json.loads(Path(cohort['labels']).read_text())
    out = {}
    for episode, identity in sorted(identities.items()):
        shown, duration = first[identity['vid']], identity['duration']
        if shown is None:
            out[episode] = dict(vid=identity['vid'], shown=None, reply=None, support=None)
            continue
        reply = relation(labels[episode]['target'], shown)
        plan = crop_plan(shown, reply, duration, math.ceil(duration / 2))
        out[episode] = dict(vid=identity['vid'], shown=shown, reply=reply, support=None if plan is None else plan['support'])
    return out


def crop_case(vid, support):
    return f'{vid}|{support[0]:g}-{support[1]:g}'


def crop_jobs(cohort, locked):
    rows, jobs = sources(cohort), {}
    for item in locked.values():
        if item['support'] is not None:
            case = crop_case(item['vid'], item['support'])
            jobs[case] = dict(case=case, vid=item['vid'], query=rows[item['vid']]['query'], region=item['support'])
    return [jobs[k] for k in sorted(jobs)]


def final(item, crop, rule):
    """The rule's final span for one intent: the compatible crop span, or the shared first result."""
    shown = item['shown']
    if shown is None or rule == 'first' or item['support'] is None or (rule == 'direction' and item['reply'] == 'overlap'):
        return shown
    span = crop.get(crop_case(item['vid'], item['support']))
    if span is None:
        return shown
    left, right = item['support']
    span = [max(left, span[0]), min(right, span[1])]
    return span if span[1] > span[0] and relation(span, shown) == item['reply'] else shown


def mcnemar(b, c):
    """Exact two-sided McNemar p-value from the discordant counts."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(0, min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def score(cohort, locked, crop, seed=401, resamples=10_000):
    labels = json.loads(Path(cohort['labels']).read_text())
    identities = json.loads(Path(cohort['identities']).read_text())
    episodes = sorted(locked)
    rules = {}
    for rule in ['first', 'direction', 'every']:
        spans = {e: final(locked[e], crop, rule) for e in episodes}
        ious = {e: 0.0 if spans[e] is None else temporal_iou(spans[e], labels[e]['target']) for e in episodes}
        rules[rule] = dict(spans=spans, iou=ious, hit={e: ious[e] >= .5 for e in episodes})
    with open(cohort['routing']) as stream:
        moment = {}
        for row in csv.DictReader(stream):
            moment.setdefault(row['policy'], {})[row['episode']] = row['hit'] == 'True'
    source_of = {e: identities[e]['source_video_id'] for e in episodes}
    groups = {}
    for e in episodes:
        groups.setdefault(source_of[e], []).append(e)
    order = sorted(groups)
    draws = np.random.default_rng(seed).integers(0, len(order), size=(resamples, len(order)))

    def compare(ours, theirs):
        diff = np.array([sum(ours[e] - theirs[e] for e in groups[s]) for s in order], dtype=float)
        totals = diff[draws].sum(axis=1)
        b = sum(ours[e] and not theirs[e] for e in episodes)
        c = sum(theirs[e] and not ours[e] for e in episodes)
        return dict(difference=int(diff.sum()), interval95=np.percentile(totals, [2.5, 97.5]).tolist(),
                    rescues=b, harms=c, mcnemar_exact_p=mcnemar(b, c))

    summary = {rule: dict(hits=sum(r['hit'].values()), mean_iou=float(np.mean(list(r['iou'].values()))),
                          median_span=float(np.median([s[1] - s[0] for s in r['spans'].values() if s is not None])))
               for rule, r in rules.items()}
    first_hit, direction_hit = rules['first']['hit'], rules['direction']['hit']
    result = dict(
        rules=summary, moment_detr={p: sum(v.values()) for p, v in moment.items()},
        primary=compare(rules['direction']['hit'], moment['filter']),
        beside_always_search=compare(rules['direction']['hit'], moment['always_search']),
        first_vs_original=compare(rules['first']['hit'], moment['original']),
        every_vs_always_search=compare(rules['every']['hit'], moment['always_search']),
        search_changed=dict(wrong_to_right=sum(direction_hit[e] and not first_hit[e] for e in episodes),
                            right_to_wrong=sum(first_hit[e] and not direction_hit[e] for e in episodes)),
        replies={str(r or 'missing'): sum(locked[e]['reply'] == r for e in episodes) for r in ['earlier', 'later', 'overlap', None]},
        missing_first=sum(locked[e]['shown'] is None for e in episodes) // 2, episodes=len(episodes), sources=len(order),
        bootstrap=dict(resamples=resamples, seed=seed, unit='source video'))
    return result, rules


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('stage', choices=['media', 'build-first', 'replies', 'build-crop', 'score'])
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--username')
    ap.add_argument('--first', type=Path, help='predictions.json from the first-result kernel')
    ap.add_argument('--replies', type=Path, help='replies.json from the replies stage')
    ap.add_argument('--crop', type=Path, help='predictions.json from the crop kernel')
    ap.add_argument('--cohort', type=Path, help='JSON overriding the cohort file paths')
    ap.add_argument('--dataset', default=DATASET, help='Kaggle dataset slug holding the clips')
    ap.add_argument('--slug', default='timer1-loop', help='kernel name stem')
    args = ap.parse_args()
    cohort = {**COHORT, **(json.loads(args.cohort.read_text()) if args.cohort else {})}
    if args.stage == 'media':
        manifest = media(cohort, args.out)
        write(args.out / 'dataset-metadata.json', dict(title=DATASET, id=f'{args.username}/{DATASET}', licenses=[dict(name='other')]))
        print(len(manifest), 'clips')
    elif args.stage == 'build-first':
        build('first', first_jobs(cohort), args.username, args.out, args.dataset, args.slug)
    elif args.stage == 'replies':
        first = json.loads(args.first.read_text())
        if first['stage'] != 'first':
            raise SystemExit('First-result predictions required')
        args.out.mkdir(parents=True, exist_ok=False)
        write(args.out / 'replies.json', dict(first_sha256=sha(args.first), episodes=replies(cohort, first['predictions'])))
        print(json.dumps(dict(replies_sha256=sha(args.out / 'replies.json'))))
    elif args.stage == 'build-crop':
        locked = json.loads(args.replies.read_text())['episodes']
        build('crop', crop_jobs(cohort, locked), args.username, args.out, args.dataset, args.slug)
    else:
        locked = json.loads(args.replies.read_text())
        crop = json.loads(args.crop.read_text())
        if crop['stage'] != 'crop':
            raise SystemExit('Crop predictions required')
        result, rules = score(cohort, locked['episodes'], crop['predictions'])
        result.update(replies_sha256=sha(args.replies), crop_sha256=sha(args.crop))
        args.out.mkdir(parents=True, exist_ok=False)
        write(args.out / 'result.json', result)
        write(args.out / 'episodes.json', {rule: {k: r[k] for k in ['spans', 'iou']} for rule, r in rules.items()})
        print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
