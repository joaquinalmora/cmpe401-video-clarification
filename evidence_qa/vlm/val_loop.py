"""Both localizers inside the loop on QVHighlights validation videos (docs/qvh-val-loop-20261210.md).

cohort: hash-ordered eligible validation sources, with query and intent pair chosen as in the routing study.
media:  download clips from the pinned mirror and pass the frozen trim/pad preparation until 70 are ready;
        writes the cohort files loop.py reads (sources, identities, labels) and a private Kaggle dataset folder.
moment: Moment-DETR through the unchanged studio request and routing rules; per-intent hits for every rule.
The Time-R1 side runs through loop.py with --cohort pointing at this study's files.
"""
import argparse
import csv
import hashlib
import json
import math
import shutil
import sys
import time
import urllib.request
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts'))
from clarify_video import studio_routing, studio_session  # noqa: E402
from clarify_video.feedback_protocol import relation  # noqa: E402
from clarify_video.metrics import temporal_iou  # noqa: E402

NAMESPACE = 'cmpe401-qvh-val-loop-v1'
ANNOTATIONS = ROOT / 'vendor/moment_detr/data/highlight_val_release.jsonl'
MIRROR, MIRROR_REV = 'ayushsdev/qvhighlights-videos', '085b603a6b9fdf3db7508398614307c24ba5600d'
CHECKPOINT = ROOT / 'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt'
COUNT = 70


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def key(kind, *values):
    return hashlib.sha256(json.dumps([NAMESPACE, kind, *values], sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=1, sort_keys=True) + '\n')


def windows(values, duration):
    result = set()
    for a, b in values:
        if not 0 <= a < b <= duration:
            raise ValueError('Invalid annotation interval')
        result.add((float(a), float(b)))
    return sorted(result)


def exposed_sources(sources, every):
    """Validation sources named in an earlier project file under data/ or reports/.

    A file that names every validation source is an inventory or exclusion list, not a use, and is skipped.
    """
    found = set()
    for folder in ['data', 'reports']:
        for path in (ROOT / folder).rglob('*'):
            if path.suffix not in {'.json', '.jsonl', '.md', '.csv'} or not path.is_file():
                continue
            text = path.read_text(errors='ignore')
            if all(s in text for s in every):
                continue
            found |= {s for s in sources if s in text}
    return found


def cohort():
    mirror = json.loads((ROOT / 'provenance/video_mirror.json').read_text())
    files = {Path(s['rfilename']).name[:-4]: s['rfilename'] for s in mirror['siblings'] if s['rfilename'].endswith('.mp4')}
    groups = {}
    every = {json.loads(line)['vid'].rsplit('_', 2)[0] for line in ANNOTATIONS.read_text().splitlines()}
    for line in ANNOTATIONS.read_text().splitlines():
        row = json.loads(line)
        if row['vid'] not in files or not 0 < row['duration'] <= 150:
            continue
        refs = windows(row['relevant_windows'], row['duration'])
        pairs = [(a, b) for i, a in enumerate(refs) for b in refs[i + 1:] if b[0] - a[1] >= 2.]
        if pairs:
            groups.setdefault(row['vid'].rsplit('_', 2)[0], []).append(dict(row, pairs=pairs))
    excluded = exposed_sources(set(groups), every)
    order = sorted((s for s in groups if s not in excluded), key=lambda s: (key('source-pool', s), s))
    rows = []
    for source in order:
        chosen = min(groups[source], key=lambda r: (key('query', source, r['vid'], r['qid']), r['vid'], r['qid']))
        pair = min(chosen['pairs'], key=lambda p: (key('pair', source, chosen['vid'], chosen['qid'], [list(p[0]), list(p[1])]), p))
        rows.append(dict(source_video_id=source, vid=chosen['vid'], qid=chosen['qid'], query=chosen['query'],
                         duration=chosen['duration'], mirror_path=files[chosen['vid']], pair=[list(p) for p in pair]))
    return dict(namespace=NAMESPACE, annotations_sha256=digest(ANNOTATIONS), excluded_sources=sorted(excluded),
                eligible_sources=len(order), rows=rows)


