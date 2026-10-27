"""Process proof of objective diagnostics and exact frozen-selector reproduction."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
RUNNER=ROOT/'scripts/run_intent_loss_diagnostic.py'


def run(output):
    output.mkdir(parents=True,exist_ok=False)
    env=os.environ|dict(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2')
    def call(name,script,*args):
        r=subprocess.run([sys.executable,'-B',str(script),*map(str,args)],env=env,capture_output=True,text=True,timeout=60)
        (output/(name+'.log')).write_text(r.stdout+r.stderr)
        return r
    fixture=output/'loss-fixture'
    r=call('loss-fixture',RUNNER,'fixture','--output',fixture)
    assert r.returncode==0,r.stderr
    x=json.loads((fixture/'result.json').read_text())
    assert x['positive_count']==63 and x['candidate_count']==64 and x['selected_hit'] is False
    assert .9843<x['positive_probability']<.9844
    assert abs(x['cross_entropy_excess']-math.log((63+math.exp(1e-6))/63))<1e-12
    checks=['known high-positive-mass wrong-argmax case and entropy/loss arithmetic']
    span=ROOT/'scripts/run_intent_span_study.py';parent=output/'parent'
    assert call('parent-prepare',span,'fixture','--stage','capacity','--output',parent).returncode==0
    r=call('parent-execute',span,'execute','--prepared',parent,'--instruction','Synthetic QA')
    assert r.returncode==0,r.stdout+r.stderr
    prepared=output/'diagnostic'
    r=call('prepare',RUNNER,'prepare','--parent',parent,'--output',prepared)
    assert r.returncode==0,r.stderr
    r=call('execute',RUNNER,'execute','--prepared',prepared,'--instruction','Synthetic QA only')
    assert r.returncode==0,r.stdout+r.stderr
    result=json.loads((prepared/'experiment/result.json').read_text())
    assert result['selector_forwards']==16 and result['optimizer_updates']==0 and result['encoder_localizer_calls']==0
    assert result['predictions_exact'] and result['checkpoint_states_unchanged']
    assert len(result['episodes']['feedback'])==8 and len(result['episodes']['anchor'])==8
    assert len(result['logits']['feedback'])==8
    assert result['development_scored'] is False and result['confirmation_scored'] is False
    assert call('verify',RUNNER,'verify','--prepared',prepared).returncode==0
    checks+=['actual two-checkpoint inference exactly reproduces frozen predictions',
             'complete16episode/logit denominators, zero updates and unchanged checkpoint states',
             'actual scoped process, immutable ledger, cached reconstruction']
    before=(prepared/'ending.json').read_bytes()
    assert call('replay',RUNNER,'execute','--prepared',prepared,'--instruction','Synthetic QA').returncode!=0
    assert (prepared/'ending.json').read_bytes()==before
    checks.append('consumed activation refuses replay preserving receipt')
    path=prepared/'experiment/result.json';original=path.read_bytes();changed=json.loads(original);changed['selector_forwards']=15;path.write_text(json.dumps(changed))
    assert call('tamper',RUNNER,'verify','--prepared',prepared).returncode!=0
    path.write_bytes(original);checks.append('incomplete/modified diagnostic denominator refused')
    receipt=dict(status='passed',check_count=len(checks),checks=checks,synthetic_only=True,pretrained_models_loaded=False)
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path)
    print(json.dumps(run(p.parse_args().output.resolve()),indent=2))
