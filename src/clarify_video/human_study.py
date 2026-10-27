"""Fresh between-query human comparison; reference-free public review payload."""
import argparse
import functools
import hashlib
import http.server
import json
import math
import random
import shutil
import subprocess
from collections import Counter
from datetime import datetime
from pathlib import Path

from .data import ROOT, MIRROR, MIRROR_REV, choose_sample, source_video_id, digest, write_json
from .interaction import select_choices
from .policy import apply_policy, download_budgeted
from .review import MediaHandler

NAME = 'human-comparison-v3'
CONFIG = dict(network_payload_cap=450_000_000, per_clip_cap=45_000_000,
              active_seconds_cap=900, min_free_disk_bytes=5_000_000_000)


def read(path):
    return json.loads(Path(path).read_text())


def select_study(train, validation, prior, seed=405):
    excluded = set(prior) | {source_video_id(r['vid']) for r in validation} | {'RoripwjYFp8'}
    selected = choose_sample(train, 21, seed, excluded)
    rng = random.Random(406)
    arms = []
    for _ in range(6):
        block = ['direct', 'gap', 'learned']; rng.shuffle(block); arms.extend(block)
    rows = []
    for index, row in enumerate(selected):
        practice = index < 3
        rows.append(dict(row, source_video_id=source_video_id(row['vid']), role='practice' if practice else 'study',
                         case_id=f'P{index+1:02}' if practice else f'S{index-2:02}',
                         condition=('practice_answer' if index == 0 else 'practice_choice') if practice else arms[index-3]))
    return rows


def preview_windows(start, end):
    if not all(math.isfinite(x) for x in [start, end]) or not 0 <= start < end:
        raise ValueError('Invalid candidate interval')
    width = min(4., end-start)
    windows = [[start, start+width], [(start+end-width)/2, (start+end+width)/2], [end-width, end]]
    unique = []
    for window in windows:
        if not any(abs(window[0]-v[0]) < .001 for v in unique):
            unique.append(window)
    return unique


def public_case(row):
    offered = row['choices'] if row['action'] == 'ask' else row['choices'][:1]
    return {key: row[key] for key in ['case_id', 'role', 'action', 'query', 'duration']} | {
        'media_url': f'media/{row["case_id"]}.mp4',
        'choices': [{'id': c['id'], 'start': c['start'], 'end': c['end'],
                     'previews': preview_windows(c['start'], c['end']),
                     'thumbnails': [f'thumbs/{row["case_id"]}-{c["id"]}-{i}.jpg'
                                    for i, _ in enumerate(preview_windows(c['start'], c['end']))]}
                    for c in offered]}


def _date(value):
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if result.tzinfo is None:
            raise ValueError('Timestamp needs timezone')
        return result
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError('Invalid timestamp') from exc


def validate_export(answers, payload, allow_qa=False):
    for key in ['schema_version', 'run_id', 'revision']:
        if answers.get(key) != payload[key]:
            raise ValueError('Export protocol mismatch: ' + key)
    permitted = ['human_manual_review'] + (['qa_synthetic'] if allow_qa else [])
    if answers.get('label_source') not in permitted:
        raise ValueError('Need actual human answers; QA must be explicitly validated as synthetic')
    if answers.get('total_cases') != len(payload['cases']) or not isinstance(answers.get('records'), list):
        raise ValueError('Export count/schema mismatch')
    records = answers['records']; seen = set(); complete = []
    for index, record in enumerate(records):
        if index >= len(payload['cases']):
            raise ValueError('Too many records')
        case = payload['cases'][index]
        if record.get('case_id') != case['case_id'] or record['case_id'] in seen:
            raise ValueError('Unknown, duplicate or skipped case')
        seen.add(record['case_id'])
        if any(record.get(k) != case[k] for k in ['role', 'action']):
            raise ValueError('Role/action differs from assigned case')
        active = record.get('active_ms'); resumes = record.get('resume_count')
        if isinstance(active, bool) or not isinstance(active, (int, float)) or not math.isfinite(active) or active < 0:
            raise ValueError('Invalid active time')
        if isinstance(resumes, bool) or not isinstance(resumes, int) or resumes < 0:
            raise ValueError('Invalid resume count')
        started = _date(record.get('started_at'))
        if record.get('status') == 'completed':
            end = _date(record.get('completed_at'))
            if end < started or active > (end-started).total_seconds()*1000+2000:
                raise ValueError('Inconsistent timestamps/active time')
            if record.get('choice') not in [c['id'] for c in case['choices']] + ['neither', 'unsure']:
                raise ValueError('Choice was not offered')
            if record.get('clarity') not in ['clear', 'unclear', 'unsure']:
                raise ValueError('Invalid clarity judgment')
            complete.append(record)
        elif record.get('status') != 'started' or index != len(records)-1 or any(k in record for k in ['completed_at', 'choice', 'clarity']):
            raise ValueError('Only the last record may be incomplete')
        if index and _date(record['started_at']) < _date(records[index-1]['completed_at']):
            raise ValueError('Cases overlap in time')
    if answers.get('completed_count') != len(complete):
        raise ValueError('Incorrect completed count')
    return {'label_source': answers['label_source'], 'completed_study': sum(r['role']=='study' for r in complete),
            'completed_practice': sum(r['role']=='practice' for r in complete), 'partial_records': len(records)-len(complete),
            'status': 'validated', 'human_benefit_claim': False}


