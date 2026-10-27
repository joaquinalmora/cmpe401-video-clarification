"""Owned generated300s pipeline; no real model imports or evaluation data.

Failure risks: future reply exposure, unsigned/recomputed index substitution,
wrong local/global coordinates, stale activation, source drift, partial work
reported complete, aggregate deadline, cancellation/parent death and orphans.
"""
import argparse
from datetime import datetime, timedelta, timezone
import json
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import time
import signal

ROOT=Path(__file__).resolve().parents[1]
CLI=ROOT/'scripts/run_long_video.py'


def run(output):
    output.mkdir(parents=True,exist_ok=False)
    checks=[]
    cutoff=(datetime.now(timezone.utc)+timedelta(minutes=12)).isoformat()

    def command(name,*arguments,success=True):
        result=subprocess.run([sys.executable,'-B',str(CLI),*map(str,arguments)],capture_output=True,text=True,
            timeout=100,env=os.environ|{'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2','MKL_NUM_THREADS':'2','VECLIB_MAXIMUM_THREADS':'2'})
        (output/(name+'.log')).write_text(result.stdout+result.stderr)
        assert (result.returncode==0)==success,result.stdout+result.stderr
        return json.loads(result.stdout) if success else result

    prepared=output/'normal'
    command('prepare','prepare','--output',prepared,'--mode','synthetic')
    result=command('execute','execute','--prepared',prepared,'--instruction','Synthetic300s functional process proof;zero model calls','--hard-stop-at',cutoff)
    assert result['status']=='complete' and result['real_model_calls']==0
    assert result['requested_windows']==2 and result['completed_windows']==2
    assert result['charged_seconds']<=900 and result['execution_seconds']<=480
    final=json.loads((prepared/'final-trace.json').read_text())
    assert final['state']['selected']['start']==240 and final['state']['calls']['claimed']==2
    verified=command('verify','verify','--prepared',prepared)
    assert verified['status']=='verified' and verified['owned_processes_alive']==0
    assert verified['real_model_calls']==0 and verified['stages']==4
    checks.append('Generated300s frames→features→locked index/plan→two physical windows→owned predictions→scripted reply→replay closes cleanly')
    command('replay-refused','execute','--prepared',prepared,'--instruction','No consumed activation reuse','--hard-stop-at',cutoff,success=False)
    checks.append('Consumed activation refuses a second execution')
    for scenario in ['fail-coarse','probe-reply']:
        bad=output/scenario
        command(scenario+'-prepare','prepare','--output',bad,'--scenario',scenario)
        command(scenario+'-execute','execute','--prepared',bad,'--instruction','Synthetic failure proof','--hard-stop-at',cutoff,success=False)
        failed=json.loads((bad/'ending.json').read_text())
        assert failed['status']=='failed' and not (bad/'index.json').exists()
        assert failed['phase_dispositions']['media']=='not_attempted'
        assert command(scenario+'-verify','verify','--prepared',bad)['owned_processes_alive']==0
    checks.append('Failed coarse stage and forbidden early reply access stop before index/media/predictions and close owned work')
    unready=output/'unready-live'
    command('deny-unready-live','prepare','--mode','live','--output',unready,success=False)
    assert not unready.exists()
    stale=output/'stale';command('stale-prepare','prepare','--output',stale)
    command('stale-execute','execute','--prepared',stale,'--instruction','Expired refusal','--hard-stop-at',(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat(),success=False)
    assert not (stale/'activation-consumed.json').exists()
    upgraded=output/'mode-upgrade';command('upgrade-prepare','prepare','--output',upgraded)
    changed=json.loads((upgraded/'manifest.json').read_text());changed['mode']='live'
    (upgraded/'manifest.json').write_text(json.dumps(changed))
    (upgraded/'manifest-freeze.json').write_text(json.dumps({'sha256':hashlib.sha256((upgraded/'manifest.json').read_bytes()).hexdigest()}))
    command('deny-mode-upgrade','execute','--prepared',upgraded,'--instruction','No synthetic to live upgrade','--hard-stop-at',cutoff,success=False)
    assert not (upgraded/'activation-consumed.json').exists()
    runtime_changed=output/'controller-runtime-mismatch'
    command('controller-runtime-prepare','prepare','--output',runtime_changed)
    altered=json.loads((runtime_changed/'manifest.json').read_text());altered['controller_version']['python']='0.0'
    (runtime_changed/'manifest.json').write_text(json.dumps(altered))
    (runtime_changed/'manifest-freeze.json').write_text(json.dumps({'sha256':hashlib.sha256((runtime_changed/'manifest.json').read_bytes()).hexdigest()}))
    command('controller-runtime-refused','execute','--prepared',runtime_changed,'--instruction','No runtime upgrade','--hard-stop-at',cutoff,success=False)
    assert not (runtime_changed/'activation-consumed.json').exists()
    fake_ready=output/'empty-readiness.json'
    fake_ready.write_text(json.dumps(dict(status='passed',source_sha256=result['source_sha256'],receipts=[])))
    command('deny-empty-readiness','prepare','--mode','live','--output',output/'empty-live','--readiness',fake_ready,success=False)
    assert not (output/'empty-live').exists()
    checks.append('Missing live readiness, stale cutoff and refrozen synthetic-to-live upgrade are refused before activation')
    limited=output/'aggregate-deadline'
    command('limited-prepare','prepare','--output',limited,'--scenario','slow-coarse','--qa-execution-seconds','1.5')
    command('limited-execute','execute','--prepared',limited,'--instruction','Synthetic lower aggregate deadline','--hard-stop-at',cutoff,success=False)
    limited_end=json.loads((limited/'ending.json').read_text())
    assert limited_end['status']=='failed' and limited_end['execution_seconds']<=1.5
    assert command('limited-verify','verify','--prepared',limited)['owned_processes_alive']==0
    stalled=output/'stalled-controller'
    command('stalled-prepare','prepare','--output',stalled,'--scenario','stall-controller','--qa-execution-seconds','1.5')
    command('stalled-execute','execute','--prepared',stalled,'--instruction','Synthetic nonresponsive controller deadline','--hard-stop-at',cutoff,success=False)
    assert json.loads((stalled/'ending.json').read_text())['execution_seconds']<=1.5
    assert command('stalled-verify','verify','--prepared',stalled)['owned_processes_alive']==0
    sys.path.insert(0,str(ROOT/'src'))
    from clarify_video import scoped_supervision as supervisor
    import psutil
    for name,signum,boot in [('cancel',signal.SIGTERM,'current'),('parent-death',signal.SIGKILL,'current'),
                              ('parent-death-missing',signal.SIGKILL,'missing'),('parent-death-mismatch',signal.SIGKILL,'mismatch')]:
        bad=output/name;command(name+'-prepare','prepare','--output',bad,'--scenario','slow-coarse')
        with (output/(name+'-execute.log')).open('x') as log:
            child=subprocess.Popen([sys.executable,'-B',str(CLI),'execute','--prepared',str(bad),
                '--instruction','Synthetic owned lifecycle proof','--hard-stop-at',cutoff,'--qa-boot-identity',boot],stdout=log,stderr=log)
            owner=supervisor.identity(psutil.Process(child.pid));stage=bad/'stages/coarse'
            until=time.monotonic()+15
            while not (stage/'launch.json').exists():
                assert child.poll() is None and time.monotonic()<until
                time.sleep(.02)
            assert supervisor.alive(owner);os.kill(owner['pid'],signum);child.wait(timeout=15)
        until=time.monotonic()+15
        while not (stage/'control.json').exists():
            assert time.monotonic()<until;time.sleep(.03)
        identities=json.loads((stage/'owned-processes.json').read_text())
        identities+=list(json.loads(p.read_text()) for p in (bad/'controllers').glob('*.json'))
        while any(supervisor.alive(item) for item in identities):
            assert time.monotonic()<until;time.sleep(.03)
        ledger=json.loads((bad/'ledger/state.json').read_text())
        assert ledger['active_stage'] is None and ledger['status']=='failed'
        assert not (bad/'index.json').exists()
        interrupted=command(name+'-closure','verify','--prepared',bad)
        assert interrupted['owned_processes_alive']==0
        if signum==signal.SIGKILL:
            assert interrupted['run_outcome']=='interrupted'
            assert interrupted['charge_bounds_seconds'][0]>=420
            assert interrupted['exact_outer_elapsed_known'] is False
            if boot in ['missing','mismatch']:
                assert interrupted['charge_bounds_seconds'][1] is None and interrupted['boot_identity_matched'] is False
                assert interrupted['cap_compliance']=='unverified'
        command(name+'-reuse-refused','execute','--prepared',bad,'--instruction','No restart','--hard-stop-at',cutoff,success=False)
    checks.append('Lower aggregate deadline, cancellation and abrupt outer-parent death stop/reap owned work; absent/mismatched boot identity suppresses unknown charge upper bounds')
    index_path,lock_path=prepared/'index.json',prepared/'index-plan-lock.json'
    index_before,lock_before=index_path.read_bytes(),lock_path.read_bytes()
    edited=json.loads(index_before);edited['index']['entries'][0]['relevance']+=.1
    index_path.write_text(json.dumps(edited));changed=json.loads(lock_before)
    changed['index_sha256']=hashlib.sha256(index_path.read_bytes()).hexdigest();lock_path.write_text(json.dumps(changed))
    command('deny-index-substitution','verify','--prepared',prepared,success=False)
    (output/'index-before-tamper.json').write_bytes(index_before);(output/'index-lock-before-tamper.json').write_bytes(lock_before)
    index_path.write_bytes(index_before);lock_path.write_bytes(lock_before)
    checks.append('Recomputed index seals cannot replace feature-derived relevance')
    ending_path=prepared/'ending.json';ending_before=ending_path.read_bytes()
    false_count=json.loads(ending_before);false_count['real_model_calls']=1
    ending_path.write_text(json.dumps(false_count))
    command('deny-false-reported-model-count','verify','--prepared',prepared,success=False)
    (output/'ending-before-count-tamper.json').write_bytes(ending_before);ending_path.write_bytes(ending_before)
    checks.append('Reported model-work alias cannot contradict reconstructed encoder/localizer accounting')
    prediction_path=prepared/'stages/retrieval-0/result.json'
    prediction=json.loads(prediction_path.read_text());prediction['prediction']['candidates'][0]['start']+=1
    (output/'prediction-before-tamper.json').write_bytes(prediction_path.read_bytes())
    prediction_path.write_text(json.dumps(prediction))
    frozen=prepared/'retrieval-0-prediction-lock.json';edited=json.loads(frozen.read_text())
    edited['result_sha256']=hashlib.sha256(prediction_path.read_bytes()).hexdigest();frozen.write_text(json.dumps(edited))
    command('deny-prediction-edit','verify','--prepared',prepared,success=False)
    checks.append('Prediction bytes and recomputed lock cannot detach the final coordinator from its actual recorded model outputs')
    receipt=dict(status='passed',checks=checks,synthetic_fixture=True,real_model_calls=0,
                 source_sha256=result['source_sha256'])
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return receipt


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    receipt=run(parser.parse_args().output.resolve())
    print(json.dumps(dict(status=receipt['status'],checks=receipt['checks'],real_model_calls=0),indent=2))
