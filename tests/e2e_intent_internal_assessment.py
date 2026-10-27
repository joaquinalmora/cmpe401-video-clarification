"""Synthetic numerical-endpoint to locked internal-assessment process check.

Failure modes: uncertified or substituted endpoints, changed source/feature
provenance, incomplete predictions, labels before the lock, fitting in either
worker, a consumed/stale activation, or hiding exposure after scoring fails.
No real study data or checkpoint is used.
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
RUNNER = ROOT / 'scripts/run_intent_internal_assessment.py'


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    env = os.environ | dict(PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='2',
                            OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2',
                            VECLIB_MAXIMUM_THREADS='2')

    def invoke(name, script, *args):
        r = subprocess.run([sys.executable, '-B', str(script), *map(str, args)],
                           env=env, capture_output=True, text=True, timeout=180)
        (output / (name + '.log')).write_text(r.stdout + r.stderr)
        return r

    def passed(name, script, *args):
        r = invoke(name, script, *args)
        assert r.returncode == 0, r.stdout + r.stderr
        return r

    def synthetic_flag(prepared,name,value):
        path=prepared/'manifest.json';m=json.loads(path.read_text());assert m['synthetic']
        m[name]=value;path.write_text(json.dumps(m,indent=2)+'\n')
        (prepared/'source-freeze.json').write_text(json.dumps(dict(manifest_sha256=hashlib.sha256(path.read_bytes()).hexdigest()),indent=2)+'\n')

    control_code=r'''
import ast,json,sys
from pathlib import Path
root=Path(sys.argv[1]);sys.path.insert(0,str(root/'src'))
def deny(event,args):
 if event=='import' and args[0].split('.')[0]=='torch':raise PermissionError('No Torch in pure cached controls')
sys.addaudithook(deny)
from clarify_video.intent_cached_controls import select_clip
assert 'torch' not in sys.modules
names={'RESPONSES','BANK_FIELDS','_validate_bank','select_clip'};forms=[]
for filename in ['intent_cached_controls.py','intent_internal_features.py']:
 found={}
 for n in ast.parse((root/'src/clarify_video'/filename).read_text()).body:
  name=n.name if isinstance(n,ast.FunctionDef) else n.targets[0].id if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) else None
  if name in names:found[name]=ast.dump(n,include_attributes=False)
 assert set(found)==names;forms.append(found)
assert forms[0]==forms[1]
bank=[dict(start=4.,end=6.,original_rank=1,original_score=.9),dict(start=0.,end=2.,original_rank=None,original_score=None),dict(start=0.,end=3.,original_rank=None,original_score=None),dict(start=8.,end=10.,original_rank=None,original_score=None)]
assert select_clip(bank,[.9,.5,.5,.2],[4.,6.],'earlier')['end']==2.
assert select_clip(bank,[.9,.5,.5,.2],[4.,6.],'later')['start']==8.
assert select_clip(bank,[.9,.5,.5,.2],[4.,6.],'overlap')['start']==4.
assert select_clip(bank[:1],[.9],[4.,6.],'earlier')['start']==4.
try:select_clip(bank,[.9,.5,.5,.2],[4.,6.],'unknown')
except ValueError:pass
else:raise AssertionError('Unknown category accepted')
try:__import__('torch')
except PermissionError:pass
else:raise AssertionError('Torch import was not actually denied')
print(json.dumps(dict(status='passed',ast_equivalent=True,ties_fallback_categories=True,torch_actually_denied=True)))
'''
    control=subprocess.run([str(ROOT/'.venv/bin/python'),'-B','-c',control_code,str(ROOT)],env=env,capture_output=True,text=True,timeout=30)
    (output/'cached-controls.log').write_text(control.stdout+control.stderr)
    assert control.returncode==0,control.stdout+control.stderr
    outside=invoke('outside-numerical-refusal',RUNNER,'prepare','--numerical',ROOT/'src','--output',output/'outside-refusal')
    assert outside.returncode!=0 and 'Implementation output required' in outside.stderr
    assert not (output/'outside-refusal').exists()

    representation = output / 'representation'
    parent = output / 'parent'
    numerical = output / 'numerical'
    span = ROOT / 'scripts/run_intent_span_study.py'
    internal = ROOT / 'scripts/run_intent_internal_study.py'
    newton = ROOT / 'scripts/run_intent_newton_stage.py'
    passed('span-prepare', span, 'fixture', '--stage', 'capacity', '--output', representation)
    passed('span-execute', span, 'execute', '--prepared', representation, '--instruction', 'Synthetic assessment QA')
    passed('parent-prepare', internal, 'fixture', '--scenario', 'certificate_failure', '--representation', representation, '--output', parent)
    assert invoke('parent-execute', internal, 'execute', '--prepared', parent, '--instruction', 'Synthetic assessment QA').returncode != 0
    passed('numerical-prepare', newton, 'prepare', '--parent', parent, '--output', numerical)
    cutoff = (datetime.now(timezone.utc) + timedelta(minutes=25)).isoformat()
    passed('numerical-execute', newton, 'execute', '--prepared', numerical,
           '--hard-stop-at', cutoff, '--instruction', 'Synthetic assessment QA')
    before = {str(p): p.read_bytes() for folder in [parent, numerical] for p in folder.rglob('*') if p.is_file()}
    checks=['pure cached controls have unchanged AST, tie/fallback/category behavior and actual Torch import denial',
            'out-of-output numerical argument refused before manifest reading']
    fresh_cutoff=lambda:(datetime.now(timezone.utc)+timedelta(minutes=15)).isoformat()
    for kind in ['source','input','model','stale']:
        case=output/('refuse-'+kind)
        passed(kind+'-prepare',RUNNER,'prepare','--numerical',numerical,'--output',case)
        if kind=='source':
            path=case/'manifest.json';m=json.loads(path.read_text());assert m['synthetic'];m['source_sha256'][str(RUNNER)]='0'*64
            path.write_text(json.dumps(m,indent=2)+'\n');(case/'source-freeze.json').write_text(json.dumps(dict(manifest_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))+'\n')
        elif kind in ['input','model']:
            path=case/'inputs'/('method-inputs.json' if kind=='input' else 'model-primary.json')
            path.write_text(path.read_text()+' ')
        deadline=(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat() if kind=='stale' else fresh_cutoff()
        assert invoke(kind+'-execute',RUNNER,'execute','--prepared',case,'--instruction','Synthetic refusal','--hard-stop-at',deadline).returncode!=0
        assert not (case/'activation-consumed.json').exists() and not (case/'assessment-exposure.json').exists()
        checks.append(kind+' tamper/staleness refused before activation or exposure')
    refused_numerical=output/'ineligible-numerical'
    passed('ineligible-numerical-prepare',newton,'prepare','--parent',parent,'--output',refused_numerical)
    synthetic_flag(refused_numerical,'qa_refuse_certificate',True)
    assert invoke('ineligible-numerical-execute',newton,'execute','--prepared',refused_numerical,'--instruction','Synthetic admission refusal','--hard-stop-at',(datetime.now(timezone.utc)+timedelta(minutes=25)).isoformat()).returncode!=0
    ineligible=output/'ineligible-assessment'
    assert invoke('ineligible-prepare',RUNNER,'prepare','--numerical',refused_numerical,'--output',ineligible).returncode!=0
    assert not ineligible.exists()
    checks.append('numerically ineligible completed parent refuses assessment admission')
    incomplete=output/'incomplete-predictions'
    passed('incomplete-prepare',RUNNER,'prepare','--numerical',numerical,'--output',incomplete)
    synthetic_flag(incomplete,'qa_failure','incomplete_predictions')
    assert invoke('incomplete-execute',RUNNER,'execute','--prepared',incomplete,'--instruction','Synthetic pre-release failure','--hard-stop-at',fresh_cutoff()).returncode!=0
    incomplete_ending=json.loads((incomplete/'ending.json').read_text())
    assert not incomplete_ending['assessment_exposed'] and not (incomplete/'prediction-lock.json').exists() and not (incomplete/'scoring').exists()
    assert not (ROOT/'outputs/intent-assessment-claims-20261026'/(hashlib.sha256((numerical/'manifest.json').read_bytes()).hexdigest()+'.json')).exists()
    checks.append('incomplete48episode prediction payload blocks lock, family claim and label release')
    prepared = output / 'assessment'
    passed('prepare', RUNNER, 'prepare', '--numerical', numerical, '--output', prepared)
    m = json.loads((prepared / 'manifest.json').read_text())
    assert m['scope'] == 'video-intent-internal-assessment-v1'
    assert len(m['holdout_sources']) == 24 and m['episodes'] == 48
    assert m['fitting_enabled'] is False
    cutoff = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
    passed('execute', RUNNER, 'execute', '--prepared', prepared,
           '--instruction', 'Synthetic assessment QA', '--hard-stop-at', cutoff)
    prediction = json.loads((prepared / 'prediction/result.json').read_text())
    assert prediction['holdout_labels_refused'] and prediction['fitting_labels_refused']
    assert prediction['readout_score_evaluations'] == 384
    assert prediction['encoder_calls'] == prediction['hidden_forwards'] == prediction['fits'] == 0
    lock = json.loads((prepared / 'prediction-lock.json').read_text())
    assert lock['episodes'] == 48 and lock['holdout_supervision_read'] is False
    ending = json.loads((prepared / 'ending.json').read_text())
    assert ending['status'] == 'complete' and ending['assessment_exposed'] is True
    score = json.loads((prepared / 'scoring/result.json').read_text())
    assert score['sources'] == 24 and score['episodes'] == 48
    assert score['development_scored'] is False and score['confirmation_scored'] is False
    passed('verify', RUNNER, 'verify', '--prepared', prepared)
    ending_before = (prepared / 'ending.json').read_bytes()
    assert invoke('replay', RUNNER, 'execute', '--prepared', prepared,
                  '--instruction', 'Synthetic', '--hard-stop-at', cutoff).returncode != 0
    assert (prepared / 'ending.json').read_bytes() == ending_before
    assert invoke('fresh-family-prepare',RUNNER,'prepare','--numerical',numerical,'--output',output/'fresh-family-replay').returncode!=0
    checks+=['complete immutable48episode prediction lock precedes label release',
             'actual label refusal and384counted readouts with no fitting/encoder imports',
             'unchanged model-free scoring and closed development/confirmation',
             'same numerical-family exposure claim blocks fresh-output retry']
    second_numerical=output/'postfailure-numerical'
    passed('second-numerical-prepare',newton,'prepare','--parent',parent,'--output',second_numerical)
    passed('second-numerical-execute',newton,'execute','--prepared',second_numerical,'--instruction','Synthetic independent family','--hard-stop-at',(datetime.now(timezone.utc)+timedelta(minutes=25)).isoformat())
    before.update({str(p):p.read_bytes() for p in second_numerical.rglob('*') if p.is_file()})
    exposed=output/'exposed-failure'
    passed('exposed-prepare',RUNNER,'prepare','--numerical',second_numerical,'--output',exposed)
    synthetic_flag(exposed,'qa_failure','post_release_failure')
    assert invoke('exposed-execute',RUNNER,'execute','--prepared',exposed,'--instruction','Synthetic post-release failure','--hard-stop-at',fresh_cutoff()).returncode!=0
    e=json.loads((exposed/'ending.json').read_text())
    assert e['assessment_exposed'] and e['status']=='execution_incomplete' and (exposed/'prediction-lock.json').exists()
    assert not (exposed/'scoring/result.json').exists()
    verification=passed('exposed-verify',RUNNER,'verify','--prepared',exposed)
    assert json.loads(verification.stdout)['status']=='exposed_analysis_incomplete'
    assert invoke('exposed-fresh-prepare',RUNNER,'prepare','--numerical',second_numerical,'--output',output/'exposed-fresh-retry').returncode!=0
    checks.append('post-release failure retains immutable predictions, records exposure and prevents fresh family retry')
    assert all(Path(p).read_bytes() == contents for p, contents in before.items())
    checks.append('single-use activation and byte-identical original/numerical parent stages')
    receipt = dict(status='passed', check_count=len(checks),checks=checks,
                   synthetic_only=True, real_data_access=False)
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--output', required=True, type=Path)
    print(json.dumps(run(p.parse_args().output.resolve()), indent=2))