def prepare():
    folder = ROOT/'reports'/NAME; manifest_path = folder/'manifest.json'
    if manifest_path.exists():
        value = read(manifest_path)
        for name, sha in value['dependencies'].items():
            if digest(ROOT/name) != sha:
                raise ValueError('Preparation dependency changed: ' + name)
        return value
    previous = read(ROOT/'reports/policy-followup-v2/manifest.json')
    prior = set(previous['excluded_sources'])
    prior.update(r['source_video_id'] for stage in ['dev', 'evaluation'] for r in previous[stage])
    for protocol in (ROOT/'protocols').glob('clarification-*.json'):
        prior.update(r['source_video_id'] for r in read(protocol)['cases'])
    annotation = ROOT/'vendor/moment_detr/data'
    train = list(map(json.loads, (annotation/'highlight_train_release.jsonl').read_text().splitlines()))
    validation = list(map(json.loads, (annotation/'highlight_val_release.jsonl').read_text().splitlines()))
    selected = select_study(train, validation, prior)
    mirror = {Path(x['rfilename']).name:x['rfilename'] for x in read(ROOT/'provenance/video_mirror.json')['siblings']}
    for row in selected:
        row['mirror_path'] = mirror.get(row['vid']+'.mp4')
    model_path = ROOT/'outputs/policy-followup-v2/policy.json'
    freeze = read(ROOT/'reports/policy-followup-v2/freeze-record.json')
    if digest(model_path) != freeze['policy_sha256']:
        raise ValueError('Saved learned policy differs from frozen evaluation')
    deps = ['docs/human-comparison-v3.md', 'reports/policy-followup-v2/manifest.json',
            'reports/policy-followup-v2/freeze-record.json', 'outputs/policy-followup-v2/policy.json',
            'vendor/moment_detr/data/highlight_train_release.jsonl',
            'vendor/moment_detr/data/highlight_val_release.jsonl','provenance/video_mirror.json']
    manifest = {'run_id': NAME, 'config': CONFIG, 'selection_seed':405, 'assignment_seed':406,
                'excluded_sources': sorted(prior | {source_video_id(r['vid']) for r in validation}),
                'cases':selected, 'dependencies':{p:digest(ROOT/p) for p in deps},
                'model_sha256':digest(model_path), 'checkpoint_sha256':read(model_path)['localizer_checkpoint_sha256'],
                'scope':'Randomized between-query single-participant feasibility pilot; actual answers not collected yet.'}
    write_json(manifest_path,manifest)
    return manifest


def collect_cases():
    from .durable_collection import collect
    from .inference import Localizer
    manifest = prepare(); model = read(ROOT/'outputs/policy-followup-v2/policy.json')
    holder = []
    def process(row, ledger, persist):
        if not holder:
            holder.append(Localizer())
        localizer = holder[0]
        if localizer.checkpoint_sha != manifest['checkpoint_sha256']:
            raise ValueError('Localizer differs from frozen baseline')
        if not row['mirror_path']:
            raise ValueError('Video absent from pinned mirror')
        video = ROOT/'data/videos'/(row['vid']+'.mp4')
        size = download_budgeted(f'https://huggingface.co/datasets/{MIRROR}/resolve/{MIRROR_REV}/{row["mirror_path"]}',
                                video, CONFIG['per_clip_cap'], CONFIG['network_payload_cap'], ledger, persist)
        prediction = localizer.predict(video,row['query'],row['duration'])
        choices = select_choices(prediction['candidates'])
        decision = apply_policy(model,prediction)
        arm = row['condition']
        ask = len(choices)>1 and (arm=='practice_choice' or (arm=='gap' and choices[0]['score']-choices[1]['score']<.08)
                                  or (arm=='learned' and decision['ask']))
        value = dict(prediction, **{k:row[k] for k in ['qid','vid','source_video_id','case_id','role','condition']},
                     choices=choices, references=row['relevant_windows'], action='ask' if ask else 'answer',
                     media_bytes=size, probability=decision['probability'])
        print(row['case_id'] + ': prepared',flush=True)
        return value
    folder=ROOT/'reports'/NAME; out=ROOT/'outputs'/NAME
    identity={'manifest_sha256':digest(folder/'manifest.json'),
              'collector_sha256':digest(ROOT/'src/clarify_video/durable_collection.py'),
              'study_code_sha256':digest(ROOT/'src/clarify_video/human_study.py')}
    return collect(manifest['cases'],identity,out/'collection-state.json',folder/'collection.json',CONFIG,process)


