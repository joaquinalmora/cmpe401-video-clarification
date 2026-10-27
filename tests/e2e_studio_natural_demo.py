"""Synthetic prospective coordinator E2E: shared calls, four target-free policies.

Failure modes: frozen query/source drift, repeated/stale activation, hidden extra
retrievals, mislabelled policy latency, incompatible crop reuse and server leaks.
No natural metadata, real media, checkpoint or annotation file is accessed.
"""
import argparse
from datetime import datetime,timedelta,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1];CLI=ROOT/'scripts/check_studio_natural_demo.py'


def run(output):
    output.mkdir(parents=True,exist_ok=False);checks=[]
    def call(name,*args,valid=True):
        r=subprocess.run([sys.executable,'-B',str(CLI),*map(str,args)],capture_output=True,text=True,timeout=50)
        (output/(name+'.log')).write_text(r.stdout+r.stderr)
        assert (r.returncode==0)==valid,r.stdout+r.stderr
        return json.loads(r.stdout) if valid else r
    live=output/'unverified-live'
    refused=call('unverified-live','prepare','--output',live,'--mode','live',valid=False)
    assert 'readiness' in refused.stderr and not live.exists()
    checks.append('live mode refuses before selecting natural data without independent current readiness')
    prepared=output/'synthetic'
    call('prepare','prepare','--output',prepared)
    contract=json.loads((prepared/'contract.json').read_text())
    assert contract['workspace_manifest_sha256']==hashlib.sha256((prepared/'workspace/manifest.json').read_bytes()).hexdigest()
    assert contract['scripted_reply']=='later' and contract['policies']==['original','filter','recover_if_empty','always_search']
    cutoff=(datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat()
    result=call('execute','execute','--prepared',prepared,'--instruction','Synthetic coordinator E2E only','--hard-stop-at',cutoff)
    assert result['status']=='complete' and result['actual_shared_retrieval_calls']==2 and result['real_model_calls']==0
    assert result['closure']['controls']==2 and result['server_cleanup']['clean']
    assert result['query']==contract['selection']['selection']['query']
    assert result['policies']['filter']['status']=='unresolved'
    assert result['policies']['recover_if_empty']['selected']==dict(start=8.,end=10.,score=.9)
    for policy in contract['policies']:
        assert (prepared/'policy-traces'/(policy+'.json')).exists()
        assert result['policies'][policy]['replay_verified']
    assert result['actual_shared_crop_region']==[6.,12.]
    assert result['requested_retrieval_calls_by_policy']==dict(original=1,filter=1,recover_if_empty=2,always_search=2)
    assert result['independent_policy_latency_measured'] is False and result['quality_scoring'] is False
    checks.append('full generated12s prepare/execute/four replayable policies share exactlyoneinitial+onecrop and cleanclosure')
    call('replay-execute','execute','--prepared',prepared,'--instruction','No retry','--hard-stop-at',cutoff,valid=False)
    checks.append('consumed outer activation refuses repeat execution')
    for scenario in ['query','source','media','stale']:
        bad=output/('tamper-'+scenario);call(scenario+'-prepare','prepare','--output',bad)
        path=bad/'contract.json'
        if scenario=='query':
            changed=json.loads(path.read_text());changed['query']='changed query';path.write_text(json.dumps(changed))
        elif scenario=='source':
            changed=json.loads(path.read_text());changed['source_sha256'][str(CLI)]='0'*64;path.write_text(json.dumps(changed))
            (bad/'contract-freeze.json').write_text(json.dumps(dict(contract_sha256=hashlib.sha256(path.read_bytes()).hexdigest())))
        elif scenario=='media':
            with (bad/'workspace/assets/video.mp4').open('ab') as stream:stream.write(b'changed')
        when=(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat() if scenario=='stale' else cutoff
        call(scenario+'-execute','execute','--prepared',bad,'--instruction','Synthetic refusal','--hard-stop-at',when,valid=False)
        assert not (bad/'activation-consumed.json').exists() and not (bad/'workspace/sessions').exists()
    checks.append('query/source-contract/media tampering and stale cutoff refuse before workers and outer activation')
    sys.path[:0]=[str(ROOT/'scripts')]
    from check_studio_natural_demo import outer_source_bindings
    fake_proof=output/'fake-coordinator-receipt.json';fake_proof.write_text(json.dumps(dict(status='passed',synthetic_only=True,source_sha256={})))
    from check_studio_natural_demo import SELECTOR_RECEIPT,REGRESSION_RECEIPT
    ready=dict(scope='video-studio-natural-readiness-v1',source_sha256=outer_source_bindings(),selector_receipt=dict(path=str(SELECTOR_RECEIPT),sha256=hashlib.sha256(SELECTOR_RECEIPT.read_bytes()).hexdigest()),regressions_receipt=dict(path=str(REGRESSION_RECEIPT),sha256=hashlib.sha256(REGRESSION_RECEIPT.read_bytes()).hexdigest()),coordinator_receipt=dict(path=str(fake_proof),sha256=hashlib.sha256(fake_proof.read_bytes()).hexdigest()))
    ready_path=output/'bad-readiness.json';ready_path.write_text(json.dumps(ready))
    not_prepared=output/'bad-ready-live';refused=call('bad-readiness-live','prepare','--mode','live','--output',not_prepared,'--readiness',ready_path,valid=False)
    assert 'Source-bound synthetic coordinator E2E required' in refused.stderr and not not_prepared.exists()
    checks.append('a passed boolean with an unbound coordinator receipt cannot authorize live natural selection')
    final=dict(status='passed',check_count=len(checks),checks=checks,synthetic_only=True,real_model_calls=0,actual_natural_inputs_read=False,source_sha256=outer_source_bindings())
    (output/'receipt.json').write_text(json.dumps(final,indent=2)+'\n');return final


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    print(json.dumps(run(p.parse_args().output.resolve()),indent=2))
