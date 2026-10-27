"""Synthetic subprocess checks of native HiGHS readout option enforcement."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
SOLVER=ROOT/'src/clarify_video/intent_readout_native.py'


def run(output):
    output.mkdir(parents=True,exist_ok=False)
    env=os.environ|dict(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2')
    checks=[]
    for scenario,classification in [('feasible','verified_witness'),('anchor','condition_infeasible'),
                                     ('identical','condition_infeasible'),('timeout','solver_limit_no_certificate')]:
        case=output/scenario
        result=subprocess.run([sys.executable,'-B',str(SOLVER),'--scenario',scenario,'--output',str(case)],
                              capture_output=True,text=True,env=env,timeout=30)
        (output/(scenario+'.log')).write_text(result.stdout+result.stderr)
        assert result.returncode==0,result.stdout+result.stderr
        value=json.loads((case/'result.json').read_text())
        assert value['classification']==classification,value
        expected=dict(threads=2,parallel='off',time_limit=0. if scenario=='timeout' else 60.)
        assert value['solver_options']==expected
        assert value['effective_options']==dict(before_model=expected,after_model=expected,after_run=expected)
        assert value['solver_warnings']==[] and 'Using default' not in result.stderr
        assert value['runtime']['scipy']=='1.18.1'
        if scenario=='feasible':
            assert abs(value['l1_norm']-2)<1e-7
            assert value['minimum_margin_float64']>=1-1e-6 and value['minimum_margin_float32']>=.99
        checks.append(scenario+' classified with exact same-instance native options before/after model and run')
    receipt=dict(status='passed',checks=checks,check_count=len(checks),synthetic_only=True,
                 real_data_access=False,model_calls=0,ignored_option_warnings=0,
                 command=[sys.executable,'-B',str(Path(__file__).resolve()),'--output','FRESH_OUTPUT'])
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return receipt


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    print(json.dumps(run(parser.parse_args().output.resolve()),indent=2))
