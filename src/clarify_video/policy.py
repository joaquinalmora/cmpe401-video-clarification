"""Bounded oracle-opportunity dataset and a small CPU ask/skip policy.

Reference intervals create supervision and simulator outcomes only. Inference
features accept candidates and duration, never references or future answers.
"""
import json
import math
import re
import shutil
import time
from collections import Counter
from pathlib import Path

import numpy as np
import requests
from urllib3.exceptions import HTTPError as StreamError

from .data import ROOT, MIRROR, MIRROR_REV, SOURCE_REV, choose_sample, source_video_id, digest, write_json
from .interaction import select_choices
from .metrics import temporal_iou

FEATURES = ['top_score','gap_12','gap_13','mean_score','top_width_fraction',
            'min_width_fraction','max_top_overlap','choice_count_fraction']
NAME = 'policy-oracle-v1'


def split_policy_rows(train, validation, prior, train_count, dev_count, seed):
    if train_count < 1 or dev_count < 1:
        raise ValueError('Both splits must be positive')
    excluded = set(prior) | {source_video_id(r['vid']) for r in validation} | {'RoripwjYFp8'}
    sample = [dict(r,source_video_id=source_video_id(r['vid']))
              for r in choose_sample(train, train_count+dev_count, seed, excluded)]
    return {'train':sample[:train_count], 'dev':sample[train_count:]}


def policy_features(candidates, duration):
    if not candidates or not math.isfinite(duration) or duration <= 0:
        raise ValueError('Features need valid candidates and duration')
    for c in candidates:
        if not all(math.isfinite(c[k]) for k in ['start','end','score']) or not 0 <= c['start'] < c['end'] <= duration:
            raise ValueError('Invalid candidate for policy features')
    scores = [c['score'] for c in candidates]
    s1 = scores[0]; s2 = scores[1] if len(scores)>1 else 0.; s3 = scores[2] if len(scores)>2 else 0.
    widths = [(c['end']-c['start'])/duration for c in candidates]
    overlap = max((temporal_iou([candidates[0]['start'],candidates[0]['end']], [c['start'],c['end']]) for c in candidates[1:]), default=0.)
    return [s1,s1-s2,s1-s3,float(np.mean(scores)),widths[0],min(widths),overlap,len(candidates)/3]


def oracle_label(candidates, references):
    if not candidates or not references:
        raise ValueError('Oracle supervision requires candidates and annotation windows')
    overlaps = [max(temporal_iou([c['start'],c['end']],w) for w in references) for c in candidates]
    first, any_hit = overlaps[0] >= .5, max(overlaps) >= .5
    category = 'first_correct' if first else 'repairable' if any_hit else 'unrepairable'
    return {'label_source':'reference_oracle','category':category,'label':int(category=='repairable'),
            'top1_hit':first,'any_hit':any_hit,'candidate_ious':overlaps,
            'assumption':'Ideal answer chooses a threshold-valid offered candidate; otherwise no rescue. Not human ambiguity/usefulness.'}


def download_budgeted(url, destination, clip_limit, network_limit, ledger, persist):
    destination = Path(destination)
    if destination.exists():
        size=destination.stat().st_size
        if not 0 < size <= clip_limit: raise ValueError('Invalid cached media size')
        return size
    destination.parent.mkdir(parents=True,exist_ok=True)
    partial=destination.with_suffix(destination.suffix+'.partial')
    try:
        with requests.get(url,stream=True,timeout=(15,45)) as response:
            response.raise_for_status()
            length=int(response.headers.get('Content-Length','0'))
            if length > min(clip_limit,network_limit-ledger['network_bytes']):
                raise ValueError('Media exceeds clip or remaining network budget')
            size=0
            with partial.open('wb') as stream:
                while True:
                    if length and size==length: break
                    remaining=min(clip_limit-size,network_limit-ledger['network_bytes'])
                    if remaining<=0: raise ValueError('Media payload budget exhausted')
                    allowance=min(1024*1024,remaining)
                    # Reserve the whole read before I/O: a timeout may consume bytes
                    # without returning them. Refund only after a successful read.
                    ledger['network_bytes']+=allowance;persist()
                    try:
                        chunk=response.raw.read(allowance)
                    except (StreamError, OSError) as exc:
                        raise requests.RequestException('Raw media stream failed: '+str(exc)) from exc
                    ledger['network_bytes']-=allowance-len(chunk);persist()
                    if not chunk: break
                    size+=len(chunk)
                    stream.write(chunk)
            if not size or (length and size!=length): raise ValueError('Empty or incomplete media')
        partial.replace(destination)
        return size
    finally:
        partial.unlink(missing_ok=True)


