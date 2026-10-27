"""Frozen original-versus-adapted localizer evaluation; no fitting or retries."""
import argparse
import copy
import json
from pathlib import Path
import shutil
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from clarify_video.data import (ROOT, MIRROR, MIRROR_REV, choose_sample, digest,
                               download, source_video_id, write_json)
from clarify_video.metrics import evaluate, temporal_iou

BASE = ROOT/'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt'
ADAPTED = ROOT/'outputs/cpu-adaptation-v1/best.pt'
SCRIPT = Path(__file__).resolve()

def read(path):
    return json.loads(path.read_text())

def prepare(output, qa):
    if output.exists():
        raise ValueError('Output already exists; preserve the original experiment')
    adaptation = read(ROOT/'reports/cpu-adaptation-v1/manifest.json')
    training_result = read(ROOT/'reports/cpu-adaptation-v1/results.json')
    assert digest(BASE) == training_result['initial_checkpoint_sha256']
    assert digest(ADAPTED) == training_result['best_checkpoint_sha256']
    historical = read(ROOT/'data/pilot_manifest.json')['queries']
    annotation = ROOT/'vendor/moment_detr/data/highlight_val_release.jsonl'
    official_train = ROOT/'vendor/moment_detr/data/highlight_train_release.jsonl'
    excluded = {source_video_id(r['vid']) for r in historical+adaptation['train']+adaptation['dev']}
    excluded |= {source_video_id(json.loads(line)['vid']) for line in official_train.read_text().splitlines()}
    excluded.add('RoripwjYFp8')
    rows = [json.loads(line) for line in annotation.read_text().splitlines()]
    selected = historical[:2] if qa else choose_sample(rows,30,410,excluded)
    files = {Path(r['rfilename']).name:r['rfilename'] for r in read(ROOT/'provenance/video_mirror.json')['siblings']}
    queries = [dict(r,source_video_id=source_video_id(r['vid']),mirror_path=files[r['vid']+'.mp4']) for r in selected]
    # Frozen before either checkpoint is run on the selected evaluation queries.
    config = {'run_id':'localizer-comparison-v1','qa':qa,'created_utc':datetime.now(timezone.utc).isoformat(),
              'seed':410,'queries':queries,'excluded_sources':sorted(excluded),
              'baseline_sha256':digest(BASE),'adapted_sha256':digest(ADAPTED),
              'annotation_sha256':digest(annotation),'training_annotation_sha256':digest(official_train),
              'adaptation_manifest_sha256':digest(ROOT/'reports/cpu-adaptation-v1/manifest.json'),
              'runner_sha256':digest(SCRIPT),'inference_sha256':digest(ROOT/'src/clarify_video/inference.py'),
              'mirror_revision':MIRROR_REV,'mirror_repo':MIRROR,
              'selection':'30 uniform source groups, one query per source, seed 410; exclude all official training sources, previous validation sample, adaptation train/dev, and pizza demo. QA uses two historical validation cases.',
              'metrics':['first-candidate recall at IoU >= 0.5 (primary)','mean first-candidate IoU','top-three oracle coverage (secondary)'],
              'inference':'Identical frozen CLIP/demo preprocessing, candidate ranking, and video bytes for both models; two prediction threads; historical constructor briefly sets four threads. No fitting, threshold tuning, candidate selection, or checkpoint selection.',
              'limits':{'wall_seconds':900,'memory_mb':3000,'media_bytes':450_000_000,'per_clip_bytes':45_000_000,'minimum_free_bytes':5_000_000_000},
              'failure_policy':'No retries/replacements; retain all failures and unattempted cases; report coverage and paired complete cases separately.',
              'scope':'Fresh to this project evaluation; official validation informed upstream checkpoint selection. Not an independent untouched test set. CLIP pretraining exposure unknown. Mirror equivalence to original media not independently authenticated.',
              'uncertainty':'10000 paired source bootstrap draws, seed 410, percentile 95% intervals; exact two-sided McNemar test for primary hit transitions; small single-seed pilot.'}
    output.mkdir(parents=True)
    write_json(output/'freeze.json',config)
    (output/'freeze.sha256').write_text(digest(output/'freeze.json')+'\n')
    print(json.dumps({'prepared':len(queries),'qa':qa,'freeze_sha256':digest(output/'freeze.json')}))

def validate_freeze(output):
    assert digest(output/'freeze.json') == (output/'freeze.sha256').read_text().strip(), 'Freeze changed'
    config=read(output/'freeze.json')
    for path,key in [(BASE,'baseline_sha256'),(ADAPTED,'adapted_sha256'),(SCRIPT,'runner_sha256'),
                     (ROOT/'src/clarify_video/inference.py','inference_sha256'),
                     (ROOT/'vendor/moment_detr/data/highlight_val_release.jsonl','annotation_sha256'),
                     (ROOT/'vendor/moment_detr/data/highlight_train_release.jsonl','training_annotation_sha256'),
                     (ROOT/'reports/cpu-adaptation-v1/manifest.json','adaptation_manifest_sha256')]:
        assert digest(path)==config[key],f'Frozen input changed: {path.name}'
    return config

