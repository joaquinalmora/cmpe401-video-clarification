"""Cached process proof: aggregates, no labels, incomplete nonpublication, seals."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
CLI=ROOT/'scripts/report_studio_routing.py'
FIXTURE=ROOT/'outputs/studio-routing-canonical-final-QA-20261027/full'

def run(output):
    output.mkdir(parents=True,exist_ok=False)
    before={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [FIXTURE/'ending.json',FIXTURE/'scoring/result.json',FIXTURE/'ledger/state.json']}
    def command(name,prepared,valid=True):
        r=subprocess.run([sys.executable,'-B',str(CLI),'--prepared',str(prepared),'--output',str(output/name)],capture_output=True,text=True,timeout=20)
        (output/(name+'.log')).write_text(r.stdout+r.stderr)
        assert (r.returncode==0)==valid,r.stdout+r.stderr
    command('complete',FIXTURE)
    report=json.loads((output/'complete/summary.json').read_text())
    assert report['quality_published'] and report['sources']==70 and report['episodes']==140
    assert {p:v['hits'] for p,v in report['policies'].items()}==dict(original=0,filter=0,recover_if_empty=70,always_search=70)
    assert report['policies']['recover_if_empty']['rescues_vs_filter']==70
    assert report['policies']['recover_if_empty']['harms_vs_filter']==0
    assert report['policies']['recover_if_empty']['logical_retrieval_calls']==280
    assert report['resources']['actual_initial_calls']==70 and report['resources']['actual_crop_calls']==140
    assert report['policies']['recover_if_empty']['complete_pairs']==0
    assert report['resources']['cache_misses']==0 and report['resources']['synthetic_prediction_requests']==210
    assert report['tail_diagnostics']['primary_denominator']==140
    public=''.join(p.read_text() for p in (output/'complete').iterdir())
    assert 'target_interval' not in public and 'per_episode' not in public and 'synthetic-routing-000' not in public
    assert 'last-frame' in public and 'independent policy latency' in public
    assert len((output/'complete/policies.csv').read_text().splitlines())==5
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==v for p,v in before.items())
    checks=['closed cached70/140 known rescue totals, pair counts and logical versus shared calls; aggregate-only output preserves fixture bytes']
    # A copied, minimal resource ending deliberately contains unreadable provisional quality.
    case=output/'incomplete-input';(case/'ledger').mkdir(parents=True);(case/'scoring').mkdir()
    state=json.loads((FIXTURE/'ledger/state.json').read_text());state['status']='failed'
    (case/'ledger/state.json').write_text(json.dumps(state));(case/'ledger/plan.json').write_bytes((FIXTURE/'ledger/plan.json').read_bytes())
    ending=json.loads((FIXTURE/'ending.json').read_text());ending.update(status='incomplete',quality_scored=False,ledger_sha256=hashlib.sha256((case/'ledger/state.json').read_bytes()).hexdigest())
    (case/'ending.json').write_text(json.dumps(ending));(case/'scoring/result.json').write_text('MUST NOT PARSE PROVISIONAL QUALITY')
    command('incomplete',case)
    incomplete=json.loads((output/'incomplete/summary.json').read_text())
    assert not incomplete['quality_published'] and 'policies' not in incomplete and not (output/'incomplete/policies.csv').exists()
    checks.append('incomplete closed ending never opens malformed provisional score or publishes metrics')
    state['active_stage']='running';(case/'ledger/state.json').write_text(json.dumps(state))
    command('active-refused',case,False)
    checks.append('active family refused before publication')
    state['active_stage']=None;state['status']='idle';(case/'ledger/state.json').write_text(json.dumps(state))
    ending.update(status='complete',quality_scored=True,ledger_sha256=hashlib.sha256((case/'ledger/state.json').read_bytes()).hexdigest())
    (case/'ending.json').write_text(json.dumps(ending))
    command('score-tamper-refused',case,False)
    assert not (output/'score-tamper-refused').exists()
    checks.append('completed publication refuses changed sealed score before creating output')
    command('overwrite',FIXTURE)
    r=subprocess.run([sys.executable,'-B',str(CLI),'--prepared',str(FIXTURE),'--output',str(output/'overwrite')],capture_output=True,text=True)
    assert r.returncode!=0
    command('confidential',ROOT/'outputs/Confidential/absent',False)
    checks.append('fresh-output and lexical Confidential boundaries')
    receipt=dict(status='passed',checks=checks,check_count=len(checks),synthetic_only=True,inference_calls=0,source_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [CLI,Path(__file__).resolve()]})
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);run(parser.parse_args().output)