def sigmoid(z):
    return 1/(1+np.exp(-np.clip(z,-50,50)))


def fit_logistic(x,y,steps=1000,l2=.01):
    x=np.asarray(x,dtype=float);y=np.asarray(y,dtype=float)
    if x.ndim!=2 or y.shape!=(len(x),) or not np.isfinite(x).all() or set(y)!={0.,1.}:
        raise ValueError('Fit needs finite training features and both binary classes')
    mean=x.mean(axis=0);scale=x.std(axis=0);scale=np.where(scale<1e-8,1.,scale)
    z=(x-mean)/scale;n=len(y);weight=np.zeros(x.shape[1]);bias=0.
    example_weights=np.where(y==1,n/(2*y.sum()),n/(2*(n-y.sum())))
    history=[]
    for step in range(steps+1):
        p=sigmoid(z@weight+bias)
        loss=float(np.mean(example_weights*(-y*np.log(p+1e-12)-(1-y)*np.log(1-p+1e-12)))+.5*l2*np.dot(weight,weight))
        if step%100==0 or step==steps:history.append({'step':step,'weighted_loss':loss})
        if step==steps:break
        error=example_weights*(p-y)
        weight-=.05*(z.T@error/n+l2*weight);bias-=.05*float(error.mean())
    return {'kind':'class_weighted_logistic','weights':weight.tolist(),'bias':bias,'mean':mean.tolist(),'scale':scale.tolist(),
            'steps':steps,'learning_rate':.05,'l2':l2,'history':history,'initialization':'zero; deterministic full-batch optimization'}


def predict_probability(model,x):
    x=np.asarray(x,dtype=float)
    return sigmoid(((x-np.asarray(model['mean']))/np.asarray(model['scale']))@np.asarray(model['weights'])+model['bias'])


def apply_policy(model, prediction):
    """Apply saved policy to a localizer output, without target annotations."""
    if model.get('feature_names') != FEATURES:
        raise ValueError('Policy feature schema differs from this implementation')
    if model.get('localizer_checkpoint_sha256') != prediction.get('checkpoint_sha256'):
        raise ValueError('Policy was trained with a different localizer checkpoint')
    choices = select_choices(prediction['candidates'])
    features = policy_features(choices, prediction['duration'])
    probability = float(predict_probability(model, [features])[0])
    ask = len(choices) > 1 and probability >= model['threshold']
    return {'ask': ask, 'probability': probability, 'threshold': model['threshold'],
            'score_interpretation': 'Class-weighted oracle-opportunity score; not calibrated human usefulness.',
            'question': 'Which of these moments matches the event you are looking for?' if ask else None,
            'choices': [{key: choice[key] for key in ['id', 'start', 'end']} for choice in choices],
            'direct_result': {key: choices[0][key] for key in ['start', 'end']}}


