"""Synthetic full-process coverage of the fixed70/24 internal TRAIN study."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1];RUNNER=ROOT/'scripts/run_intent_internal_study.py'


def run(output):
    output.mkdir(parents=True,exist_ok=False)
    env=os.environ|dict(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2')
    checks=[]
    def invoke(name,script,*args):
        r=subprocess.run([sys.executable,'-B',str(script),*map(str,args)],env=env,capture_output=True,text=True,timeout=180)
        (output/(name+'.log')).write_text(r.stdout+r.stderr);return r
    for scenario in ['gate_pass','gate_fail','precision_disagreement']:
        case=output/scenario;r=invoke(scenario,RUNNER,'fixture','--scenario',scenario,'--output',case)
        assert r.returncode==0,r.stdout+r.stderr
        x=json.loads((case/'result.json').read_text())
        assert x['sources']==24 and x['episodes']==48
        assert x['precisions']['float64']['strongest_comparator']=='original'
        assert x['precisions']['float64']['required_hits']==29
        if scenario=='gate_pass':assert x['progression']=='passed_pending_review'
        elif scenario=='gate_fail':assert not x['precisions']['float64']['conditions']['answer_swap_advantage'] and x['progression']=='stopped'
        else:assert x['progression']=='inconclusive_precision_disagreement'
        checks.append(scenario+' follows prespecified comparator/headroom/remaining-error/swap rules')
    representation=output/'representation';span=ROOT/'scripts/run_intent_span_study.py'
    assert invoke('representation-prepare',span,'fixture','--stage','capacity','--output',representation).returncode==0
    r=invoke('representation-execute',span,'execute','--prepared',representation,'--instruction','Synthetic internal-study QA')
    assert r.returncode==0,r.stdout+r.stderr
    prepared=output/'internal'
    r=invoke('prepare',RUNNER,'fixture','--scenario','integration','--representation',representation,'--output',prepared)
    assert r.returncode==0,r.stdout+r.stderr
    m=json.loads((prepared/'manifest.json').read_text());split=json.loads((prepared/'inputs/split.json').read_text())
    assert len(split['fit'])==70 and len(split['holdout'])==24 and not set(split['fit'])&set(split['holdout'])
    assert set(m['representation_sources'])<=set(split['fit'])
    r=invoke('execute',RUNNER,'execute','--prepared',prepared,'--instruction','Synthetic full pipeline only')
    assert r.returncode==0,r.stdout+r.stderr
    train=json.loads((prepared/'training/result.json').read_text())
    assert train['status']=='complete' and train['outcome']=='predictions_locked' and train['holdout_labels_refused_before_lock']
    assert train['fit_sources']==70 and train['fit_episodes']==140 and train['holdout_sources']==24
    assert set(train['fits'])=={'primary','answer_blind','geometry'}
    assert [train['fits'][k]['effective_coefficients'] for k in ['primary','answer_blind','geometry']]==[96,32,60]
    assert all(row['certificate']['adequate'] for row in train['fits'].values())
    assert (prepared/'training/prediction-lock.json').exists()
    score=json.loads((prepared/'scoring/result.json').read_text())
    assert score['sources']==24 and score['episodes']==48
    assert score['development_scored'] is False and score['confirmation_scored'] is False
    assert invoke('verify',RUNNER,'verify','--prepared',prepared).returncode==0
    checks+=['source-disjoint hash split, all forced representation sources kept in fitting',
             'all three convex learners/certificates and effective parameter counts',
             'actual denial of holdout labels before immutable model/prediction locking',
             'one scoring worker, complete paired denominators and bootstrap artifacts']
    before=(prepared/'ending.json').read_bytes()
    assert invoke('replay',RUNNER,'execute','--prepared',prepared,'--instruction','Synthetic').returncode!=0
    assert (prepared/'ending.json').read_bytes()==before
    checks.append('single-use study activation replay refused')
    failed=output/'certificate-failure'
    assert invoke('failure-prepare',RUNNER,'fixture','--scenario','certificate_failure','--representation',representation,'--output',failed).returncode==0
    r=invoke('failure-execute',RUNNER,'execute','--prepared',failed,'--instruction','Synthetic certificate refusal')
    assert r.returncode!=0
    ending=json.loads((failed/'ending.json').read_text())
    assert ending['status']=='optimization_incomplete' and ending['holdout_labels_opened'] is False
    assert not (failed/'scoring').exists()
    checks.append('inadequate fit certificate prevents any holdout scoring')
    receipt=dict(status='passed',check_count=len(checks),checks=checks,synthetic_only=True,real_data_access=False)
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path)
    print(json.dumps(run(p.parse_args().output.resolve()),indent=2))
