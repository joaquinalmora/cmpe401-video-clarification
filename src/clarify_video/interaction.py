"""Fresh source-disjoint retrieval choices and descriptive policy comparisons."""
import functools
import hashlib
import http.server
import json
import math
import shutil
import subprocess
import time
from pathlib import Path

from .data import ROOT, SOURCE_REV, MIRROR, MIRROR_REV, choose_sample, source_video_id, digest, download, write_json
from .metrics import temporal_iou
from .review import MediaHandler

RUN_ID = 'fresh-retrieval-v1'
GAP = .08  # Fixed before this pilot; scores are not calibrated probabilities.


def select_fresh_rows(train, validation, prior_sources, count=6, seed=402):
    excluded = set(prior_sources) | {source_video_id(r['vid']) for r in validation} | {'RoripwjYFp8'}
    return [dict(r, source_video_id=source_video_id(r['vid']))
            for r in choose_sample(train, count, seed, excluded)]


def select_choices(candidates, limit=3):
    selected = []
    for c in candidates:
        if not all(math.isfinite(c[k]) for k in ['start', 'end', 'score']) or c['end'] <= c['start']:
            raise ValueError('Invalid model candidate')
        if any(temporal_iou([c['start'], c['end']], [s['start'], s['end']]) >= .7 for s in selected):
            continue
        selected.append(dict(c, id=chr(65 + len(selected))))
        if len(selected) == limit:
            break
    return selected


def policy_decisions(choices, threshold=GAP):
    if not choices:
        raise ValueError('A policy needs at least one model candidate')
    can_ask = len(choices) > 1
    small_gap = can_ask and choices[0]['score'] - choices[1]['score'] < threshold
    return {'direct': 'answer', 'always': 'ask' if can_ask else 'answer',
            'gap': 'ask' if small_gap else 'answer'}


def public_case(row):
    # Allowlist: ground-truth windows and policy decisions never reach the review page.
    return {k: row[k] for k in ['case_id', 'query', 'source_video_id', 'qid', 'vid', 'duration']} | {
        'choices': [{k: c[k] for k in ['id', 'start', 'end']} for c in row['choices']],
        'question': 'Which of these moments matches the event you are looking for?'}


def compare_answer(row, answer):
    choices = {c['id']: c for c in row['choices']}
    if answer not in set(choices) | {'neither', 'unsure'}:
        raise ValueError('Answer is not an offered choice')
    result = {}
    for name, action in row['decisions'].items():
        chosen = answer if action == 'ask' else row['choices'][0]['id']
        if chosen in choices:
            c = choices[chosen]
            iou = max(temporal_iou([c['start'], c['end']], ref) for ref in row['references'])
            result[name] = {'asked': action == 'ask', 'selection': chosen, 'outcome': 'answered',
                            'reference_iou': iou, 'reference_hit': iou >= .5}
        else:
            result[name] = {'asked': action == 'ask', 'selection': None,
                            'outcome': 'abstain' if chosen == 'neither' else 'unresolved',
                            'reference_iou': None, 'reference_hit': False if chosen == 'neither' else None}
    return result