def simulate_policy(rows,decisions,cost=.05):
    if len(rows)!=len(decisions) or not rows: raise ValueError('Simulation requires aligned nonempty rows')
    questions=hits=rescues=unnecessary=unrepairable_asks=0
    for row,decision in zip(rows,decisions):
        ask=bool(decision) and len(row['choices'])>1
        oracle=row['oracle'];questions+=ask
        hits+=bool(oracle['any_hit'] if ask else oracle['top1_hit'])
        rescues+=ask and oracle['category']=='repairable'
        unnecessary+=ask and oracle['category']=='first_correct'
        unrepairable_asks+=ask and oracle['category']=='unrepairable'
    return {'queries':len(rows),'hits':int(hits),'recall':hits/len(rows),'questions':int(questions),
            'question_rate':questions/len(rows),'rescues':int(rescues),'unnecessary_questions':int(unnecessary),
            'unrepairable_questions':int(unrepairable_asks),'utility':(hits-cost*questions)/len(rows),'question_cost':cost}


def get_manifest(name=NAME,train_count=200,dev_count=50,seed=403):
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,60}',name) or not 2 <= train_count+dev_count <= 500:
        raise ValueError('Invalid run name or batch size (maximum 500)')
    folder=ROOT/'reports'/name;folder.mkdir(parents=True,exist_ok=True)
    config={'name':name,'train_count':train_count,'dev_count':dev_count,'seed':seed,
            'network_payload_cap':4_000_000_000,'per_clip_cap':45_000_000,'active_seconds_cap':2700,
            'min_free_disk_bytes':5_000_000_000,'iou_threshold':.5,'nms_iou':.7,'max_choices':3,
            'question_cost':.05,'l2':.01,'fit_steps':1000,'fixed_gap':.08,
            'threshold_grid':[round(x,3) for x in np.arange(0,1.001,.025)]+[1.01],
            'gap_grid':[0,.01,.02,.05,.08,.1,.2,.4,1.01],
            'source_revision':SOURCE_REV,'mirror_revision':MIRROR_REV,'features':FEATURES,
            'scope':'Oracle opportunity labels; official-training-only source-disjoint train/dev; dev is model selection, not independent test.'}
    path=folder/'manifest.json'
    if path.exists():
        manifest=json.loads(path.read_text())
        if manifest['config']!=config:raise ValueError('Saved run settings differ; use a new run name')
        return manifest
    annotation=ROOT/'vendor/moment_detr/data'
    train=[json.loads(x) for x in (annotation/'highlight_train_release.jsonl').read_text().splitlines()]
    val=[json.loads(x) for x in (annotation/'highlight_val_release.jsonl').read_text().splitlines()]
    previous=json.loads((ROOT/'reports/cpu-adaptation-v1/manifest.json').read_text())
    excluded={r['source_video_id'] for key in ['train','dev'] for r in previous[key]}
    fresh=json.loads((ROOT/'reports/fresh-retrieval-v1/manifest.json').read_text())
    excluded.update(r['source_video_id'] for r in fresh['queries'])
    for protocol in (ROOT/'protocols').glob('clarification-*.json'):
        excluded.update(c['source_video_id'] for c in json.loads(protocol.read_text())['cases'])
    parts=split_policy_rows(train,val,excluded,train_count,dev_count,seed)
    mirror=json.loads((ROOT/'provenance/video_mirror.json').read_text())
    files={Path(x['rfilename']).name:x['rfilename'] for x in mirror['siblings']}
    for split,rows in parts.items():
        for row in rows:row.update(policy_split=split,mirror_path=files.get(row['vid']+'.mp4'))
    manifest={'config':config,'annotation_sha256':digest(annotation/'highlight_train_release.jsonl'),
              'validation_annotation_sha256':digest(annotation/'highlight_val_release.jsonl'),
              'excluded_prior_sources':sorted(excluded),'selection':'One query per source group, sampled before inference; all validation sources excluded. Failures are retained, not replaced.',
              **parts}
    write_json(path,manifest)
    return manifest