def media(plan, out):
    import prepare_studio_media as prep
    tools = prep.tool_info()
    (out / 'original').mkdir(parents=True, exist_ok=True)
    (out / 'media').mkdir(exist_ok=True)
    ready, skipped = [], []
    for row in plan['rows']:
        if len(ready) == COUNT:
            break
        vid = row['vid']
        original = out / 'original' / f'{vid}.mp4'
        target = out / 'media' / f'{vid}.mp4'
        try:
            url = f'https://huggingface.co/datasets/{MIRROR}/resolve/{MIRROR_REV}/{row["mirror_path"]}'
            with urllib.request.urlopen(url, timeout=60) as response, original.open('wb') as stream:
                shutil.copyfileobj(response, stream)
            metadata = prep.probe(original, tools)
            kind, summary = prep.classify(metadata, row['duration'])
            if kind == 'identity':
                shutil.copyfile(original, target)
            else:
                d = Fraction(str(row['duration']))
                frames = int(30 * d)
                filters = (f'fps=30:start_time=0,tpad=stop_mode=clone:stop_duration={float(d):.9f},'
                           f'trim=end_frame={frames},setpts=PTS-STARTPTS')
                command = [tools['ffmpeg']['path'], '-v', 'error', '-nostdin', '-threads', '1', '-filter_threads', '1',
                           '-filter_complex_threads', '1', '-protocol_whitelist', 'file,pipe', '-i', str(original),
                           '-map', '0:v:0', '-vf', filters, '-frames:v', str(frames), '-an', '-c:v', 'libx264',
                           '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-threads', '1',
                           '-movflags', '+faststart', '-n', str(target)]
                prep.run_tool(command, 120)
                prep.verify_output(prep.probe(target, tools), dict(duration=row['duration'], pre_summary=summary))
            tail = None
            if kind == 'padding':
                tail = [float(Fraction(summary['video_extent'])), float(row['duration'])]
            ready.append(dict(row, transform=kind, media_path=str(target), media_sha256=digest(target),
                              original_sha256=digest(original), synthetic_tail=tail))
        except Exception as error:  # protocol: a clip that fails download or preparation is skipped
            skipped.append(dict(vid=vid, reason=f'{type(error).__name__}: {error}'[:300]))
            target.unlink(missing_ok=True)
        print(len(ready), 'ready,', len(skipped), 'skipped', flush=True)
    if len(ready) < COUNT:
        raise SystemExit(f'Only {len(ready)} clips ready')
    sources = {r['vid']: dict(vid=r['vid'], query=r['query'], duration=r['duration'], media_path=r['media_path'],
                              media_sha256=r['media_sha256'], source_video_id=r['source_video_id'],
                              synthetic_tail=r['synthetic_tail'], transform=r['transform']) for r in ready}
    identities, labels = {}, {}
    for r in ready:
        for j, window in enumerate(r['pair']):
            episode = key('episode', r['source_video_id'], r['qid'], j)
            identities[episode] = dict(source_video_id=r['source_video_id'], vid=r['vid'], qid=r['qid'],
                                       query=r['query'], duration=r['duration'])
            labels[episode] = dict(source_video_id=r['source_video_id'], split='val', target=window)
    write(out / 'sources.json', sources)
    write(out / 'identities.json', identities)
    write(out / 'labels.json', labels)
    write(out / 'media-receipt.json', dict(ready=len(ready), skipped=skipped, tools=tools,
                                           transforms={k: sum(r['transform'] == k for r in ready) for k in ['identity', 'overhang', 'padding']}))
    dataset = out / 'kaggle-media'
    dataset.mkdir(exist_ok=True)
    for r in ready:
        shutil.copyfile(r['media_path'], dataset / f"{r['vid']}.mp4")
    return len(ready)


