"""Process E2E: copied synthetic closed studio, never real model execution.

Failures considered: working source drift invalidating historical proof, archive
corruption, unbound requests/seals, foreign paths, live owners and failed-ledger
misrepresentation. The preserved source snapshot supplies the faithful runtime.
"""
import argparse
import base64
import time
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
CLI=ROOT/'scripts/verify_studio_archive.py'
SNAPSHOT=ROOT/'outputs/video-studio-operational-main-20261026/frozen-source'


def run(output):
    output.mkdir(parents=True,exist_ok=False);checks=[]
    copied=output/'course/video-clarification';shutil.copytree(SNAPSHOT,copied)
    (copied/'.venv').symlink_to(ROOT/'.venv',target_is_directory=True)
    prepared=copied/'outputs/run'
    cmd=[sys.executable,'-B',str(copied/'scripts/check_video_studio_pipeline.py'),'--mode','synthetic','--output',str(prepared)]
    r=subprocess.run(cmd,capture_output=True,text=True,timeout=90,env=os.environ|dict(PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='2',OMP_NUM_THREADS='2'))
    (output/'pipeline.log').write_text(r.stdout+r.stderr);assert r.returncode==0,r.stdout+r.stderr
    def command(name,*args,valid=True):
        r=subprocess.run([sys.executable,'-B',str(CLI),*map(str,args)],capture_output=True,text=True,timeout=30)
        (output/(name+'.log')).write_text(r.stdout+r.stderr)
        assert (r.returncode==0)==valid,r.stdout+r.stderr
        return json.loads(r.stdout) if valid else r
    # Create a genuine studio-owned session, not an invented PID in a claim.
    with (output/'live-owner-server.log').open('w') as log:
        server=subprocess.Popen([sys.executable,'-B',str(copied/'scripts/video_studio.py'),'serve','--prepared',str(prepared),'--transport','stdio'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,text=True)
        try:
            assert json.loads(server.stdout.readline())['transport']=='stdio'
            def http(path,body=None):
                frame=dict(method='GET' if body is None else 'POST',path=path,headers={'Content-Type':'application/json'},body_base64='' if body is None else base64.b64encode(json.dumps(body).encode()).decode())
                server.stdin.write(json.dumps(frame)+'\n');server.stdin.flush();response=json.loads(server.stdout.readline())
                assert response['status']<400,response
                return json.loads(base64.b64decode(response['body_base64']))
            session=http('/api/search',dict(query='Owned synthetic archive liveness check',strategy='filter'))
            until=time.time()+15
            while True:
                settled=http('/api/session/'+session['id'])
                if settled['status']=='awaiting_reply':break
                assert time.time()<until;time.sleep(.02)
            refusal=command('live-owner-refusal','freeze','--prepared',prepared,valid=False)
            assert 'Owned process is still alive' in refusal.stderr
            assert not (prepared/'frozen-source').exists()
            terminal=http('/api/session/'+session['id']+'/reply',dict(reply='earlier'))
            assert terminal['status']=='unresolved'
        finally:
            server.stdin.close();server.wait(timeout=15)
    checks.append('genuine owned live studio parent refuses archival before source copy')
    command('freeze','freeze','--prepared',prepared)
    verified=command('verify','verify','--prepared',prepared)
    assert verified['status']=='verified' and verified['run_outcome']=='complete'
    assert verified['working_tree_drift_count']==0 and verified['trace_versions']>=3
    assert verified['unresolved_sessions']==1 and verified['operational_completion_is_quality_success'] is False
    checks.append('idle complete-worker run with an unresolved filter result completes operationally without a quality-success claim')
    checks.append('faithful copied synthetic pipeline freezes and verifies historical closure without models')
    snapshot_files={str(p.relative_to(prepared/'frozen-source')) for p in (prepared/'frozen-source').rglob('*')}
    clean_env=dict(os.environ);clean_env.pop('PYTHONDONTWRITEBYTECODE',None)
    no_bytecode=subprocess.run([sys.executable,str(CLI),'verify','--prepared',str(prepared)],capture_output=True,text=True,timeout=30,env=clean_env)
    (output/'read-only-without-B.log').write_text(no_bytecode.stdout+no_bytecode.stderr)
    assert no_bytecode.returncode==0,no_bytecode.stderr
    assert snapshot_files=={str(p.relative_to(prepared/'frozen-source')) for p in (prepared/'frozen-source').rglob('*')}
    checks.append('verification leaves snapshot bytes and inventory untouched even without Python-B')
    source=copied/'tests/e2e_studio_browser.mjs';source.write_text(source.read_text()+'\n// synthetic working-tree drift\n')
    drift=command('drift','verify','--prepared',prepared)
    assert drift['status']=='verified' and drift['working_tree_drift_count']==1
    strict=subprocess.run([sys.executable,'-B',str(copied/'scripts/video_studio.py'),'verify','--prepared',str(prepared)],capture_output=True,text=True,timeout=10)
    (output/'strict-working-runtime.log').write_text(strict.stdout+strict.stderr);assert strict.returncode!=0
    checks.append('archive proof survives exactly one source drift while strict active-runtime verification refuses')
    # An alternate snapshot is authoritative even with no convenience index.
    alternative=output/'alternate-snapshot';shutil.copytree(prepared/'frozen-source',alternative)
    index=prepared/'frozen-source-index.json';saved_index=output/'saved-source-index.json';index.rename(saved_index)
    no_index=command('no-index','verify','--prepared',prepared,'--sources',alternative)
    assert no_index['status']=='verified' and not no_index['archive_index_present']
    saved_index.rename(index)
    checks.append('manifest-authoritative custom source snapshot verifies without convenience index')
    result_path=next((prepared/'sessions').glob('*/initial/result.json'));original=result_path.read_bytes()
    result_path.write_bytes(original+b' ')
    command('corrupt-artifact','verify','--prepared',prepared,valid=False)
    (output/'corrupted-result-preserved.json').write_bytes(result_path.read_bytes());result_path.write_bytes(original)
    checks.append('sealed artifact byte corruption refuses independently of archived code')
    ledger=prepared/'ledger/state.json';original_state=ledger.read_bytes();failed=json.loads(original_state);failed['status']='failed';ledger.write_text(json.dumps(failed))
    failure=command('failed-ledger','verify','--prepared',prepared)
    assert failure['status']=='verified' and failure['run_outcome']=='failed_or_incomplete' and failure['ledger_status']=='failed'
    (output/'failed-ledger-preserved.json').write_bytes(ledger.read_bytes());ledger.write_bytes(original_state)
    checks.append('closed failed ledger stays failed despite otherwise complete artifacts')
    active=json.loads(original_state);active['active_stage']={'synthetic_fault':'active'};ledger.write_text(json.dumps(active))
    command('active-ledger','freeze','--prepared',prepared,valid=False)
    (output/'active-ledger-preserved.json').write_bytes(ledger.read_bytes());ledger.write_bytes(original_state)
    forbidden=command('forbidden','verify','--prepared',output/'Confidential'/'unopened',valid=False)
    assert 'Confidential lexical path forbidden' in forbidden.stderr and not (output/'Confidential').exists()
    checks.append('active ledger and lexical Confidential paths refuse without traversal')
    archived=prepared/'frozen-source/src/clarify_video/studio_session.py';archived.write_text(archived.read_text()+'\n# synthetic corruption\n')
    command('corrupt-archive','verify','--prepared',prepared,valid=False)
    checks.append('corrupted archived engine refuses before source import')
    result=dict(status='passed',checks=checks,check_count=len(checks),synthetic_only=True,real_model_calls=0)
    (output/'receipt.json').write_text(json.dumps(result,indent=2)+'\n');return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    print(json.dumps(run(p.parse_args().output.resolve()),indent=2))