def run(output):
    config=validate_freeze(output)
    # An interrupted evaluation is retained, never silently retried.
    with (output/'started.json').open('x') as stream:
        json.dump({'started_utc':datetime.now(timezone.utc).isoformat(),'freeze_sha256':digest(output/'freeze.json')},stream)
    import requests
    import torch
    from clarify_video.inference import Localizer, load_adapted_state
    torch.set_num_threads(2)
    start=time.monotonic()
    result={'status':'incomplete','freeze_sha256':digest(output/'freeze.json'),
            'pairs':[],'failures':[],'unattempted':[r['qid'] for r in config['queries']],
            'media_budget_used_bytes':0,'new_download_bytes':0,'no_weight_updates':True}
    write_json(output/'result.json',result)
    localizer=Localizer()
    torch.set_num_threads(2)
    baseline=copy.deepcopy(localizer.model.state_dict())
    adapted=load_adapted_state(ADAPTED)
    limits=config['limits']
    for query in config['queries']:
        if time.monotonic()-start>=limits['wall_seconds'] or result['media_budget_used_bytes']>=limits['media_bytes']:
            break
        if shutil.disk_usage(ROOT).free<limits['minimum_free_bytes']:
            raise RuntimeError('Free disk reserve reached')
        path=ROOT/'data/videos'/f"{query['vid']}.mp4"
        allowance=min(limits['per_clip_bytes'],limits['media_bytes']-result['media_budget_used_bytes'])
        pair={'qid':query['qid'],'vid':query['vid'],'source_video_id':query['source_video_id'],
              'references':query['relevant_windows']}
        # Download failures are charged their full allowance because partial bytes may have arrived.
        media_charged=False
        try:
            existed=path.exists()
            if config['qa'] and not existed:
                raise ValueError('QA must use previously cached media')
            size=download(f"https://huggingface.co/datasets/{MIRROR}/resolve/{MIRROR_REV}/{query['mirror_path']}",path,allowance)
            result['media_budget_used_bytes']+=size; media_charged=True
            if not existed: result['new_download_bytes']+=size
            for label,state,sha in [('baseline',baseline,config['baseline_sha256']),('adapted',adapted,config['adapted_sha256'])]:
                localizer.model.load_state_dict(state);localizer.model.eval();localizer.checkpoint_sha=sha
                prediction=localizer.predict(path,query['query'],query['duration'])
                assert all(torch.equal(tensor,state[key]) for key,tensor in localizer.model.state_dict().items()),'Model state changed'
                pair[label]=prediction
            assert pair['baseline']['video_sha256']==pair['adapted']['video_sha256']
            assert pair['adapted']['feature_cache_hit'], 'Both models must use identical cached features'
            result['pairs'].append(pair)
        except (OSError,ValueError,RuntimeError,requests.RequestException) as exc:
            if not media_charged: result['media_budget_used_bytes']+=allowance
            result['failures'].append({'qid':query['qid'],'error':str(exc),'partial_pair':pair})
        result['unattempted'].remove(query['qid'])
        result['worker_seconds']=time.monotonic()-start
        write_json(output/'result.json',result)
        print(json.dumps({'completed':len(result['pairs']),'failed':len(result['failures']),'remaining':len(result['unattempted'])}),flush=True)
    validate_freeze(output)
    result['status']='complete' if not result['unattempted'] else 'incomplete'
    result['worker_seconds']=time.monotonic()-start
    write_json(output/'result.json',result)

def summarize(output):
    import numpy as np
    from scipy.stats import binomtest
    config=validate_freeze(output); result=read(output/'result.json')
    assert result['freeze_sha256']==digest(output/'freeze.json')
    pairs=result['pairs']; planned=len(config['queries'])
    if not pairs: raise ValueError('No complete model pairs to summarize')
    values={}
    metrics={'paired_count':len(pairs),'planned_count':planned,'failures':len(result['failures']),
             'unattempted':len(result['unattempted']),'scope':config['scope']}
    for label in ['baseline','adapted']:
        rows=[dict(p[label],references=p['references']) for p in pairs]
        metrics[label]=evaluate(rows,planned)
        values[label]=np.array([max((temporal_iou([r['candidates'][0]['start'],r['candidates'][0]['end']],gt)
                                    for gt in r['references']),default=0) if r['candidates'] else 0 for r in rows])
    b,a=values['baseline'],values['adapted'];bh,ah=b>=.5,a>=.5
    metrics['transitions']={'both_match':int((bh&ah).sum()),'both_miss':int((~bh&~ah).sum()),
                            'improved':int((~bh&ah).sum()),'regressed':int((bh&~ah).sum())}
    indices=np.random.default_rng(410).integers(0,len(pairs),size=(10000,len(pairs)))
    for name,difference in [('recall',ah.astype(float)-bh.astype(float)),('mean_iou',a-b)]:
        metrics[name+'_difference']={'estimate':float(difference.mean()),
             'paired_bootstrap_95_percentile':np.quantile(difference[indices].mean(axis=1),[.025,.975]).tolist()}
    discordant=metrics['transitions']['improved']+metrics['transitions']['regressed']
    metrics['mcnemar_exact_two_sided_p']=float(binomtest(metrics['transitions']['improved'],discordant,.5).pvalue) if discordant else 1.
    metrics['freeze_sha256']=digest(output/'freeze.json');metrics['predictions_sha256']=digest(output/'result.json')
    write_json(output/'metrics.json',metrics)
    print(json.dumps(metrics,indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['prepare','run','summarize'])
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--qa',action='store_true')
    args=parser.parse_args()
    if args.stage=='prepare': prepare(args.output.resolve(),args.qa)
    elif args.stage=='run': run(args.output.resolve())
    else: summarize(args.output.resolve())