def prepare_interaction():
    folder = ROOT / 'reports' / RUN_ID
    folder.mkdir(parents=True, exist_ok=True)
    manifest_path = folder / 'manifest.json'
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text())
        if manifest['run_id'] != RUN_ID or manifest['gap_threshold'] != GAP:
            raise ValueError('Saved run configuration differs')
    else:
        train = [json.loads(s) for s in (ROOT/'vendor/moment_detr/data/highlight_train_release.jsonl').read_text().splitlines()]
        val = [json.loads(s) for s in (ROOT/'vendor/moment_detr/data/highlight_val_release.jsonl').read_text().splitlines()]
        prior = set()
        for protocol in (ROOT/'protocols').glob('clarification-*.json'):
            prior.update(c['source_video_id'] for c in json.loads(protocol.read_text())['cases'])
        adaptation = json.loads((ROOT/'reports/cpu-adaptation-v1/manifest.json').read_text())
        for split in ['train', 'dev']:
            prior.update(c['source_video_id'] for c in adaptation[split])
        mirror = json.loads((ROOT/'provenance/video_mirror.json').read_text())
        files = {Path(x['rfilename']).name: x['rfilename'] for x in mirror['siblings']}
        rows = select_fresh_rows(train, val, prior)
        for i, r in enumerate(rows):
            r.update(case_id=f'F{i+1:02}', mirror_path=files.get(r['vid']+'.mp4'))
        manifest = {'run_id': RUN_ID, 'seed': 402, 'gap_threshold': GAP, 'nms_iou': .7,
                    'annotation_revision': SOURCE_REV, 'mirror_repo': MIRROR, 'mirror_revision': MIRROR_REV,
                    'excluded_prior_sources': sorted(prior), 'partition': 'official_train_pilot_development_only',
                    'selection': 'Six source groups selected before inference. All official-validation and prior adaptation/review sources excluded. No replacement for download or model failures. Reserve these six sources from future policy training.',
                    'model': 'Unchanged released CLIP-only Moment-DETR; frozen CLIP; CPU four threads.',
                    'queries': rows}
        write_json(manifest_path, manifest)  # Freeze selection before any downloads/predictions.
    result_path = folder/'predictions.json'
    if result_path.exists():
        report = json.loads(result_path.read_text())
        if report['manifest_sha256'] != digest(manifest_path):
            raise ValueError('Manifest changed after inference')
        return report
    from .inference import Localizer
    localizer = Localizer()
    rows, errors = [], []
    used = 0
    started = time.perf_counter()
    for selected in manifest['queries']:
        try:
            if not selected['mirror_path']:
                raise ValueError('Selected source absent from pinned mirror')
            video = ROOT/'data/videos'/f'{selected["vid"]}.mp4'
            used += download(f'https://huggingface.co/datasets/{MIRROR}/resolve/{MIRROR_REV}/{selected["mirror_path"]}', video, min(45_000_000, 270_000_000-used))
            pred = localizer.predict(video, selected['query'], selected['duration'])
            choices = select_choices(pred['candidates'])
            if not choices:
                raise ValueError('No valid retrieved choices')
            rows.append(dict(pred, case_id=selected['case_id'], qid=selected['qid'], vid=selected['vid'],
                             source_video_id=selected['source_video_id'], references=selected['relevant_windows'],
                             choices=choices, decisions=policy_decisions(choices)))
            print(f'{selected["case_id"]}: retrieved {len(choices)} distinct choices', flush=True)
        except Exception as exc:
            errors.append({'case_id': selected['case_id'], 'error': str(exc)})
            print(f'{selected["case_id"]}: failed ({type(exc).__name__})', flush=True)
        write_json(ROOT/'outputs'/RUN_ID/'progress.json', {'rows': rows, 'errors': errors})
    report = {'run_id': RUN_ID, 'manifest_sha256': digest(manifest_path), 'planned_count': len(manifest['queries']),
              'checkpoint_sha256': localizer.checkpoint_sha, 'gap_threshold': GAP,
              'bytes_selected_videos': used, 'download_and_inference_seconds': time.perf_counter()-started,
              'scope': 'Fresh to these review rounds, but official training videos potentially seen in original pretraining. Descriptive candidate-choice pilot, not independent test or randomized interaction experiment.',
              'rows': rows, 'errors': errors}
    write_json(result_path, report)
    return report


