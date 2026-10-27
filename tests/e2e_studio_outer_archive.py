"""Copied synthetic closed studio + outer memo archive; no real inputs or models.

Failures considered: unbound outer workspace/memo/activation, source conflicts,
changed input bytes, drift in extra working sources and execution of extra code.
"""
import argparse
import base64
import time
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1];CLI=ROOT/'scripts/verify_studio_archive.py'
SNAPSHOT=ROOT/'outputs/video-studio-operational-main-20261026/frozen-source'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path,value):path.write_text(json.dumps(value,indent=2)+'\n')


def run(output):
    output.mkdir(parents=True,exist_ok=False);checks=[]
    project=output/'course/video-clarification';shutil.copytree(SNAPSHOT,project);(project/'.venv').symlink_to(ROOT/'.venv',target_is_directory=True)
    # Only the copied fixture coordinator changes its scripted answer; the
    # studio runtime/model/session sources remain byte-identical snapshots.
    fixture_script=project/'scripts/check_video_studio_pipeline.py'
    fixture_script.write_text(fixture_script.read_text().replace("'overlap'","'later'"))
    outer=project/'outputs/outer';outer.mkdir(parents=True);prepared=outer/'workspace'
    pipeline=subprocess.run([sys.executable,'-B',str(project/'scripts/check_video_studio_pipeline.py'),'--mode','synthetic','--output',str(prepared)],capture_output=True,text=True,timeout=90,env=os.environ|dict(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2'))
    (output/'pipeline.log').write_text(pipeline.stdout+pipeline.stderr);assert pipeline.returncode==0,pipeline.stdout+pipeline.stderr
    memo=project/'docs/video-studio-natural-20261026.md';memo.write_text('Synthetic outer memo; no natural data.\n')
    extra=project/'scripts/never-import-this.py';extra.write_text("raise AssertionError('extra archive sources must never execute')\n")
    opaque=outer/'opaque-input.bin';opaque.write_bytes(b'not JSON; hash only; no annotations')
    m=json.loads((prepared/'manifest.json').read_text())
    contract=dict(scope='video-studio-natural-demo-v1',mode='synthetic',workspace=str(prepared),workspace_manifest_sha256=sha(prepared/'manifest.json'),
                  query='A light flashes in the center of the screen.',scripted_reply='later',policies=['original','filter','recover_if_empty','always_search'],max_initial_calls=1,max_shared_recovery_calls=1,
                  source_sha256=m['source_sha256']|{str(memo):sha(memo),str(extra):sha(extra)},input_sha256={str(prepared/'manifest.json'):sha(prepared/'manifest.json'),str(prepared/'source-freeze.json'):sha(prepared/'source-freeze.json'),str(opaque):sha(opaque)},
                  seconds_cap=600,qa_debit_seconds=180,report_reserve_seconds=120,worker_seconds_cap=300,stage_seconds_cap=150,cpu_threads=2,memory_bytes=3000000000,annotation_targets_read=False,quality_scoring=False,no_redraw=True)
    contract_path=outer/'contract.json';save(contract_path,contract);save(outer/'contract-freeze.json',dict(contract_sha256=sha(contract_path)))
    # Synthetic autoactivation has no outer SHA. The fixture adds a bound memo
    # only, preserving all original stage config/activation/source bindings.
    plan_path=prepared/'ledger/plan.json';plan=json.loads(plan_path.read_text());plan.update(research_memo=str(memo.relative_to(project.parent)),research_memo_sha256=sha(memo));save(plan_path,plan)
    state_path=prepared/'ledger/state.json';state=json.loads(state_path.read_text());state['plan_sha256']=sha(plan_path);save(state_path,state)
    def command(name,*args,valid=True):
        r=subprocess.run([sys.executable,'-B',str(CLI),*map(str,args)],capture_output=True,text=True,timeout=30)
        (output/(name+'.log')).write_text(r.stdout+r.stderr);assert (r.returncode==0)==valid,r.stdout+r.stderr
        return json.loads(r.stdout) if valid else r
    command('freeze','freeze','--prepared',prepared,'--outer-contract',contract_path)
    verified=command('verify','verify','--prepared',prepared,'--outer-contract',contract_path)
    assert verified['status']=='verified' and verified['outer_contract']['verified'] and verified['outer_contract']['archived_additional_sources']==2
    assert verified['outer_contract']['working_tree_drift_count']==0
    checks.append('closed synthetic autoactivation accepts separately bound outer memo and archives extra text without executing it')
    original_contract=contract_path.read_bytes();freeze_path=outer/'contract-freeze.json';original_freeze=freeze_path.read_bytes()
    extra.write_text(extra.read_text()+'# current working drift only\n')
    drift=command('drift','verify','--prepared',prepared,'--outer-contract',contract_path)
    assert drift['outer_contract']['working_tree_drift_count']==1 and drift['working_tree_drift_count']==0
    assert drift['outer_contract']['extra_modules_loaded'] is False
    command('without-outer-authority','verify','--prepared',prepared,valid=False)
    checks.append('extra working-source drift is reported but archived bytes and exact outer memo remain authoritative')
    def contract_fault(name,mutate):
        changed=json.loads(original_contract);mutate(changed);save(contract_path,changed);save(freeze_path,dict(contract_sha256=sha(contract_path)))
        refusal=command(name,'verify','--prepared',prepared,'--outer-contract',contract_path,valid=False)
        (output/(name+'-preserved.json')).write_bytes(contract_path.read_bytes());contract_path.write_bytes(original_contract);freeze_path.write_bytes(original_freeze)
        return refusal
    contract_fault('wrong-workspace',lambda c:c.update(workspace_manifest_sha256='0'*64))
    actual_query=contract_fault('wrong-actual-query',lambda c:c.update(query='Different query than the actual session'))
    assert 'Actual session query differs from outer contract' in actual_query.stderr
    contract_fault('wrong-reply',lambda c:c.update(scripted_reply='earlier'))
    contract_fault('conflicting-source',lambda c:c['source_sha256'].update({next(iter(m['source_sha256'])):'0'*64}))
    contract_path.write_bytes(original_contract+b' ')
    command('wrong-contract-freeze','verify','--prepared',prepared,'--outer-contract',contract_path,valid=False)
    (output/'wrong-contract-freeze-preserved.json').write_bytes(contract_path.read_bytes());contract_path.write_bytes(original_contract)
    checks.append('workspace/reply/source conflicts and raw contract-freeze tampering refuse')
    original_input=opaque.read_bytes();opaque.write_bytes(original_input+b' changed')
    command('opaque-input-change','verify','--prepared',prepared,'--outer-contract',contract_path,valid=False)
    (output/'opaque-input-change-preserved.bin').write_bytes(opaque.read_bytes());opaque.write_bytes(original_input)
    checks.append('opaque outer inputs retain exact byte bindings without being parsed')
    original_plan=plan_path.read_bytes();original_state=state_path.read_bytes();bad_plan=json.loads(original_plan);bad_plan['research_memo']=str(extra.relative_to(project.parent));bad_plan['research_memo_sha256']=sha(extra);save(plan_path,bad_plan)
    bad_state=json.loads(original_state);bad_state['plan_sha256']=sha(plan_path);save(state_path,bad_state)
    denied=command('arbitrary-memo','verify','--prepared',prepared,'--outer-contract',contract_path,valid=False)
    assert 'Only the bound natural protocol' in denied.stderr
    (output/'arbitrary-memo-preserved.json').write_bytes(plan_path.read_bytes());plan_path.write_bytes(original_plan);state_path.write_bytes(original_state)
    activation=prepared/'activation-consumed.json';original_activation=activation.read_bytes();bad_activation=json.loads(original_activation);bad_activation['outer_contract_sha256']='0'*64;save(activation,bad_activation)
    denied=command('wrong-activation','verify','--prepared',prepared,'--outer-contract',contract_path,valid=False)
    assert 'Activation/ledger outer contract binding differs' in denied.stderr
    (output/'wrong-activation-preserved.json').write_bytes(activation.read_bytes());activation.write_bytes(original_activation)
    checks.append('arbitrary additional memo and inconsistent activation outer binding refuse')
    forbidden=command('forbidden-outer','verify','--prepared',prepared,'--outer-contract',outer/'Confidential'/'unopened.json',valid=False)
    assert 'Confidential lexical path forbidden' in forbidden.stderr and not (outer/'Confidential').exists()
    archived=outer/'frozen-outer-source/docs/video-studio-natural-20261026.md';archived_original=archived.read_bytes();archived.write_bytes(archived_original+b'corrupted\n')
    denied=command('outer-archive-corruption','verify','--prepared',prepared,'--outer-contract',contract_path,valid=False)
    assert 'Archived outer source hash differs' in denied.stderr
    (output/'corrupt-outer-source-preserved.md').write_bytes(archived.read_bytes());archived.write_bytes(archived_original)
    checks.append('lexical Confidential outer paths and changed additional source archives refuse')
    index_path=outer/'frozen-outer-source-index.json';saved_index=output/'saved-outer-index.json';index_path.rename(saved_index);index_path.symlink_to('/tmp/never-opened-studio-outer-index.json')
    denied=command('foreign-index-symlink','verify','--prepared',prepared,'--outer-contract',contract_path,valid=False)
    assert 'Implementation outputs only' in denied.stderr
    index_path.unlink();saved_index.rename(index_path)
    checks.append('outer metadata symlinks are scope-checked before any read')
    with (output/'owned-server.log').open('w') as log:
        server=subprocess.Popen([sys.executable,'-B',str(project/'scripts/video_studio.py'),'serve','--prepared',str(prepared),'--transport','stdio'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,text=True)
        try:
            assert json.loads(server.stdout.readline())['transport']=='stdio'
            def http(path,body=None):
                frame=dict(method='GET' if body is None else 'POST',path=path,headers={'Content-Type':'application/json'},body_base64='' if body is None else base64.b64encode(json.dumps(body).encode()).decode())
                server.stdin.write(json.dumps(frame)+'\n');server.stdin.flush();response=json.loads(server.stdout.readline());assert response['status']<400,response
                return json.loads(base64.b64decode(response['body_base64']))
            session=http('/api/search',dict(query=contract['query'],strategy='filter'));until=time.time()+15
            while http('/api/session/'+session['id'])['status']!='awaiting_reply':
                assert time.time()<until;time.sleep(.02)
            denied=command('owned-process-alive','verify','--prepared',prepared,'--outer-contract',contract_path,valid=False)
            assert 'Owned process is still alive' in denied.stderr
            http('/api/session/'+session['id']+'/finish',{})
        finally:server.stdin.close();server.wait(timeout=15)
    exceeded=command('after-owned-closure','verify','--prepared',prepared,'--outer-contract',contract_path,valid=False)
    assert 'Actual operations exceed fixed outer call budget' in exceeded.stderr
    checks.append('genuine live owner refuses; extra initial session remains outside fixed outer call budget after shutdown')
    final=dict(status='passed',check_count=len(checks),checks=checks,synthetic_only=True,real_model_calls=0)
    save(output/'receipt.json',final);return final


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    print(json.dumps(run(p.parse_args().output.resolve()),indent=2))
