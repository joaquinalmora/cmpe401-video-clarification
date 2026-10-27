"""Synthetic process coverage of the TRAIN-only fixed-candidate headroom audit."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / 'scripts/run_intent_candidate_audit.py'


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    guard = output / 'import-guard'
    guard.mkdir()
    (guard / 'sitecustomize.py').write_text(
        "import sys\nclass Guard:\n"
        " def find_spec(self, fullname, *args):\n"
        "  if fullname.split('.')[0] in ['torch','numpy','clip','ultralytics']:\n"
        "   raise RuntimeError('Model/feature imports forbidden in candidate audit')\n"
        "sys.meta_path.insert(0, Guard())\n")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='2',
               OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2', VECLIB_MAXIMUM_THREADS='2',
               PYTHONPATH=str(guard))
    checks = []

    def invoke(name, *args):
        result = subprocess.run([sys.executable, '-B', str(RUNNER), *map(str, args)],
                                capture_output=True, text=True, env=env, timeout=45)
        (output / (name + '.log')).write_text(result.stdout + result.stderr)
        return result

    prepared = output / 'valid'
    made = invoke('fixture', 'fixture', '--output', prepared)
    assert made.returncode == 0, made.stderr
    executed = invoke('execute', 'execute', '--prepared', prepared,
                      '--instruction', 'Synthetic E2E only; no real outcomes')
    assert executed.returncode == 0, executed.stderr
    ending = json.loads((prepared / 'ending.json').read_text())
    values = json.loads((prepared / 'experiment/result.json').read_text())
    assert ending['status'] == 'complete' and ending['synthetic'] is True
    assert ending['charged_seconds'] <= 120 and ending['control']['cleanup']['clean']
    assert values['source_count'] == 2 and values['episode_count'] == 4
    assert values['methods']['original']['hits'] == 0
    assert values['methods']['filter']['hits'] == 0
    assert values['methods']['candidate_oracle']['hits'] == 3
    assert values['methods']['compatible_oracle']['hits'] == 2
    assert values['methods']['candidate_oracle']['fully_covered_pairs'] == 1
    assert values['methods']['compatible_oracle']['fully_covered_pairs'] == 1
    assert values['filter_errors'] == dict(total=4, candidate_repairable=3,
                                          compatible_repairable=2, uncovered=1,
                                          covered_but_relation_excluded=1)
    assert values['model_calls'] == 0 and values['fitting_calls'] == 0
    assert values['development_scored'] is False and values['confirmation_scored'] is False
    assert values['fit_authorized'] is False
    checks.extend(['known candidate/compatible oracle and filter-error arithmetic',
                   'complete scoped worker/ledger/clean closure',
                   'no model/feature framework imports',
                   'oracles explicitly remain privileged diagnostics, never method claims'])
    verified = invoke('verify', 'verify', '--prepared', prepared)
    assert verified.returncode == 0, verified.stderr
    before = (prepared / 'ending.json').read_bytes()
    repeated = invoke('replay', 'execute', '--prepared', prepared, '--instruction', 'No replay')
    assert repeated.returncode != 0 and (prepared / 'ending.json').read_bytes() == before
    checks.append('consumed activation refuses replay and preserves evidence')
    path = prepared / 'experiment/result.json'
    original = path.read_bytes()
    altered = json.loads(original)
    altered['methods']['candidate_oracle']['hits'] = 4
    path.write_text(json.dumps(altered))
    assert invoke('tampered-result', 'verify', '--prepared', prepared).returncode != 0
    path.write_bytes(original)
    checks.append('cached result tampering refused')
    for scenario in ['development', 'confirmation', 'target_input', 'candidate_target',
                     'wrong_query', 'wrong_clip', 'missing_episode', 'wrong_answer',
                     'unordered', 'wrong_count', 'nonfinite']:
        case = output / scenario
        refused = invoke(scenario, 'fixture', '--output', case, '--scenario', scenario)
        assert refused.returncode != 0, scenario
        assert not (case / 'experiment/result.json').exists(), scenario
        checks.append(scenario + ' refused before scoring')
    case = output / 'changed-input'
    assert invoke('changed-prepare', 'fixture', '--output', case).returncode == 0
    data = case / 'method-inputs.json'
    data.write_text(data.read_text() + ' ')
    refused = invoke('changed-execute', 'execute', '--prepared', case, '--instruction', 'Synthetic')
    assert refused.returncode != 0 and not (case / 'activation-consumed.json').exists()
    checks.append('changed frozen input refused before activation consumption')
    case = output / 'expired'
    deadline = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    assert invoke('expired-prepare', 'fixture', '--output', case, '--hard-stop', deadline).returncode == 0
    assert invoke('expired-execute', 'execute', '--prepared', case, '--instruction', 'Synthetic').returncode != 0
    assert not (case / 'activation-consumed.json').exists()
    checks.append('expired window refused without activation consumption')
    receipt = dict(status='passed', check_count=len(checks), checks=checks,
                   synthetic_only=True, real_models_loaded=False,
                   development_scored=False, confirmation_scored=False)
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    print(json.dumps(run(parser.parse_args().output.resolve()), indent=2))
