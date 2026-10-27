"""Repeatable synthetic checkpoint-to-numerical-stage process checks.

Failure modes: changed parent bytes, feature/source mismatch, target access,
reuse of a consumed activation, stale execution windows, incomplete numerical
certificates, altered geometry, and an accidental scoring/prediction release.
The original frozen pipeline creates the synthetic parent checkpoint.
"""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / 'scripts/run_intent_newton_stage.py'


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    env = os.environ | dict(PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='2',
                            OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2',
                            VECLIB_MAXIMUM_THREADS='2')
    checks = []

    def invoke(name, script, *args):
        r = subprocess.run([sys.executable, '-B', str(script), *map(str, args)],
                           env=env, capture_output=True, text=True, timeout=180)
        (output / (name + '.log')).write_text(r.stdout + r.stderr)
        return r

    span = ROOT / 'scripts/run_intent_span_study.py'
    internal = ROOT / 'scripts/run_intent_internal_study.py'
    representation = output / 'representation'
    r = invoke('span-prepare', span, 'fixture', '--stage', 'capacity', '--output', representation)
    assert r.returncode == 0, r.stdout + r.stderr
    r = invoke('span-execute', span, 'execute', '--prepared', representation, '--instruction', 'Synthetic numerical-stage QA')
    assert r.returncode == 0, r.stdout + r.stderr
    parent = output / 'parent'
    r = invoke('parent-prepare', internal, 'fixture', '--scenario', 'certificate_failure',
               '--representation', representation, '--output', parent)
    assert r.returncode == 0, r.stdout + r.stderr
    r = invoke('parent-execute', internal, 'execute', '--prepared', parent,
               '--instruction', 'Synthetic numerical-stage QA')
    assert r.returncode != 0
    assert json.loads((parent / 'ending.json').read_text())['status'] == 'optimization_incomplete'
    parent_before = {str(p): p.read_bytes() for p in parent.rglob('*') if p.is_file()}
    prepared = output / 'newton'
    r = invoke('prepare', RUNNER, 'prepare', '--parent', parent, '--output', prepared)
    assert r.returncode == 0, r.stdout + r.stderr
    manifest = json.loads((prepared / 'manifest.json').read_text())
    assert manifest['scope'] == 'video-intent-internal-newton-v1'
    assert len(manifest['fit_sources']) == 70 and manifest['fit_episodes'] == 140
    assert manifest['learners'] == ['primary', 'answer_blind']
    assert manifest['scoring_enabled'] is False
    checks.append('new frozen stage selects the same 70 fitting sources and only two incomplete readouts')
    expired = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    r = invoke('expired', RUNNER, 'execute', '--prepared', prepared,
               '--instruction', 'Synthetic', '--hard-stop-at', expired)
    assert r.returncode != 0 and not (prepared / 'activation-consumed.json').exists()
    checks.append('expired cutoff refused before activation consumption')
    cutoff = (datetime.now(timezone.utc) + timedelta(minutes=25)).isoformat()
    r = invoke('execute', RUNNER, 'execute', '--prepared', prepared,
               '--instruction', 'Synthetic numerical-only QA', '--hard-stop-at', cutoff)
    assert r.returncode == 0, r.stdout + r.stderr
    result = json.loads((prepared / 'optimization/result.json').read_text())
    ending = json.loads((prepared / 'ending.json').read_text())
    assert ending['status'] == 'complete' and result['outcome'] == 'certified_fitting_only'
    assert result['holdout_labels_refused'] and result['geometry_reused']
    assert result['feature_extractions'] == result['hidden_forwards'] == 0
    assert result['fit_sources'] == 70 and result['fit_episodes'] == 140
    assert set(result['fits']) == {'primary', 'answer_blind'}
    assert all(v['certificate']['adequate'] for v in result['fits'].values())
    assert result['geometry_certificate']['adequate']
    assert not (prepared / 'scoring').exists() and not (prepared / 'prediction-lock.json').exists()
    assert ending['holdout_labels_opened'] is False
    assert invoke('verify', RUNNER, 'verify', '--prepared', prepared).returncode == 0
    checks += ['fitting-only worker denies actual holdout-label access',
               'both readouts certify; existing geometry reused and independently recertified',
               'no feature re-extraction, predictions, scoring or outcome release']
    before = (prepared / 'ending.json').read_bytes()
    r = invoke('replay', RUNNER, 'execute', '--prepared', prepared,
               '--instruction', 'Synthetic', '--hard-stop-at', cutoff)
    assert r.returncode != 0 and (prepared / 'ending.json').read_bytes() == before
    checks.append('single-use numerical-stage activation cannot be reset or replayed')
    assert all(Path(p).read_bytes() == contents for p, contents in parent_before.items())
    checks.append('all parent checkpoint bytes preserved')
    tampered=output/'changed-start'
    r=invoke('changed-start-prepare',RUNNER,'prepare','--parent',parent,'--output',tampered)
    assert r.returncode==0,r.stdout+r.stderr
    changed_manifest=json.loads((tampered/'manifest.json').read_text())
    start=Path(changed_manifest['model_paths']['primary'])
    start.write_bytes(start.read_bytes()+b' ')
    r=invoke('changed-start-execute',RUNNER,'execute','--prepared',tampered,
             '--instruction','Synthetic','--hard-stop-at',cutoff)
    assert r.returncode!=0 and not (tampered/'activation-consumed.json').exists()
    checks.append('changed hash-bound warmstart refused before activation consumption')
    refusal=output/'certificate-refusal'
    r=invoke('refusal-prepare',RUNNER,'prepare','--parent',parent,'--output',refusal)
    assert r.returncode==0,r.stdout+r.stderr
    changed_manifest=json.loads((refusal/'manifest.json').read_text())
    assert changed_manifest['synthetic'] is True
    changed_manifest['qa_refuse_certificate']=True
    (refusal/'manifest.json').write_text(json.dumps(changed_manifest,indent=2)+'\n')
    (refusal/'source-freeze.json').write_text(json.dumps(dict(manifest_sha256=hashlib.sha256((refusal/'manifest.json').read_bytes()).hexdigest()))+'\n')
    r=invoke('refusal-execute',RUNNER,'execute','--prepared',refusal,
             '--instruction','Synthetic refusal only','--hard-stop-at',cutoff)
    assert r.returncode!=0
    refusal_end=json.loads((refusal/'ending.json').read_text())
    refusal_result=json.loads((refusal/'optimization/result.json').read_text())
    assert refusal_end['status']=='optimization_incomplete' and refusal_result['outcome']=='optimization_incomplete'
    assert refusal_result['injected_certificate_refusal'] and refusal_end['holdout_labels_opened'] is False
    assert not (refusal/'scoring').exists() and not (refusal/'prediction-lock.json').exists()
    assert invoke('refusal-verify',RUNNER,'verify','--prepared',refusal).returncode==0
    checks.append('synthetic certificate admission refusal preserves fitting-only boundary')
    changed=prepared/'optimization/result.json';contents=changed.read_bytes();value=json.loads(contents)
    value['fits']['primary']['weights'][0][0]+=1.
    changed.write_text(json.dumps(value))
    assert invoke('changed-result-verify',RUNNER,'verify','--prepared',prepared).returncode!=0
    changed.write_bytes(contents)
    checks.append('changed fitted endpoint cannot bypass result hash lock')
    paths=[prepared/'optimization/result.json',prepared/'optimization/model-primary.json',prepared/'result-lock.json',prepared/'ending.json']
    originals={path:path.read_bytes() for path in paths}
    value=json.loads(paths[0].read_text());value['fits']['primary']['objective_history'][0]+=.25
    value['fits']['primary']['solvermetadata']['starting_objective']+=.25
    paths[0].write_text(json.dumps(value));paths[1].write_text(json.dumps(value['fits']['primary']))
    result_lock=json.loads(paths[2].read_text());result_lock['result_sha256']=hashlib.sha256(paths[0].read_bytes()).hexdigest()
    result_lock['model_sha256']['primary']=hashlib.sha256(paths[1].read_bytes()).hexdigest();paths[2].write_text(json.dumps(result_lock))
    rebound_ending=json.loads(paths[3].read_text());rebound_ending['result_sha256']=result_lock['result_sha256']
    rebound_ending['result_lock_sha256']=hashlib.sha256(paths[2].read_bytes()).hexdigest();paths[3].write_text(json.dumps(rebound_ending))
    assert invoke('forged-initial-objective',RUNNER,'verify','--prepared',prepared).returncode!=0
    for path,contents in originals.items():path.write_bytes(contents)
    checks.append('initial objective is independently checked against fixed old weights even after outer hash rebinding')
    for phase in ['input_geometry','primary']:
        case=output/('phase-timeout-'+phase)
        r=invoke(phase+'-timeout-prepare',RUNNER,'prepare','--parent',parent,'--output',case)
        assert r.returncode==0,r.stdout+r.stderr
        timeout_manifest=json.loads((case/'manifest.json').read_text());timeout_manifest['qa_timeout_phase']=phase
        (case/'manifest.json').write_text(json.dumps(timeout_manifest,indent=2)+'\n')
        (case/'source-freeze.json').write_text(json.dumps(dict(manifest_sha256=hashlib.sha256((case/'manifest.json').read_bytes()).hexdigest()))+'\n')
        r=invoke(phase+'-timeout-execute',RUNNER,'execute','--prepared',case,
                 '--instruction','Synthetic phase-timer QA','--hard-stop-at',cutoff)
        assert r.returncode!=0
        timeout_end=json.loads((case/'ending.json').read_text())
        assert timeout_end['status']=='execution_incomplete' and timeout_end['holdout_labels_opened'] is False
        assert timeout_end['optimization_control']['termination_reason']==('input_geometry_wall_limit' if phase=='input_geometry' else 'fit_primary_wall_limit')
        assert timeout_end['optimization_control']['cleanup']['clean']
        assert not (case/'optimization/result.json').exists() and not (case/'scoring').exists()
        checks.append(phase+' wall limit is actively enforced by scoped supervisor before an endpoint can return')
    receipt = dict(status='passed', checks=checks, check_count=len(checks),
                   synthetic_only=True, real_data_access=False)
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--output', required=True, type=Path)
    print(json.dumps(run(p.parse_args().output.resolve()), indent=2))