def collect_policy(name=NAME,train_count=200,dev_count=50,seed=403):
    manifest=get_manifest(name,train_count,dev_count,seed);cfg=manifest['config'];folder=ROOT/'reports'/name
    mh=digest(folder/'manifest.json');out=ROOT/'outputs'/name;out.mkdir(parents=True,exist_ok=True)
    result_path=folder/'dataset.json';progress_path=out/'collection-progress.json';budget_path=out/'budget.json'
    if result_path.exists():
        saved=json.loads(result_path.read_text())
        if saved['manifest_sha256']!=mh:raise ValueError('Saved dataset/manifest mismatch')
        return saved
    progress=json.loads(progress_path.read_text()) if progress_path.exists() else {'manifest_sha256':mh,'rows':[],'failures':[]}
    if progress['manifest_sha256']!=mh:raise ValueError('Manifest changed during collection')
    ledger=json.loads(budget_path.read_text()) if budget_path.exists() else {'network_bytes':0,'active_seconds':0.}
    previous_elapsed=ledger['active_seconds'];started=time.perf_counter()
    def persist_budget():
        ledger['active_seconds']=previous_elapsed+time.perf_counter()-started
        write_json(budget_path,ledger)
    from .inference import Localizer
    localizer=Localizer()
    if progress.get('checkpoint_sha256',localizer.checkpoint_sha)!=localizer.checkpoint_sha:
        raise ValueError('Checkpoint changed during collection')
    progress['checkpoint_sha256']=localizer.checkpoint_sha
    processed={r['qid'] for r in progress['rows']+progress['failures']}
    planned=manifest['train']+manifest['dev']
    for row in planned:
        if row['qid'] in processed:continue
        persist_budget()
        if ledger['active_seconds']>=cfg['active_seconds_cap'] or ledger['network_bytes']>=cfg['network_payload_cap']:
            print('Collection paused at fixed budget; retained completed rows and manifest.',flush=True);return progress
        if shutil.disk_usage(ROOT).free<cfg['min_free_disk_bytes']:
            print('Collection paused at minimum free-space reserve.',flush=True);return progress
        try:
            if not row['mirror_path']:raise ValueError('Selected video absent from pinned mirror')
            video=ROOT/'data/videos'/f'{row["vid"]}.mp4'
            size=download_budgeted(f'https://huggingface.co/datasets/{MIRROR}/resolve/{MIRROR_REV}/{row["mirror_path"]}',video,
                                  cfg['per_clip_cap'],cfg['network_payload_cap'],ledger,persist_budget)
            prediction=localizer.predict(video,row['query'],row['duration'])
            choices=select_choices(prediction['candidates'])
            target=oracle_label(choices,row['relevant_windows'])
            progress['rows'].append(dict(prediction,qid=row['qid'],vid=row['vid'],source_video_id=row['source_video_id'],
                split=row['policy_split'],media_bytes=size,choices=choices,references=row['relevant_windows'],oracle=target,
                features=policy_features(choices,row['duration'])))
        except (ValueError,OSError,RuntimeError,requests.RequestException) as exc:
            progress['failures'].append({'qid':row['qid'],'vid':row['vid'],'split':row['policy_split'],'error':str(exc)})
        finally:
            processed.add(row['qid']);persist_budget();write_json(progress_path,progress)
        if len(processed)%10==0 or len(processed)==len(planned):
            counts=Counter(r['oracle']['category'] for r in progress['rows'])
            print(f'{len(processed)}/{len(planned)} processed; {len(progress["failures"])} failures; categories={dict(counts)}; payload={ledger["network_bytes"]/1e6:.1f} MB',flush=True)
    result={**progress,'budget':ledger,'status':'collection_complete','counts':{
        split:dict(Counter(r['oracle']['category'] for r in progress['rows'] if r['split']==split)) for split in ['train','dev']}}
    write_json(result_path,result)
    print('Dataset saved; fit requires the recorded audit and class/coverage checks.',flush=True)
    return result


