"""Real subprocess checks of target-free lattice coverage and direct answer selection."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / 'scripts/run_intent_span_study.py'


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='2',
               OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2', VECLIB_MAXIMUM_THREADS='2')
    checks = []
    def invoke(name, *args):
        r = subprocess.run([sys.executable, '-B', str(RUNNER), *map(str, args)],
                           capture_output=True, text=True, env=env, timeout=90)
        (output / (name+'.log')).write_text(r.stdout+r.stderr)
        return r
    for stage in ['coverage', 'capacity']:
        case = output / stage
        made = invoke(stage+'-prepare', 'fixture', '--stage', stage, '--output', case)
        assert made.returncode == 0, made.stderr
        executed = invoke(stage+'-execute', 'execute', '--prepared', case, '--instruction', 'Synthetic E2E')
        assert executed.returncode == 0, executed.stderr
        value = json.loads((case/'experiment/result.json').read_text())
        ending = json.loads((case/'ending.json').read_text())
        assert ending['status'] == 'complete' and ending['synthetic']
        assert ending['control']['cleanup']['clean'] and ending['control']['cleanup']['forced'] is False
        assert value['development_scored'] is False and value['confirmation_scored'] is False
        assert value['encoder_localizer_calls'] == 0
        if stage == 'coverage':
            assert value['original_oracle']['hits'] == 0
            assert value['lattice_oracle']['hits'] == 8
            assert value['lattice_oracle']['fully_covered_pairs'] == 4
            assert value['feasibility']['passed']
            assert value['bank_checks']['answer_independent'] and value['bank_checks']['includes_exact_duration']
            assert value['bank_checks']['deduplicated'] and value['bank_checks']['max_size'] <= 2860
            assert all(row['count']==21 for row in value['banks'].values())  # seven grid endpoints choose two
            checks += ['target-free answer-independent grid repairs known absent intervals',
                       'exact final duration, deterministic deduplication and bank-size bound']
        else:
            assert value['epochs'] == 200 and value['seed'] == 701 and value['updates'] == 1600
            assert value['capacity']['fully_resolved_pairs'] == 4
            assert value['arms']['anchor']['metrics']['fully_resolved_pairs'] == 0
            assert all(value['integrity'].values())
            checks += ['actual synthetic paired listwise training resolves all four pairs',
                       'answer-zeroed invariance and matched initialization/order/parameter counts',
                       'truthful/swapped paired predictions and final checkpoint reload',
                       'target-free model interface and nonzero response-head learning']
        assert invoke(stage+'-verify', 'verify', '--prepared', case).returncode == 0
        prior = (case/'ending.json').read_bytes()
        assert invoke(stage+'-replay', 'execute', '--prepared', case, '--instruction', 'Synthetic').returncode != 0
        assert (case/'ending.json').read_bytes() == prior
    checks += ['actual scoped workers, clean closure and immutable resource ledgers',
               'cached reconstruction and consumed activation replay refusal']
    fractional=output/'fractional'
    assert invoke('fractional-prepare','fixture','--stage','coverage','--output',fractional,'--scenario','fractional').returncode==0
    assert invoke('fractional-execute','execute','--prepared',fractional,'--instruction','Synthetic').returncode==0
    value=json.loads((fractional/'experiment/result.json').read_text())
    assert all(row['count']==21 for row in value['banks'].values())
    assert value['per_episode']['synthetic-0:1']['lattice']['interval']==[10.,11.5]
    checks.append('non-grid final duration is an actual selectable endpoint')
    for scenario in ['target_input', 'development', 'confirmation', 'wrong_query', 'missing_pair', 'uncoverable']:
        case = output/scenario
        made = invoke(scenario+'-prepare', 'fixture', '--stage', 'capacity', '--output', case, '--scenario', scenario)
        if scenario == 'uncoverable':
            assert made.returncode == 0, made.stderr
            assert invoke(scenario+'-execute', 'execute', '--prepared', case, '--instruction', 'Synthetic').returncode != 0
            assert not (case/'experiment/result.json').exists()
        else:
            assert made.returncode != 0, scenario
        checks.append(scenario+' refused without a capacity endpoint')
    case = output/'capacity'; path=case/'experiment/result.json'
    original=path.read_bytes(); value=json.loads(original); value['capacity']['fully_resolved_pairs']=3
    path.write_text(json.dumps(value))
    assert invoke('tamper', 'verify', '--prepared', case).returncode != 0
    path.write_bytes(original)
    checks.append('changed cached capacity endpoint refused')
    receipt=dict(status='passed', check_count=len(checks), checks=checks,
                 synthetic_only=True, real_models_loaded=False,
                 synthetic_tensor_training=True, development_scored=False, confirmation_scored=False)
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True,type=Path)
    print(json.dumps(run(p.parse_args().output.resolve()),indent=2))
