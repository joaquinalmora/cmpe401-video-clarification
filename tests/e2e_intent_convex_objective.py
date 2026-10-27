"""Process checks of convex objective optimization and independently recomputed gap bounds."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1];RUNNER=ROOT/'scripts/run_intent_convex_objective.py'


def run(output):
    output.mkdir(parents=True,exist_ok=False)
    env=os.environ|dict(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2')
    def invoke(name,*args,python=sys.executable):
        r=subprocess.run([str(python),'-B',str(RUNNER),*map(str,args)],capture_output=True,text=True,env=env,timeout=90)
        (output/(name+'.log')).write_text(r.stdout+r.stderr);return r
    checks=[]
    for case,expected in [('uniform',math.log(2)),('bounded',math.log1p(math.exp(-2))),('conflict',math.log(2))]:
        destination=output/case;r=invoke(case,'fixture','--output',destination,'--scenario',case,python=ROOT/'.venv/bin/python')
        assert r.returncode==0,r.stdout+r.stderr
        x=json.loads((destination/'result.json').read_text())
        assert abs(x['decimal_objective']-expected)<1e-7
        assert x['certified_gap_upper_bound']<=1e-3
        assert x['lower_bound']<=expected+1e-7<=x['decimal_objective']+2e-7
        checks.append(case+' has known optimum inside independently calculated bounds')
    prepared=output/'integration'
    assert invoke('prepare','fixture','--scenario','integration','--output',prepared).returncode==0
    r=invoke('execute','execute','--prepared',prepared,'--instruction','Synthetic convex QA')
    assert r.returncode==0,r.stdout+r.stderr
    x=json.loads((prepared/'experiment/result.json').read_text())
    assert x['classification']=='adequately_optimized_endpoint_with_complete_train_pairs'
    assert x['hits_float64']==x['hits_float32']==8 and x['source_pairs']==4
    assert x['hidden_forwards']==0 and x['solver_calls']==1 and x['sgd_updates']==0
    assert x['development_scored'] is False and x['confirmation_scored'] is False
    assert x['certificate']['certified_gap_upper_bound']<=1e-3
    assert invoke('verify','verify','--prepared',prepared).returncode==0
    checks+=['actual scoped convex optimization and complete four-source/eight-episode accounting',
             'float64/float32 selection, no hidden refitting and independent Decimal certificate']
    before=(prepared/'ending.json').read_bytes()
    assert invoke('replay','execute','--prepared',prepared,'--instruction','Synthetic').returncode!=0
    assert (prepared/'ending.json').read_bytes()==before
    checks.append('consumed activation replay refusal')
    path=prepared/'experiment/result.json';original=path.read_bytes();changed=json.loads(original)
    changed['certificate']['certified_gap_upper_bound']=0.
    path.write_text(json.dumps(changed))
    assert invoke('tampered-certificate','verify','--prepared',prepared).returncode!=0
    path.write_bytes(original)
    checks.append('modified numerical certificate refused')
    receipt=dict(status='passed',check_count=len(checks),checks=checks,synthetic_only=True,real_data_access=False)
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path)
    print(json.dumps(run(p.parse_args().output.resolve()),indent=2))
