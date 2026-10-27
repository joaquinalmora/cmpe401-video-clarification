"""Synthetic subprocess proof for routing, privileged replies and fixed denominators.

Failure cases: historical rather than current replies, unequal policy information,
foreign crop provenance, silent loss of failed cases, post-hoc pool shrinkage,
compatible-but-wrong routing, and aggregate/call accounting misrepresentation.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
POLICIES=['original','filter','recover_if_empty','always_search']


def prediction(source='fixture',shown=(4.,6.),other=None):
    candidates=[dict(start=shown[0],end=shown[1],score=.9)]
    if other is not None:candidates.append(dict(start=other[0],end=other[1],score=.8))
    return dict(query='A synthetic subject moves',duration=12.,video_sha256=hashlib.sha256(source.encode()).hexdigest(),checkpoint_sha256='b'*64,backend='synthetic',region=[0.,12.],candidates=candidates)


def run(output):
    output.mkdir(parents=True,exist_ok=False);checks=[];counter=0
    env=os.environ|dict(PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(ROOT/'src'),OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2')
    def call(command,payload,valid=True):
        nonlocal counter
        counter+=1;name=f'{counter:03}-{command}';source=output/(name+'-input.json');dest=output/(name+'-output.json')
        source.write_text(json.dumps(payload,allow_nan=False))
        r=subprocess.run([sys.executable,'-B','-m','clarify_video.studio_routing',command,'--input',str(source),'--output',str(dest)],capture_output=True,text=True,timeout=20,env=env,cwd=ROOT)
        (output/(name+'.log')).write_text(r.stdout+r.stderr)
        assert (r.returncode==0)==valid,r.stdout+r.stderr
        if valid:return json.loads(dest.read_text())
        assert not dest.exists();return r
    initial=prediction();identity=dict(source_video_id='fixture',vid='fixture_0_12',qid=1,query=initial['query'],duration=12.)
    label=dict(source_video_id='fixture',split='train',target=[8.,10.])
    reply=call('simulate',dict(identity=identity,initial_prediction=initial,target_label=label))
    assert reply=={'reply':'later'}
    moved=prediction(shown=(10.,12.));moved_identity=identity|dict(query=moved['query'])
    assert call('simulate',dict(identity=moved_identity,initial_prediction=moved,target_label=label))=={'reply':'earlier'}
    invalid=label|dict(split='development');call('simulate',dict(identity=identity,initial_prediction=initial,target_label=invalid),False)
    invalid_identity=identity|dict(source_video_id='foreign');call('simulate',dict(identity=invalid_identity,initial_prediction=initial,target_label=label),False)
    call('plan',dict(initial_prediction=initial|dict(target=[8.,10.]),reply='later'),False)
    checks.append('privileged simulator uses the newly shown interval; methods reject targets and non-TRAIN/foreign labels')
    plan=call('plan',dict(initial_prediction=initial,reply='later'))
    assert {p:t['state']['status'] for p,t in plan['policies'].items()}==dict(original='complete',filter='unresolved',recover_if_empty='pending_recovery',always_search='pending_recovery')
    roi=plan['policies']['always_search']['state']['region'];assert roi==[6.,12.]
    crop=initial|dict(region=roi,candidates=[dict(start=8.,end=10.,score=.95)])
    complete=call('complete',dict(plan=plan,crop_prediction=crop,crop_error_reason=None))
    assert [complete['policies'][p]['state']['retrieval_calls'] for p in POLICIES]==[1,1,2,2]
    assert complete['policies']['filter']['state']['selected'] is None
    assert complete['policies']['recover_if_empty']['state']['selected']==crop['candidates'][0]
    for changed in [crop|dict(query='foreign'),crop|dict(video_sha256='c'*64),crop|dict(region=[4.,12.])]:
        call('complete',dict(plan=plan,crop_prediction=changed,crop_error_reason=None),False)
    tampered=copy.deepcopy(plan);tampered['target']=[8.,10.]
    call('complete',dict(plan=tampered,crop_prediction=crop,crop_error_reason=None),False)
    checks.append('all controls share initial/reply/crop; one crop completes both requests and foreign provenance/privileged fields refuse')
    wrong=prediction(other=(6.,8.));wrong_plan=call('plan',dict(initial_prediction=wrong,reply='later'))
    assert wrong_plan['policies']['recover_if_empty']['state']['status']=='complete'
    assert wrong_plan['policies']['recover_if_empty']['state']['selected']==wrong['candidates'][1]
    failed=call('complete',dict(plan=wrong_plan,crop_prediction=None,crop_error_reason='synthetic crop failure'))
    assert failed['policies']['always_search']['state']['reason']=='recovery_failed_original_fallback'
    assert failed['policies']['recover_if_empty']['state']['selected']==wrong['candidates'][1]
    empty=prediction(shown=(10.,12.));empty_plan=call('plan',dict(initial_prediction=empty,reply='later'))
    empty_result=call('complete',dict(plan=empty_plan,crop_prediction=None,crop_error_reason=None))
    assert empty_result['policies']['always_search']['state']['reason']=='empty_recovery_region'
    call('complete',dict(plan=empty_plan,crop_prediction=crop,crop_error_reason=None),False)
    unresolved=call('complete',dict(plan=plan,crop_prediction=None,crop_error_reason='synthetic crop failure'))
    assert unresolved['policies']['always_search']['state']['status']=='unresolved'
    checks.append('compatible-but-wrong skips conditional recovery; failed fallback, unresolved and empty support stay explicit')
    # Full70/140 fixed fixture. Expected counts are assigned by six source classes,
    # then independently reconstructed from exported intervals, not scorer state.
    records={};labels={};identities={};sources=[]
    for number in range(70):
        source=f'fixture-{number:02}';sources.append(source);kind=number%6
        p=prediction(source,other=(6.,8.) if kind==2 else (8.,10.) if kind==3 else None)
        ident=dict(source_video_id=source,vid=source+'_0_12',qid=number,query=p['query'],duration=12.)
        if kind==5:done=None
        else:
            # Privileged labels intentionally give the same reply to both intents.
            # Both fixed intents must remain rather than being re-screened away.
            fixture_plan=call('plan',dict(initial_prediction=p,reply='later'))
            recovery=p|dict(region=[6.,12.],candidates=[dict(start=8.,end=10.,score=.95)] if kind in [0,2] else [dict(start=6.,end=8.,score=.95)] if kind==3 else [])
            done=call('complete',dict(plan=fixture_plan,crop_prediction=None if kind==4 else recovery,crop_error_reason='synthetic crop failure' if kind==4 else None))
        for intent in range(2):
            episode=source+':'+str(intent);identities[episode]=ident
            target=[8.,10.] if intent==0 else [8.5,10.5]
            labels[episode]=dict(source_video_id=source,split='train',target=target)
            records[episode]=dict(disposition='failed_initial' if done is None else 'completed',result=done)
    payload=dict(records=records,labels=labels,source_order=sources,identities=identities)
    score=call('score',payload);assert score['episode_count']==140 and score['source_count']==70
    def iou(a,b):
        overlap=max(0,min(a[1],b[1])-max(a[0],b[0]));return overlap/(a[1]-a[0]+b[1]-b[0]-overlap)
    for policy in POLICIES:
        expected=[];expected_calls=0
        for episode,record in records.items():
            if record['result'] is None:value=0.;expected_calls+=1
            else:
                state=record['result']['policies'][policy]['state'];selected=state['selected'];expected_calls+=state['retrieval_calls']
                value=0. if selected is None else iou([selected['start'],selected['end']],labels[episode]['target'])
            expected.append(value);assert abs(score['per_episode'][episode]['policies'][policy]['iou']-value)<1e-12
        result=score['policies'][policy]
        assert result['hits']==sum(v>=.5 for v in expected)
        assert abs(result['mean_iou']-sum(expected)/140)<1e-12
        assert result['logical_retrieval_calls']==expected_calls
        assert result['failed_initial_episodes']==22
        assert result['episodes']==140
    assert score['shared_execution_measured'] is False and score['independent_policy_latency_measured'] is False
    assert len(score['per_episode'])==140
    assert score['policies']['recover_if_empty']['compatible_but_wrong_selected_episodes']>0
    assert score['policies']['always_search']['rescues_vs_filter']==48
    assert score['policies']['always_search']['harms_vs_filter']==24
    assert score['policies']['always_search']['rescued_sources_vs_filter']==24
    assert score['policies']['always_search']['harmed_sources_vs_filter']==12
    assert score['policies']['always_search']['complete_pairs']==24
    assert score['policies']['filter']['complete_pairs']==12
    assert score['coverage']['compatible_crop_candidate_coverage']==48
    (output/'independent-score-check.json').write_text(json.dumps(dict(status='passed',episodes=140,policies=4,aggregate_fields=['hits','mean_iou','logical_retrieval_calls'],same_reply_intents_retained=True),indent=2)+'\n')
    checks.append('full70/140 same-reply cohort retains failed sources and independently reconstructs every IoU/hit/call aggregate')
    missing=copy.deepcopy(payload);missing['records'].pop(next(iter(records)));call('score',missing,False)
    foreign=copy.deepcopy(payload);foreign['labels'][next(iter(labels))]['source_video_id']='foreign';call('score',foreign,False)
    unequal=copy.deepcopy(payload);episode=next(i for i,r in records.items() if r['result'] is not None)
    unequal['records'][episode]['result']['policies']['filter']=complete['policies']['original'];call('score',unequal,False)
    call('score',dict(records={},labels={},source_order=[],identities={}),False)
    checks.append('missing episodes, foreign labels, unequal strategy evidence and an empty/redrawn pool refuse')
    receipt=dict(status='passed',checks=checks,check_count=len(checks),synthetic_only=True,real_model_calls=0)
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');return receipt


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    print(json.dumps(run(parser.parse_args().output.resolve()),indent=2))