def request(source, operation, region, cache):
    return dict(backend='moment_detr', operation=operation, query=source['query'], duration=source['duration'],
                media_path=source['media_path'], video_sha256=source['media_sha256'], checkpoint_sha256=digest(CHECKPOINT),
                region=region, cache_directory=str(cache), fixture_scenario='normal', fixture_delay=0)


def moment(out):
    from clarify_video.studio_model import run_request
    sources = json.loads((out / 'sources.json').read_text())
    identities = json.loads((out / 'identities.json').read_text())
    labels = json.loads((out / 'labels.json').read_text())
    run = out / 'moment'
    cache = run / 'feature-cache'
    cache.mkdir(parents=True, exist_ok=True)
    initials, rows, failures = {}, [], []
    for vid, source in sorted(sources.items()):
        try:
            initials[vid] = run_request(request(source, 'initial', [0, source['duration']], cache),
                                        run / 'initial' / vid, time.time() + 600)['prediction']
        except Exception as error:  # protocol: a failed request scores zero
            failures.append(dict(vid=vid, stage='initial', reason=f'{type(error).__name__}: {error}'[:300]))
    for episode, identity in sorted(identities.items()):
        vid, target = identity['vid'], labels[episode]['target']
        initial = initials.get(vid)
        if initial is None:
            rows += [dict(episode=episode, policy=p, hit=False, iou=0.0, reply=None) for p in studio_routing.POLICIES]
            continue
        shown = [initial['candidates'][0]['start'], initial['candidates'][0]['end']]
        reply = relation(target, shown)
        plan = studio_routing.plan_episode(initial, reply)
        pending = [t for t in plan['policies'].values() if t['state']['status'] == 'pending_recovery']
        crop, crop_error = None, None
        if pending:
            region = pending[0]['state']['region']
            try:
                crop = run_request(request(sources[vid], 'recovery', region, cache),
                                   run / 'crop' / f'{episode[:16]}', time.time() + 600)['prediction']
            except Exception as error:
                crop_error = f'{type(error).__name__}: {error}'[:300]
                failures.append(dict(vid=vid, stage='crop', reason=crop_error))
        result = studio_routing.complete_episode(plan, crop, crop_error)
        for policy, trace in result['policies'].items():
            selected = studio_session.replay(trace)['selected']
            iou = 0.0 if selected is None else temporal_iou([selected['start'], selected['end']], target)
            rows.append(dict(episode=episode, policy=policy, hit=iou >= .5, iou=iou, reply=reply))
    with (out / 'moment-episode-policy.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['episode', 'policy', 'hit', 'iou', 'reply'])
        writer.writeheader()
        writer.writerows(rows)
    summary = {p: sum(r['hit'] for r in rows if r['policy'] == p) for p in studio_routing.POLICIES}
    write(out / 'moment-result.json', dict(hits=summary, failures=failures, episodes=len(identities),
                                           initial_calls=len(sources), crop_calls=sum(1 for r in rows if r['policy'] == 'always_search')))
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('stage', choices=['cohort', 'media', 'moment'])
    ap.add_argument('--out', type=Path, required=True)
    args = ap.parse_args()
    out = args.out.resolve()
    if not out.is_relative_to(ROOT / 'outputs'):
        raise SystemExit('Outputs stay under the project outputs folder')
    if args.stage == 'cohort':
        out.mkdir(parents=True, exist_ok=False)
        plan = cohort()
        write(out / 'cohort-plan.json', plan)
        print(json.dumps(dict(eligible=plan['eligible_sources'], excluded=len(plan['excluded_sources']))))
    elif args.stage == 'media':
        print(media(json.loads((out / 'cohort-plan.json').read_text()), out), 'clips ready')
    else:
        print(json.dumps(moment(out)))


if __name__ == '__main__':
    main()