def validate_policy_dataset(manifest, dataset, validation_sources=()):
    """Verify retained records against the pre-inference source manifest."""
    if dataset.get('status') != 'collection_complete':
        raise ValueError('Collection is incomplete')
    planned = {}
    seen_sources = set()
    excluded = set(manifest['excluded_prior_sources']) | set(validation_sources) | {'RoripwjYFp8'}
    for split in ['train', 'dev']:
        for row in manifest[split]:
            source = source_video_id(row['vid'])
            if row['qid'] in planned or source in seen_sources or source in excluded:
                raise ValueError('Duplicate or excluded manifest source/query')
            if row['source_video_id'] != source:
                raise ValueError('Incorrect original source identity')
            planned[row['qid']] = (split, row)
            seen_sources.add(source)
    accounted = set()
    for completed, records in [(True, dataset['rows']), (False, dataset['failures'])]:
        for row in records:
            qid = row['qid']
            if qid not in planned or qid in accounted:
                raise ValueError('Unexpected or duplicate result query')
            accounted.add(qid)
            split, source = planned[qid]
            if row['split'] != split or row['vid'] != source['vid']:
                raise ValueError('Result does not match selected split/video')
            if not completed:
                continue
            for field in ['source_video_id', 'query', 'duration']:
                if row[field] != source[field]:
                    raise ValueError('Result metadata differs from selected query')
            if row['checkpoint_sha256'] != dataset['checkpoint_sha256']:
                raise ValueError('Mixed localizer checkpoints')
            if row['references'] != source['relevant_windows']:
                raise ValueError('References differ from pre-inference annotations')
            if row['choices'] != select_choices(row['candidates']):
                raise ValueError('Choices differ from fixed candidate construction')
            if row['oracle'] != oracle_label(row['choices'], row['references']):
                raise ValueError('Oracle label differs from candidate/reference overlap')
            if not np.allclose(row['features'], policy_features(row['choices'], row['duration']), rtol=0, atol=1e-12):
                raise ValueError('Stored features differ from prediction-only features')
    if accounted != set(planned):
        raise ValueError('Selected cases missing without a failure record')
    counts = {split: dict(Counter(row['oracle']['category'] for row in dataset['rows'] if row['split'] == split))
              for split in ['train', 'dev']}
    if counts != dataset['counts']:
        raise ValueError('Category counts differ from retained rows')
    return {'completed': len(dataset['rows']), 'failures': len(dataset['failures']),
            'distinct_sources': len(seen_sources), 'counts': counts,
            'checks': ['manifest membership', 'source grouping and exclusion', 'frozen checkpoint',
                       'original annotations', 'fixed choice construction', 'recomputed labels',
                       'prediction-only features', 'explicit failure accounting']}


