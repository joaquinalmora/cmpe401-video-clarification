"""Export one source of a finished NLQ harness run as an offline three-policy comparison page.

Reads only the harness workspace (never the cohort directory or its scorer input). Pools are rebuilt
with the study path's coordinator code from the locked per-source plan record. No inference runs,
and no quality is shown: target-free runs cannot measure it.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
from clarify_video import nlq_study  # noqa: E402
import run_nlq_harness as harness  # noqa: E402

LABELS = {'coarse2': ('Coarse-guided, two windows', 'Ranks windows by mean CLIP similarity to the query, then searches the top two.'),
          'uniform2': ('Uniform, two windows', 'Searches the first and last windows without looking at the video first.'),
          'exhaustive3': ('Exhaustive, three windows', 'Searches every window: the coverage reference, at the highest cost.')}
ASSETS = ['index.html', 'style.css', 'app.mjs']


def export(workspace, number, output):
    workspace, output = harness.owned(workspace), harness.owned(output)
    if output.exists():
        raise SystemExit('Fresh output required')
    ending = workspace / 'ending.json'
    if not ending.exists() or harness.read(ending)['status'] != 'complete':
        raise SystemExit('Only a finished, complete harness run can be exported')
    m = harness.read(workspace / 'manifest.json')
    source = harness.read(workspace / 'sources.json')[number]
    if source['media']['status'] != 'acquired':
        raise SystemExit('This source has no acquired media: %s' % source['media'])
    directory = workspace / source['directory']
    record = harness.read(directory / 'plan-record.json')
    if harness.sha(directory / 'plan-record.json') != next(r['sha256'] for r in harness.read(workspace / 'plan-records.json')
                                                            if r['source_id'] == source['source_id']):
        raise SystemExit('Plan record differs from its locked hash')
    prefix = harness.read(directory / 'prefix/result.json')
    video = Path(prefix['path']).read_bytes()
    if hashlib.sha256(video).hexdigest() != prefix['sha256'] or prefix['sha256'] != source['media']['video_sha256']:
        raise SystemExit('Prefix bytes differ from their bound identity')
    windows = {int(k): v for k, v in source['windows'].items()}
    logical = harness.costs(m, [source], {source['source_id']: record})['logical']
    row = next(r for r in m['rows'] if r['source_id'] == source['source_id'])
    policies = []
    for policy, (method, budget) in nlq_study.POLICIES.items():
        label, description = LABELS[policy]
        entry = dict(id=policy, label=label, description=description, windows=record[policy],
                     cost={k: round(v, 3) if isinstance(v, float) else v for k, v in logical[policy].items()})
        if record[policy] is None:
            entry.update(status=source['coarse']['status'], candidates=[], reason=source['coarse'].get('reason'))
        else:
            request = nlq_study._request(dict(source_id=row['source_id'], query=row['query']), m['checkpoint_sha256'],
                                         source['media'], method, budget, source['coarse'] if method == 'coarse' else None)
            pool = nlq_study._pool(request, windows)
            entry.update(status=pool['status'], candidates=pool.get('candidates', []), reason=pool.get('reason'))
        seconds = sum(nlq_study.WINDOWS[w][1] - nlq_study.WINDOWS[w][0] for w in record[policy] or [])
        entry['cost'].update(window_seconds=seconds, fine_frames=seconds // 2, coarse_frames=150 if policy == 'coarse2' else 0)
        policies.append(entry)
    stages = [dict(stage=name, status=r['status'], wallSeconds=round(r['wall_seconds'], 3), peakRssBytes=r['peak_tree_rss_bytes'])
              for name, r in source['stages'].items()]
    payload = dict(schemaVersion=1, evidenceMode='real_models_generated_video' if m['mode'] == 'live' else 'synthetic_fixture',
                   sourceId=source['source_id'], query=row['query'], duration=300, windowsGeometry=nlq_study.WINDOWS,
                   relevance=source['coarse'].get('relevance'), policies=policies, stages=stages,
                   prefix=dict(width=prefix['width'], height=prefix['height'], frames=prefix['frames']),
                   videoSha256=prefix['sha256'], videoBase64=base64.b64encode(video).decode())
    assets = {name: (ROOT / 'web/policy-comparison' / name).read_text() for name in ASSETS}
    base_css = (ROOT / 'web/long-video/style.css').read_text()
    data = json.dumps(payload, ensure_ascii=True, allow_nan=False, sort_keys=True)
    data = data.replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    page = assets['index.html']
    for marker in ['__VIEW_CSS__', '__VIEW_JS__', '__RUN_DATA__']:
        if page.count(marker) != 1:
            raise SystemExit('Exactly one template marker required: ' + marker)
    page = page.replace('__VIEW_CSS__', base_css + '\n' + assets['style.css']).replace('__VIEW_JS__', assets['app.mjs'])
    page = page.replace('__RUN_DATA__', data)
    output.mkdir(parents=True)
    with (output / 'index.html').open('x') as stream:
        stream.write(page)
    receipt = dict(status='exported', scope='Offline three-policy comparison; no new inference; quality unmeasured',
                   evidence_mode=payload['evidenceMode'], workspace=str(workspace), source_id=source['source_id'],
                   plan_record_sha256=harness.sha(directory / 'plan-record.json'), video_sha256=prefix['sha256'],
                   html_sha256=harness.sha(output / 'index.html'), new_model_calls=0,
                   source_sha256={str(p.relative_to(ROOT)): harness.sha(p) for p in
                                  [Path(__file__).resolve(), ROOT / 'web/long-video/style.css',
                                   *[ROOT / 'web/policy-comparison' / n for n in ASSETS]]})
    harness.write(output / 'receipt.json', receipt)
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True)
    parser.add_argument('--source-number', type=int, required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    result = export(args.workspace, args.source_number, args.output)
    print(json.dumps(dict(status=result['status'], output=str(args.output), new_model_calls=0)))
