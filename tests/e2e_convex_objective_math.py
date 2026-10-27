"""Synthetic process fixtures with known constrained convex optima and gap bounds."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
MODULE=ROOT/'src/clarify_video/intent_convex_objective.py'


def run(output):
    output.mkdir(parents=True,exist_ok=False)
    env=os.environ|dict(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2')
    checks=[]
    for scenario,optimum in [('uniform',math.log(2)),('bounded',math.log1p(math.exp(-2))),('conflict',math.log(2)),('timeout',None)]:
        r=subprocess.run([sys.executable,'-B',str(MODULE),'--fixture',scenario],capture_output=True,text=True,env=env,timeout=30)
        (output/(scenario+'.log')).write_text(r.stdout+r.stderr)
        assert r.returncode==0,r.stderr
        value=json.loads(r.stdout);certificate=value['certificate']
        (output/(scenario+'.json')).write_text(json.dumps(value,indent=2)+'\n')
        assert certificate['numerical_allowance_justified']
        assert value['finite_difference_gradient_max_error']<1e-8
        if optimum is not None:
            assert certificate['lower_bound']<=optimum+1e-14<=certificate['objective_upper_bound']+1e-14
            assert abs(certificate['decimal_objective']-optimum)<1e-7
            assert certificate['adequate'] and certificate['certified_gap_upper_bound']<=1e-3
        else:
            assert value['solvermetadata']['limit']=='runtime_limit'
            assert not certificate['adequate'] and certificate['certified_gap_upper_bound']>.1
            assert all(v==0 for row in value['weights'] for v in row)
        checks.append(scenario+' known optimum/limit, interval bounds and analytic gradient')
    receipt=dict(status='passed',checks=checks,check_count=len(checks),synthetic_only=True,real_data_access=False,model_calls=0)
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path)
    print(json.dumps(run(p.parse_args().output.resolve()),indent=2))
