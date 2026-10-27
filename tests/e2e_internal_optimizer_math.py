"""Synthetic process fixtures for the fixed 70-source internal-study optimizer."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
MODULE=ROOT/'src/clarify_video/intent_internal_optimizer.py'


def run(output):
    output.mkdir(parents=True,exist_ok=False)
    env=os.environ|dict(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2')
    checks=[];values={}
    for scenario in ['large_uniform','conditional','blind','geometry','timeout']:
        r=subprocess.run([sys.executable,'-B',str(MODULE),'--fixture',scenario],capture_output=True,text=True,env=env,timeout=40)
        (output/(scenario+'.log')).write_text(r.stdout+r.stderr);assert r.returncode==0,r.stderr
        value=json.loads(r.stdout);values[scenario]=value
        (output/(scenario+'.json')).write_text(json.dumps(value,indent=2)+'\n')
        cert=value['certificate'];assert cert['numerical_allowance_justified']
        assert value['fixture_episode_count']==140 and value['fixture_source_count']==70
        if scenario in ['large_uniform','blind']:
            assert abs(cert['decimal_objective']-math.log(2))<1e-8 and cert['adequate']
            assert cert['lower_bound']<=math.log(2)<=cert['objective_upper_bound']+1e-14
        elif scenario in ['conditional','geometry']:
            known=math.log1p(math.exp(-2))
            assert abs(cert['decimal_objective']-known)<1e-7 and cert['adequate']
            assert cert['lower_bound']<=known<=cert['objective_upper_bound']+1e-14
            assert value['fixture_hits']==140
        else:
            assert value['solvermetadata']['limit']=='runtime_limit'
            assert not cert['adequate'] and all(v==0 for row in value['weights'] for v in row)
        checks.append(scenario+' has complete140episode denominator, correct numerical gap and endpoint')
    assert values['blind']['fixture_hits']==70
    assert len(values['blind']['weights'])==1 and len(values['conditional']['weights'])==3
    assert len(values['geometry']['weights'][0])==20
    receipt=dict(status='passed',checks=checks,check_count=len(checks),synthetic_only=True,real_data_access=False,model_calls=0)
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path)
    print(json.dumps(run(p.parse_args().output.resolve()),indent=2))