def train_policy(name=NAME):
    folder=ROOT/'reports'/name;out=ROOT/'outputs'/name
    manifest=json.loads((folder/'manifest.json').read_text());cfg=manifest['config']
    dataset=json.loads((folder/'dataset.json').read_text())
    if dataset['manifest_sha256']!=digest(folder/'manifest.json'):raise ValueError('Dataset/manifest mismatch')
    if (folder/'results.json').exists():raise ValueError('Completed policy run cannot be overwritten')
    audit=json.loads((folder/'audit.json').read_text())
    if audit.get('dataset_sha256')!=digest(folder/'dataset.json') or audit.get('status')!='reviewed_for_oracle_pipeline':
        raise ValueError('Record the sampled training-data audit before fitting')
    validation=[json.loads(line) for line in (ROOT/'vendor/moment_detr/data/highlight_val_release.jsonl').read_text().splitlines()]
    validate_policy_dataset(manifest,dataset,{source_video_id(row['vid']) for row in validation})
    rows={s:[r for r in dataset['rows'] if r['split']==s] for s in ['train','dev']}
    if any(len(rows[s])<.9*len(manifest[s]) for s in rows):raise ValueError('Less than 90% split coverage; inspect failures before fitting')
    train_labels=np.array([r['oracle']['label'] for r in rows['train']])
    if min(int(train_labels.sum()),int(len(train_labels)-train_labels.sum()))<5:
        raise ValueError('Need at least five training examples per class before fitting')
    train_sources={r['source_video_id'] for r in rows['train']};dev_sources={r['source_video_id'] for r in rows['dev']}
    if train_sources&dev_sources:raise ValueError('Source leakage between train/dev')
    x={s:np.array([policy_features(r['choices'],r['duration']) for r in rows[s]]) for s in rows}
    started=time.perf_counter();model=fit_logistic(x['train'],train_labels,cfg['fit_steps'],cfg['l2'])
    probabilities={s:predict_probability(model,x[s]) for s in rows}
    candidates=[]
    for threshold in cfg['threshold_grid']:
        metrics=simulate_policy(rows['dev'],probabilities['dev']>=threshold,cfg['question_cost'])
        candidates.append({'threshold':threshold,'metrics':metrics})
    best=max(candidates,key=lambda c:(c['metrics']['utility'],-c['metrics']['questions'],c['threshold']))
    gap_candidates=[]
    gaps={s:[r['choices'][0]['score']-r['choices'][1]['score'] if len(r['choices'])>1 else 2. for r in rows[s]] for s in rows}
    for threshold in cfg['gap_grid']:
        metrics=simulate_policy(rows['dev'],np.array(gaps['dev'])<threshold,cfg['question_cost'])
        gap_candidates.append({'threshold':threshold,'metrics':metrics})
    best_gap=max(gap_candidates,key=lambda c:(c['metrics']['utility'],-c['metrics']['questions'],-c['threshold']))
    evaluations={};predictions={}
    for split in rows:
        prob=probabilities[split];g=np.array(gaps[split]);n=len(rows[split])
        decisions={'direct':np.zeros(n,dtype=bool),'always':np.ones(n,dtype=bool),'fixed_gap':g<cfg['fixed_gap'],
                   'dev_tuned_gap':g<best_gap['threshold'],'learned':prob>=best['threshold']}
        evaluations[split]={key:simulate_policy(rows[split],v,cfg['question_cost']) for key,v in decisions.items()}
        predictions[split]=[{'qid':r['qid'],'source_video_id':r['source_video_id'],'probability':float(p),'ask':bool(p>=best['threshold'] and len(r['choices'])>1)} for r,p in zip(rows[split],prob)]
    model.update(feature_names=FEATURES,threshold=best['threshold'],manifest_sha256=digest(folder/'manifest.json'),
                 dataset_sha256=digest(folder/'dataset.json'),localizer_checkpoint_sha256=dataset['checkpoint_sha256'],
                 scope='Oracle opportunity ask/skip model; not demonstrated human question usefulness')
    write_json(out/'policy.json',model)
    reloaded=json.loads((out/'policy.json').read_text())
    if not np.allclose(probabilities['dev'],predict_probability(reloaded,x['dev']),rtol=0,atol=1e-12):raise ValueError('Checkpoint reload differs')
    result={'status':'trained','scope':cfg['scope'],'label_source':'reference_oracle','train_counts':dataset['counts']['train'],
            'dev_counts':dataset['counts']['dev'],'fit_and_selection_seconds':time.perf_counter()-started,
            'model_parameters':len(model['weights'])+1,'feature_names':FEATURES,'model_sha256':digest(out/'policy.json'),
            'dataset_sha256':digest(folder/'dataset.json'),'selected_threshold':best['threshold'],
            'dev_tuned_gap_threshold':best_gap['threshold'],'threshold_search':candidates,'gap_search':gap_candidates,
            'evaluations':evaluations,'predictions':predictions,'history':model['history'],'reload_verified':True,
            'test_status':'No final test evaluated. All development metrics follow threshold selection on that same set.',
            'human_status':'No human outcomes used for fitting; simulated answers are idealized, not observed.'}
    write_json(folder/'results.json',result)
    print(json.dumps(result['evaluations']['dev'],indent=2),flush=True)
    return result
