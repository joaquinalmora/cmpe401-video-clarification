"""Process checks of shared conditional linear-readout feasibility and witness verification."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
RUNNER=ROOT/'scripts/run_intent_readout_probe.py'


def run(output):
    output.mkdir(parents=True,exist_ok=False)
    env=os.environ|dict(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2')
    checks=[]
    def invoke(name,script,*args,python=sys.executable):
        r=subprocess.run([str(python),'-B',str(script),*map(str,args)],capture_output=True,text=True,env=env,timeout=90)
        (output/(name+'.log')).write_text(r.stdout+r.stderr);return r
    for scenario,classification in [('feasible','verified_witness'),('anchor','condition_infeasible'),('identical','condition_infeasible'),('timeout','solver_limit_no_certificate')]:
        case=output/scenario
        r=invoke(scenario,RUNNER,'fixture','--scenario',scenario,'--output',case,python=ROOT/'.venv/bin/python')
        assert r.returncode==0,r.stdout+r.stderr
        value=json.loads((case/'result.json').read_text())
        assert value['classification']==classification,value
        assert value['solver_options']['threads']==2 and value['solver_options']['parallel']=='off'
        if scenario=='feasible':
            assert abs(value['l1_norm']-2)<1e-7 and value['minimum_margin_float32']>=.99
        checks.append(scenario+' correctly classified with fixed native solver thread controls')
    parent=output/'parent';span=ROOT/'scripts/run_intent_span_study.py'
    assert invoke('parent-prepare',span,'fixture','--stage','capacity','--output',parent).returncode==0
    r=invoke('parent-execute',span,'execute','--prepared',parent,'--instruction','Synthetic readout QA')
    assert r.returncode==0,r.stdout+r.stderr
    case=output/'probe'
    assert invoke('prepare',RUNNER,'prepare','--parent',parent,'--output',case).returncode==0
    r=invoke('execute',RUNNER,'execute','--prepared',case,'--instruction','Synthetic only')
    assert r.returncode==0,r.stdout+r.stderr
    result=json.loads((case/'experiment/result.json').read_text())
    assert result['representation_unchanged'] and result['old_predictions_exact']
    assert result['solver_calls']==1 and result['sgd_updates']==0 and result['hidden_forwards']==4
    assert result['source_count']==4 and result['episode_count']==8 and result['answer_vectors']==3
    assert result['development_scored'] is False and result['confirmation_scored'] is False
    assert invoke('verify',RUNNER,'verify','--prepared',case).returncode==0
    checks+=['actual frozen hidden extraction, same-checkpoint reproduction and one shared readout solve',
             'all four source/eight episode denominators and no SGD/development/confirmation',
             'independent numerical witness reconstruction or retained solver non-certificate status']
    before=(case/'ending.json').read_bytes()
    assert invoke('replay',RUNNER,'execute','--prepared',case,'--instruction','Synthetic').returncode!=0
    assert (case/'ending.json').read_bytes()==before
    checks.append('single-use activation replay refused')
    receipt=dict(status='passed',check_count=len(checks),checks=checks,synthetic_only=True,pretrained_models_loaded=False)
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path)
    print(json.dumps(run(p.parse_args().output.resolve()),indent=2))