def audit_collection(manifest, result):
    selected={r['qid']:r for r in manifest['cases']}; seen=set()
    for row in result['rows']:
        if row['qid'] not in selected or row['qid'] in seen:
            raise ValueError('Unexpected or repeated collected query')
        seen.add(row['qid']); source=selected[row['qid']]
        for key in ['query','duration','vid','source_video_id','case_id','role','condition']:
            if row[key]!=source[key]:raise ValueError('Collection identity mismatch')
        if row['references']!=source['relevant_windows'] or row['choices']!=select_choices(row['candidates']):
            raise ValueError('Candidates or original annotations changed')
        video=ROOT/'data/videos'/(row['vid']+'.mp4')
        if digest(video)!=row['video_sha256'] or video.stat().st_size!=row['media_bytes']:
            raise ValueError('Media changed since retrieval')
        if row['checkpoint_sha256']!=manifest['checkpoint_sha256']:
            raise ValueError('Mixed localizer checkpoints')
    accounted=[r['qid'] for field in ['rows','failures','unattempted'] for r in result[field]]
    if len(accounted)!=len(set(accounted)) or set(accounted)!=set(selected):
        raise ValueError('Collection does not account for every planned query')
    counts=Counter(r['condition'] for r in result['rows'] if r['role']=='study')
    if sum(r['role']=='practice' for r in result['rows'])!=3 or any(counts[c]<4 for c in ['direct','gap','learned']):
        raise ValueError('Preparation support gate failed; preserve fixed sample without replacement')
    return {'completed':len(result['rows']),'failures':len(result['failures']),'unattempted':len(result['unattempted']),
            'media_hashes_verified':len(result['rows']),'study_condition_counts':dict(counts)}


def build():
    manifest=prepare(); folder=ROOT/'reports'/NAME; result=read(folder/'collection.json')
    audit=audit_collection(manifest,result)
    dest=ROOT/'outputs'/NAME/'site';dest.mkdir(parents=True,exist_ok=True)
    (dest/'media').mkdir(exist_ok=True);(dest/'thumbs').mkdir(exist_ok=True)
    for source in (ROOT/'web/study').iterdir():
        if source.is_file():shutil.copy2(source,dest/source.name)
    rows={r['qid']:r for r in result['rows']}; cases=[]
    for selected in manifest['cases']:
        if selected['qid'] not in rows:continue
        row=rows[selected['qid']];case=public_case(row);video=(ROOT/'data/videos'/(row['vid']+'.mp4')).resolve()
        link=dest/case['media_url']
        if not link.exists():link.symlink_to(video)
        for c in case['choices']:
            for window,thumb in zip(c['previews'],c['thumbnails']):
                path=dest/thumb
                if not path.exists():
                    subprocess.run(['ffmpeg','-v','error','-ss',str(sum(window)/2),'-i',str(video),
                                    '-frames:v','1','-vf','scale=480:-2','-q:v','4','-y',str(path)],check=True)
        cases.append(case)
    payload={'schema_version':1,'run_id':NAME,'cases':cases,'planned_cases':21,
             'unavailable_cases':len(result['failures'])+len(result['unattempted']),
             'instructions_version':1,'asset_hashes':{p.name:digest(p) for p in (ROOT/'web/study').iterdir() if p.is_file()}}
    payload['revision']=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
    write_json(dest/'data.json',payload)
    write_json(folder/'preparation.json',{'status':'built_pending_browser_qa','manifest_sha256':digest(folder/'manifest.json'),
        'collection_sha256':digest(folder/'collection.json'),'public_payload_sha256':digest(dest/'data.json'),
        'revision':payload['revision'],'audit':audit,'human_answers_collected':False,
        'privacy':'Public allowlist omits references, scores, source IDs, condition names, and unoffered choices.'})
    return dest


def serve(port=4014, qa_fixture=False):
    dest=ROOT/'outputs'/NAME/('qa-site' if qa_fixture else 'site')
    if not (dest/'data.json').exists():raise ValueError('Build the review first')
    class Handler(MediaHandler):
        def list_directory(self,path):
            self.send_error(403,'Directory listing disabled')
    with http.server.ThreadingHTTPServer(('127.0.0.1',port),functools.partial(Handler,directory=str(dest))) as server:
        print(f'Review available at http://127.0.0.1:{port}',flush=True)
        server.serve_forever()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['prepare','collect','build','serve','validate'])
    parser.add_argument('--port',type=int,default=4014)
    parser.add_argument('--answers',type=Path)
    parser.add_argument('--qa',action='store_true')
    parser.add_argument('--qa-fixture',action='store_true')
    args=parser.parse_args()
    if args.stage=='prepare':prepare();print('Fixed 3 practice and 18 study source groups; no outcomes used for selection.')
    elif args.stage=='collect':
        result=collect_cases();print(json.dumps({k:result[k] for k in ['status','stop_reason','budget']}))
    elif args.stage=='build':print(build())
    elif args.stage=='serve':serve(args.port,args.qa_fixture)
    else:
        if not args.answers:parser.error('--answers is required')
        suffix='qa-site' if args.qa_fixture else 'site'
        print(json.dumps(validate_export(read(args.answers),read(ROOT/'outputs'/NAME/suffix/'data.json'),args.qa),indent=2))
