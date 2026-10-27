"""Process proof of the fixed70-source descriptive audit, using no real parents.

Failures considered: wrong source/episode denominators; selecting a favorable
cell; labels entering planning; missing/foreign episodes; target injection;
source/input tampering; stale/replayed activation; incomplete plan release;
and failure to retain an unfavorable but complete descriptive result.
"""
import argparse
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
CLI=ROOT/'scripts/run_question_value_audit.py'


def run(output):
    output.mkdir(parents=True,exist_ok=False)
    checks=[]
    def command(name,*args,valid=True):
        cmd=[sys.executable,'-B',str(CLI),*map(str,args)]
        r=subprocess.run(cmd,capture_output=True,text=True,timeout=160,env=os.environ|dict(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2'))
        (output/(name+'.log')).write_text(r.stdout+r.stderr)
        assert (r.returncode==0)==valid,r.stdout+r.stderr
        return json.loads(r.stdout) if valid else r
    prepared=output/'synthetic'
    command('fixture','fixture','--output',prepared)
    manifest=json.loads((prepared/'manifest.json').read_text())
    assert len(manifest['source_order'])==70 and manifest['episodes']==140
    assert manifest['plan_count']==1890 and manifest['grid_cells']==243
    base=json.loads((prepared/'inputs/base-methods.json').read_text())[0]
    assert base['candidates'][0]['weight']==.8 and base['candidates'][1]['weight']==.8
    assert sum(c['weight'] for c in base['candidates'])==1.6
    cutoff=(datetime.now(timezone.utc)+timedelta(minutes=8)).isoformat()
    command('execute','execute','--prepared',prepared,'--instruction','Synthetic bounded E2E only','--hard-stop-at',cutoff)
    verified=command('verify','verify','--prepared',prepared)
    assert verified['status']=='verified' and verified['episode_policy_rows']==136080 and verified['aggregate_rows']==972
    result=json.loads((prepared/'scoring/result.json').read_text())
    rows=list(csv.DictReader((prepared/'scoring/aggregate-grid.csv').open()))
    assert len(rows)==972
    def cell(policy):
        return next(r for r in rows if r['policy']==policy and all(float(r[k])==v for k,v in dict(assumed_rho=1,assumed_unsure=0,cost=.05,actual_rho=1,actual_unsure=0).items()))
    voi,never=cell('temporal'),cell('never')
    assert float(voi['source_ask_rate'])==1 and float(never['source_ask_rate'])==0
    assert abs(float(voi['expected_success'])-.5)<1e-12
    assert abs(float(voi['expected_net_utility'])-.45)<1e-12
    assert abs(float(never['expected_net_utility'])-.5)<1e-12
    assert abs(float(voi['predicted_incremental_utility'])-.45)<1e-12
    assert abs(float(voi['actual_incremental_utility'])+.05)<1e-12
    assert result['status']=='complete' and result['no_favorable_outcome_gate']
    assert result['labels_before_lock_refused']
    assert float(voi['negative_mean_increment_asking_sources'])==70
    assert float(voi['any_negative_intent_asking_sources'])==70 and float(voi['negative_increment_asking_episodes'])==140
    assert float(voi['covered_episodes'])==70 and float(voi['uncovered_episodes'])==70
    assert float(voi['covered_expected_success'])==1 and float(voi['uncovered_expected_success'])==0
    unsupported=next(r for r in rows if r['policy']=='always' and all(float(r[k])==v for k,v in dict(assumed_rho=1,assumed_unsure=0,cost=.05,actual_rho=0,actual_unsure=0).items()))
    assert abs(float(unsupported['unsupported_categorical_reply_probability'])-1/3)<1e-12
    assert abs(float(unsupported['zero_evidence_refusal'])-1/3)<1e-12
    assert abs(float(unsupported['uncovered_compatible_reply_miss_probability'])-1/3)<1e-12
    unsupported_unsure=next(r for r in rows if r['policy']=='always' and all(float(r[k])==v for k,v in dict(assumed_rho=1,assumed_unsure=0,cost=.05,actual_rho=1,actual_unsure=1).items()))
    assert float(unsupported_unsure['expected_success'])==0 and float(unsupported_unsure['expected_refusal'])==1
    assert float(unsupported_unsure['expected_question_cost'])==.05
    assert float(unsupported_unsure['uncovered_compatible_reply_miss_probability'])==0
    checks.append('all1890 plans/243cells/972aggregates/136080rows retain known unfavorable matched result')
    locked=json.loads((prepared/'plan-lock.json').read_text())
    assert locked['labels_read_by_planner'] is False and locked['plans']==1890
    proof=json.loads((prepared/'planning/result.json').read_text())
    assert proof['labels_refused'] and proof['model_calls']==0 and proof['fits']==0
    checks.append('actual planner label-open refusal and immutable lock before separate scoring')
    command('replay','execute','--prepared',prepared,'--instruction','no retry','--hard-stop-at',cutoff,valid=False)
    checks.append('single-use activation refuses replay')
    for scenario in ['missing_episode','malformed_membership','target_injection','incomplete_plans']:
        bad=output/scenario
        command(scenario+'-fixture','fixture','--output',bad,'--scenario',scenario)
        command(scenario+'-execute','execute','--prepared',bad,'--instruction','Synthetic refusal fixture','--hard-stop-at',cutoff,valid=False)
        assert not (bad/'plan-lock.json').exists() and not (bad/'scoring').exists()
        if scenario=='incomplete_plans':
            ending=json.loads((bad/'ending.json').read_text())
            assert ending['status']=='execution_incomplete' and not ending['labels_released']
            assert (bad/'activation-consumed.json').exists()
            failed=command('incomplete-verify','verify','--prepared',bad)
            assert failed['status']=='execution_incomplete'
        else: assert not (bad/'activation-consumed.json').exists()
    checks.append('missing episode/malformed membership/target injection refused; incomplete1890plan lock blocks label release')
    stale=output/'stale'
    command('stale-fixture','fixture','--output',stale)
    command('stale-execute','execute','--prepared',stale,'--instruction','stale refusal','--hard-stop-at',(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat(),valid=False)
    assert not (stale/'activation-consumed.json').exists()
    checks.append('stale cutoff refuses before consuming activation')
    altered=output/'source-tamper'
    command('source-tamper-fixture','fixture','--output',altered)
    m=json.loads((altered/'manifest.json').read_text());m['source_sha256'][str(CLI)]='0'*64
    (altered/'manifest.json').write_text(json.dumps(m))
    (altered/'source-freeze.json').write_text(json.dumps(dict(manifest_sha256=hashlib.sha256((altered/'manifest.json').read_bytes()).hexdigest())))
    command('source-tamper-execute','execute','--prepared',altered,'--instruction','source refusal','--hard-stop-at',cutoff,valid=False)
    assert not (altered/'activation-consumed.json').exists()
    checks.append('changed source binding refuses before activation')
    forbidden=command('forbidden','fixture','--output',output/'Confidential'/'unopened',valid=False)
    assert 'Confidential lexical path forbidden' in forbidden.stderr and not (output/'Confidential').exists()
    command('fresh-output','fixture','--output',prepared,valid=False)
    checks.append('lexical Confidential and existing-output refusal preserve prior evidence')
    before=hashlib.sha256((prepared/'inputs/base-methods.json').read_bytes()).hexdigest()
    with (prepared/'inputs/base-methods.json').open('a') as stream:stream.write(' ')
    command('tamper','verify','--prepared',prepared,valid=False)
    assert before!=hashlib.sha256((prepared/'inputs/base-methods.json').read_bytes()).hexdigest()
    checks.append('changed frozen target-free input refuses verification')
    # Control/owned-process artifacts are evidence, not optional decoration.
    controls=output/'control-tamper'
    command('control-fixture','fixture','--output',controls,'--scenario','covered_pair')
    command('control-execute','execute','--prepared',controls,'--instruction','Synthetic control binding check','--hard-stop-at',cutoff)
    covered_rows=list(csv.DictReader((controls/'scoring/aggregate-grid.csv').open()))
    covered_cell=next(r for r in covered_rows if r['policy']=='temporal' and all(float(r[k])==v for k,v in dict(assumed_rho=1,assumed_unsure=0,cost=.05,actual_rho=1,actual_unsure=0).items()))
    assert float(covered_cell['negative_mean_increment_asking_sources'])==0
    assert float(covered_cell['any_negative_intent_asking_sources'])==70
    assert float(covered_cell['negative_increment_asking_episodes'])==70
    checks.append('pair-mean source harm is distinguished from any negative intended-target episode')
    with (controls/'planning/owned-processes.json').open('a') as stream:stream.write(' ')
    command('control-verify','verify','--prepared',controls,valid=False)
    checks.append('immutable owned-process evidence is required for complete verification')
    receipt=dict(status='passed',check_count=len(checks),checks=checks,synthetic_only=True,real_parent_access=False,model_calls=0,fits=0)
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path)
    print(json.dumps(run(p.parse_args().output.resolve()),indent=2))
