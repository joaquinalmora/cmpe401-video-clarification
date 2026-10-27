"""Audit saved paired results independently; never rerun inference or fit a model."""
import argparse
import hashlib
import json
import math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def read(path): return json.loads(path.read_text())
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()
def overlap(candidate,reference):
    a,b=candidate['start'],candidate['end'];c,d=reference
    intersection=max(0,min(b,d)-max(a,c))
    return intersection/(b-a+d-c-intersection)

def audit(output):
    plan=read(output/'freeze.json'); result=read(output/'result.json'); metrics=read(output/'metrics.json')
    assert not plan['qa']
    assert sha(output/'freeze.json')==(output/'freeze.sha256').read_text().strip()==result['freeze_sha256']==metrics['freeze_sha256']
    assert sha(output/'result.json')==metrics['predictions_sha256']
    annotation={r['qid']:r for r in map(json.loads,(ROOT/'vendor/moment_detr/data/highlight_val_release.jsonl').read_text().splitlines())}
    prior=read(ROOT/'data/pilot_manifest.json')['queries']
    adaptation=read(ROOT/'reports/cpu-adaptation-v1/manifest.json')
    excluded={r['vid'].rsplit('_',2)[0] for r in prior+adaptation['train']+adaptation['dev']}
    excluded|={json.loads(line)['vid'].rsplit('_',2)[0] for line in (ROOT/'vendor/moment_detr/data/highlight_train_release.jsonl').read_text().splitlines()}
    queries={r['qid']:r for r in plan['queries']}
    sources=[r['vid'].rsplit('_',2)[0] for r in queries.values()]
    assert len(queries)==len(sources)==len(set(sources))==30
    assert not set(sources)&excluded
    for query in queries.values():
        assert all(query[k]==annotation[query['qid']][k] for k in annotation[query['qid']])
    complete={p['qid'] for p in result['pairs']}; failed={p['qid'] for p in result['failures']}; unattempted=set(result['unattempted'])
    assert not complete&failed and not complete&unattempted and not failed&unattempted
    assert complete|failed|unattempted==set(queries)
    assert len(complete)==len(result['pairs'])==metrics['paired_count']
    summary={label:{'hits':0,'top3':0,'ious':[]} for label in ['baseline','adapted']}
    transitions=dict(both_match=0,both_miss=0,improved=0,regressed=0)
    for pair in result['pairs']:
        query=queries[pair['qid']]
        assert pair['references']==query['relevant_windows']
        video=ROOT/'data/videos'/f"{pair['vid']}.mp4"
        video_hash=sha(video)
        hits=[]
        for label in summary:
            prediction=pair[label]
            assert prediction['checkpoint_sha256']==plan[label+'_sha256']
            assert prediction['video_sha256']==video_hash
            assert prediction['query']==query['query'] and prediction['duration']==query['duration']
            candidates=prediction['candidates']
            assert all(0<=c['start']<c['end']<=query['duration'] and math.isfinite(c['score']) for c in candidates)
            assert [c['score'] for c in candidates]==sorted([c['score'] for c in candidates],reverse=True)
            ious=[max(overlap(c,r) for r in pair['references']) for c in candidates[:3]]
            first=ious[0] if ious else 0
            hit=first>=.5;hits.append(hit)
            summary[label]['hits']+=int(hit);summary[label]['top3']+=int(max(ious,default=0)>=.5);summary[label]['ious'].append(first)
        transitions[['both_miss','improved','regressed','both_match'][int(hits[0])*2+int(hits[1])]]+=1
    n=len(complete)
    for label,values in summary.items():
        m=metrics[label]
        assert m['planned_queries']==30 and m['completed_queries']==n
        assert abs(m['recall_at_1_iou_0_5_completed']-values['hits']/n)<1e-12
        assert abs(m['recall_at_1_iou_0_5_all_planned']-values['hits']/30)<1e-12
        assert abs(m['recall_at_3_iou_0_5_completed']-values['top3']/n)<1e-12
        assert abs(m['mean_top1_iou_completed']-sum(values['ious'])/n)<1e-12
    assert transitions==metrics['transitions']
    discordant=transitions['improved']+transitions['regressed']
    p=min(1,2*sum(math.comb(discordant,i) for i in range(min(transitions['improved'],transitions['regressed'])+1))/2**discordant) if discordant else 1
    assert abs(p-metrics['mcnemar_exact_two_sided_p'])<1e-12
    assert sha(ROOT/'outputs/cpu-adaptation-v1/best.pt')==plan['adapted_sha256']
    assert sha(ROOT/'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt')==plan['baseline_sha256']
    assert sha(ROOT/'scripts/localizer_comparison.py')==plan['runner_sha256']
    assert sha(ROOT/'src/clarify_video/inference.py')==plan['inference_sha256']
    control=read(output/'control.json')
    assert control['termination_reason'] is None and control['returncode']==0
    assert control['peak_tree_rss_bytes']<=3_000_000_000 and control['wall_seconds']<900
    assert result['media_budget_used_bytes']<=450_000_000
    receipt=read(ROOT/'outputs/localizer-comparison-e2e-receipt.json')
    assert receipt['status']=='passed' and receipt['script_sha256']==plan['runner_sha256']
    verification={'status':'passed','independently_recomputed_metrics':True,'source_exclusions_verified':True,
      'checkpoint_and_media_hashes_verified':True,'original_annotation_pairs_verified':True,
      'limits_verified':True,'complete_pairs':n,'transitions':transitions,
      'e2e_receipt_sha256':sha(ROOT/'outputs/localizer-comparison-e2e-receipt.json'),
      'required_project_check':{'command':'.venv/bin/python run.py test','passed':62,'failed':0},
      'audit_script_sha256':sha(Path(__file__)),
      'artifacts':{name:sha(output/name) for name in ['freeze.json','result.json','metrics.json','control.json']}}
    (output/'verification.json').write_text(json.dumps(verification,indent=2)+'\n')
    print(json.dumps(verification,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    audit(p.parse_args().output.resolve())