def build_interaction():
    report = prepare_interaction()
    if not report['rows']:
        raise ValueError('No usable rows; inspect saved failures')
    dest = ROOT/'outputs'/RUN_ID
    dest.mkdir(parents=True, exist_ok=True)
    for p in (ROOT/'web/interaction').iterdir():
        if p.is_file(): shutil.copy2(p, dest/p.name)
    shutil.copy2(ROOT/'web/style.css', dest/'base.css')
    cases = []
    for row in report['rows']:
        c = public_case(row)
        video = ROOT/'data/videos'/f'{row["vid"]}.mp4'
        c['media_url'] = f'media/{video.name}'
        link = dest/c['media_url']; link.parent.mkdir(exist_ok=True)
        if not link.exists(): link.symlink_to(Path('../../../data/videos')/video.name)
        for choice in c['choices']:
            # Midpoint is a quick preview. The full predicted interval is playable, never trimmed by hand.
            start, end = choice['start'], choice['end']
            choice['preview_start'] = max(start, (start+end)/2-4)
            choice['preview_end'] = min(end, choice['preview_start']+8)
            choice['thumbnail_url'] = f'thumbs/{c["case_id"]}-{choice["id"]}.jpg'
            output = dest/choice['thumbnail_url']; output.parent.mkdir(exist_ok=True)
            subprocess.run(['ffmpeg','-v','error','-ss',str((start+end)/2),'-i',str(video),'-frames:v','1','-vf','scale=480:-2','-q:v','4','-y',str(output)],check=True)
        cases.append(c)
    payload = {'schema_version': 1, 'run_id': RUN_ID, 'planned_count': report['planned_count'],
               'failed_count': len(report['errors']), 'cases': cases,
               'instructions_version': 1, 'scope': report['scope']}
    payload['revision'] = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    write_json(dest/'data.json', payload)
    return dest


def serve_interaction(port=4013):
    dest = ROOT/'outputs'/RUN_ID
    if not (dest/'data.json').exists(): raise ValueError('Run build-interaction first')
    with http.server.ThreadingHTTPServer(('127.0.0.1',port), functools.partial(MediaHandler,directory=str(dest))) as server:
        print(f'Fresh-video pilot: http://127.0.0.1:{port}',flush=True)
        server.serve_forever()


def analyze_interaction(path):
    answers = json.loads(Path(path).read_text())
    payload = json.loads((ROOT/'outputs'/RUN_ID/'data.json').read_text())
    report = json.loads((ROOT/'reports'/RUN_ID/'predictions.json').read_text())
    if answers.get('label_source') != 'human_manual_review' or answers.get('run_id') != RUN_ID or answers.get('revision') != payload['revision']:
        raise ValueError('Need a human export for this exact run revision; QA is not human data')
    if answers.get('schema_version') != 1 or answers.get('total_cases') != len(payload['cases']):
        raise ValueError('Export schema or case count does not match the run')
    if answers.get('completed_count') != sum('choice' in r for r in answers['records']):
        raise ValueError('Export completion count is inconsistent')
    by_id = {r['case_id']:r for r in report['rows']}
    seen, rows = set(), []
    for answer in answers['records']:
        ident = answer['case_id']
        if ident not in by_id or ident in seen: raise ValueError('Unknown or duplicate case')
        seen.add(ident)
        initial = answer['initial']
        if initial['target_clear'] not in ['yes','no','unsure'] or initial['top1'] not in ['yes','partial','no','unsure']:
            raise ValueError('Invalid first judgment')
        if 'choice' not in answer: continue
        comparisons = compare_answer(by_id[ident], answer['choice'])
        rows.append({'case_id':ident,'target_clear':initial['target_clear'], 'human_top1':initial['top1'],
                     'included':initial['target_clear']=='yes','policies':comparisons})
    included = [r for r in rows if r['included']]
    totals = {}
    for name in ['direct','always','gap']:
        outcomes = [r['policies'][name] for r in included]
        totals[name] = {'queries':len(outcomes),'questions':sum(r['asked'] for r in outcomes),
                        'reference_hits':sum(r['reference_hit'] is True for r in outcomes),
                        'unresolved':sum(r['reference_hit'] is None for r in outcomes),
                        'abstentions':sum(r['outcome']=='abstain' for r in outcomes)}
    result = {'run_id':RUN_ID,'answers_sha256':digest(path),'completed':len(rows),'clear_target_cases':len(included),
              'scope':'Descriptive offline policy replay using one answer collected after top-1 exposure. Not randomized treatment gains. Reference IoU is secondary to human validity; no oracle answer substitution.',
              'totals':totals,'rows':rows,'training_status':'Not started. Assess pilot validity and repairable errors before automated training-data generation.'}
    output = ROOT/'reports'/RUN_ID/f'human-comparison-{digest(path)[:12]}.json'
    write_json(output,result)
    return result
