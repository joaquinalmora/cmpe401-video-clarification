"""Process E2E for immutable target-free studio session/replay.

Failure modes: changed input traces, privileged prediction fields, crop/provenance
mismatch, repeated answers, illegal terminal transitions and hash/state tampering.
Synthetic interval geometry supplies all expected actions; no models or real data.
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
CLI=ROOT/'scripts/video_studio_session.py'


def run(output):
    output.mkdir(parents=True,exist_ok=False);checks=[]
    prediction=dict(query='synthetic object moves',duration=12.,video_sha256='a'*64,checkpoint_sha256='b'*64,backend='synthetic',region=[0.,12.],candidates=[dict(start=4.,end=6.,score=1-i*.05) for i in range(10)])
    def save(name,value):
        path=output/(name+'.json');path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n');return path
    def call(name,command,*args,valid=True):
        destination=output/(name+'.json');cmd=[sys.executable,'-B',str(CLI),command,*map(str,args),'--output',str(destination)]
        r=subprocess.run(cmd,capture_output=True,text=True,timeout=10,env=os.environ|dict(PYTHONDONTWRITEBYTECODE='1'))
        (output/(name+'.log')).write_text(r.stdout+r.stderr)
        assert (r.returncode==0)==valid,r.stdout+r.stderr
        if not valid:
            assert not destination.exists();return None
        return json.loads(destination.read_text())
    source=save('prediction',prediction);original=hashlib.sha256(source.read_bytes()).hexdigest()
    trace=call('started','start','--prediction',source)
    assert trace['state']['status']=='awaiting_reply' and trace['state']['shown']==[4,6]
    pending=call('pending','reply','--input',output/'started.json','--reply','later')
    assert pending['state']['status']=='pending_recovery' and pending['state']['region']==[6,12]
    assert pending['state']['recovery_attempts']==1 and pending['state']['retrieval_calls']==2
    crop=prediction|dict(region=[6.,12.],candidates=[dict(start=8.,end=10.,score=.9)])
    final=call('recovered','recover','--input',output/'pending.json','--prediction',save('crop',crop))
    assert final['state']['status']=='complete' and final['state']['selected']==crop['candidates'][0]
    receipt=call('replayed','replay','--input',output/'recovered.json')
    assert receipt['status']=='verified' and receipt['state']==final['state']
    assert hashlib.sha256(source.read_bytes()).hexdigest()==original
    assert json.loads((output/'started.json').read_text())==trace and trace['state']['reply'] is None
    checks.append('later answer locks6..12 crop, completes8..10 selection and replays without mutating inputs')
    unsure=call('unsure','reply','--input',output/'started.json','--reply','unsure')
    assert unsure['state']['status']=='complete' and unsure['state']['selected']==prediction['candidates'][0] and unsure['state']['retrieval_calls']==1
    finished=call('finished','finish','--input',output/'started.json')
    assert finished['state']['status']=='complete' and finished['state']['selected']==prediction['candidates'][0] and finished['state']['reply'] is None
    cancelled=call('cancelled','cancel','--input',output/'pending.json')
    assert cancelled['state']['status']=='cancelled'
    failed=call('failed','fail','--input',output/'pending.json','--reason','Synthetic localizer error')
    assert failed['state']['status']=='unresolved' and failed['events'][-1]['payload']['reason']=='Synthetic localizer error'
    call('failed-replay','replay','--input',output/'failed.json')
    call('duplicate-reply','reply','--input',output/'pending.json','--reply','earlier',valid=False)
    call('terminal-reply','reply','--input',output/'recovered.json','--reply','earlier',valid=False)
    call('terminal-cancel','cancel','--input',output/'recovered.json',valid=False)
    call('terminal-finish','finish','--input',output/'unsure.json',valid=False)
    checks.append('unsure/finish/cancel/recovery failure are explicit and terminal; repeated answers refuse')
    compatible=prediction|dict(candidates=[dict(start=4.,end=6.,score=.9),dict(start=8.,end=10.,score=.8),dict(start=9.,end=11.,score=.8)])
    cp=save('compatible-prediction',compatible)
    call('compatible-start','start','--prediction',cp)
    selected=call('compatible-selected','reply','--input',output/'compatible-start.json','--reply','later')
    assert selected['state']['selected']==compatible['candidates'][1] and selected['state']['retrieval_calls']==1
    # A compatible interval can still be wrong; this method has no target input
    # and consequently makes no semantic-correctness or absence assertion.
    assert 'target' not in selected['events'][0]['payload']['prediction']
    call('filter-start','start','--prediction',source,'--strategy','filter')
    filtered=call('filter-empty','reply','--input',output/'filter-start.json','--reply','later')
    assert filtered['state']['status']=='unresolved' and filtered['state']['retrieval_calls']==1
    call('budget-start','start','--prediction',source,'--max-recovery-calls','0')
    exhausted=call('budget-empty','reply','--input',output/'budget-start.json','--reply','later')
    assert exhausted['state']['status']=='unresolved' and exhausted['state']['reason']=='recovery_budget_exhausted'
    call('always-start','start','--prediction',cp,'--strategy','always_search')
    call('always-pending','reply','--input',output/'always-start.json','--reply','later')
    tied=compatible|dict(region=[6.,12.],candidates=[dict(start=10.,end=12.,score=.8)])
    tied_result=call('original-tie','recover','--input',output/'always-pending.json','--prediction',save('tie-prediction',tied))
    assert tied_result['state']['selected']==compatible['candidates'][1]
    fallback=call('failure-fallback','fail','--input',output/'always-pending.json','--reason','Synthetic error')
    assert fallback['state']['status']=='complete' and fallback['state']['selected']==compatible['candidates'][1]
    empty=call('empty-recovery','recover','--input',output/'pending.json','--prediction',save('empty-crop',crop|dict(candidates=[])))
    assert empty['state']['status']=='unresolved' and empty['state']['selected'] is None
    full=prediction|dict(candidates=[dict(start=0.,end=12.,score=1.)])
    call('full-start','start','--prediction',save('full-prediction',full),'--strategy','always_search')
    no_region=call('no-region','reply','--input',output/'full-start.json','--reply','later')
    assert no_region['state']['status']=='unresolved' and no_region['state']['reason']=='empty_recovery_region'
    checks.append('compatible selection, original tie priority, filter/no-budget/empty-region/miss and failure fallback obey bounded search')
    for field,value in [('query','different'),('video_sha256','c'*64),('checkpoint_sha256','d'*64),('duration',13.),('backend','moment_detr'),('region',[7.,12.])]:
        call('bad-'+field,'recover','--input',output/'pending.json','--prediction',save('bad-prediction-'+field,crop|{field:value}),valid=False)
    call('outside-region','recover','--input',output/'pending.json','--prediction',save('outside-prediction',crop|dict(candidates=[dict(start=4.,end=8.,score=.9)])),valid=False)
    call('privileged','start','--prediction',save('privileged-prediction',prediction|dict(target=[8,10])),valid=False)
    call('privileged-candidate','start','--prediction',save('privileged-candidate-prediction',prediction|dict(candidates=[prediction['candidates'][0]|dict(label=True)])),valid=False)
    checks.append('query/video/checkpoint/backend/duration/crop provenance and privileged fields strictly refuse')
    changed=copy.deepcopy(final);changed['events'][1]['payload']['reply']='earlier'
    call('hash-tamper','replay','--input',save('hash-tamper-input',changed),valid=False)
    changed=copy.deepcopy(final);changed['state']['selected']=dict(start=0,end=2,score=1)
    call('state-tamper','replay','--input',save('state-tamper-input',changed),valid=False)
    changed=copy.deepcopy(unsure);changed['state']['retrieval_calls']=True
    call('typed-state-tamper','replay','--input',save('typed-state-tamper-input',changed),valid=False)
    checks.append('hash and stored-state tampering including bool/int substitution refuse replay')
    def rehash(events):
        previous='0'*64
        for seq,event in enumerate(events):
            event.update(seq=seq,previous_sha256=previous)
            body={k:event[k] for k in ['seq','type','payload','previous_sha256']}
            event['sha256']=hashlib.sha256(json.dumps(body,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
            previous=event['sha256']
    changed=copy.deepcopy(trace);changed['events'][0]['payload']['prediction']['target']=[8,10];rehash(changed['events'])
    call('rehash-privileged','replay','--input',save('rehash-privileged-input',changed),valid=False)
    changed=copy.deepcopy(pending);changed['events'].append(copy.deepcopy(changed['events'][1]));rehash(changed['events'])
    call('rehash-illegal','replay','--input',save('rehash-illegal-input',changed),valid=False)
    changed=copy.deepcopy(trace);changed['request']['strategy']='filter'
    call('request-tamper','replay','--input',save('request-tamper-input',changed),valid=False)
    checks.append('rehashed privileged payloads and illegal transitions still fail; initial event binds request')
    forbidden=subprocess.run([sys.executable,'-B',str(CLI),'start','--prediction',str(output/'Confidential'/'unopened.json'),'--output',str(output/'forbidden.json')],capture_output=True,text=True)
    (output/'forbidden.log').write_text(forbidden.stdout+forbidden.stderr)
    assert forbidden.returncode and 'Confidential lexical path forbidden' in forbidden.stderr
    assert not (output/'Confidential').exists() and not (output/'forbidden.json').exists()
    existing=hashlib.sha256((output/'started.json').read_bytes()).hexdigest()
    duplicate=subprocess.run([sys.executable,'-B',str(CLI),'start','--prediction',str(source),'--output',str(output/'started.json')],capture_output=True,text=True)
    assert duplicate.returncode and hashlib.sha256((output/'started.json').read_bytes()).hexdigest()==existing
    bad_json=output/'duplicate-fields-input.json';bad_json.write_text('{"query":"one","query":"two"}')
    call('duplicate-fields','start','--prediction',bad_json,valid=False)
    checks.append('strict JSON, lexical Confidential and fresh output constraints preserve artifacts')
    probe=[sys.executable,'-B',str(Path(__file__).resolve()),'--probe-api','--output',str(output/'api-immutability.json')]
    r=subprocess.run(probe,capture_output=True,text=True,timeout=10)
    (output/'api-immutability.log').write_text(r.stdout+r.stderr)
    assert r.returncode==0,r.stdout+r.stderr
    assert json.loads((output/'api-immutability.json').read_text())['status']=='passed'
    checks.append('all seven pure APIs preserve old in-memory inputs and returned data has no mutable alias')
    result=dict(status='passed',check_count=len(checks),checks=checks,synthetic_only=True,model_calls=0,real_data_access=False)
    save('receipt',result);return result


def probe_api(output):
    sys.path.insert(0,str(ROOT/'src'))
    from clarify_video import studio_session as session
    p=dict(query='synthetic',duration=12.,video_sha256='a'*64,checkpoint_sha256='b'*64,backend='synthetic',region=[0.,12.],candidates=[dict(start=4.,end=6.,score=.9)])
    before=copy.deepcopy(p);initial=session.start(p);assert p==before
    def check_mutator(fn,old,*args):
        frozen=copy.deepcopy(old);result=fn(old,*args)
        assert result is not old and old==frozen
        session.replay(result)
        return result
    pending=check_mutator(session.respond,initial,'later')
    check_mutator(session.respond,initial,'unsure');check_mutator(session.finish,initial);check_mutator(session.cancel,initial)
    crop=p|dict(region=[6.,12.],candidates=[dict(start=8.,end=10.,score=.8)])
    frozen=copy.deepcopy(crop);complete=check_mutator(session.recover,pending,crop);assert crop==frozen
    check_mutator(session.fail_recovery,pending,'synthetic error');check_mutator(session.cancel,pending)
    state=session.replay(complete);state['selected']['start']=7
    assert complete['state']['selected']['start']==8
    p['candidates'][0]['start']=3
    assert initial['events'][0]['payload']['prediction']['candidates'][0]['start']==4
    complete['events'][0]['payload']['prediction']['query']='changed'
    assert pending['events'][0]['payload']['prediction']['query']=='synthetic'
    output.write_text(json.dumps(dict(status='passed',pure_api_inputs_unchanged=True))+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--probe-api',action='store_true')
    args=p.parse_args()
    if args.probe_api:probe_api(args.output.resolve())
    else:print(json.dumps(run(args.output.resolve()),indent=2))
