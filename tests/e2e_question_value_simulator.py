"""Process-level checks of separate synthetic truth and question-method inputs.

Failures include accidentally giving truth to the planner, crediting reranking
to asking, charging the wrong policy, hiding model-mismatch refusals, and
presenting matched-model decision optimality as measured video performance.
"""
import argparse
import csv
import json
import math
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/simulate_question_value.py'


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    artifact = output / 'simulation'
    command = [sys.executable, '-B', str(SCRIPT), '--output', str(artifact)]
    proc = subprocess.run(command, capture_output=True, text=True, timeout=20,
                          env=os.environ | dict(PYTHONDONTWRITEBYTECODE='1'))
    (output / 'simulation.log').write_text(proc.stdout + proc.stderr)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    report = json.loads((artifact / 'summary.json').read_text())
    assert report['synthetic_only'] and not report['empirical_performance_claim']
    assert report['real_data_access'] is False and report['real_model_calls'] == 0
    rows = {r['name']: r for r in report['cases']}
    close = lambda a, b: math.isclose(a, b, abs_tol=1e-12)
    balanced = rows['balanced_match']
    assert close(balanced['planned_net_value'], .1)
    assert close(balanced['policies']['model_value']['utility'], .6)
    overlap = rows['geometry_overlap']
    assert overlap['ask'] is False
    assert close(overlap['policies']['model_value']['utility'], .6)
    assert close(overlap['policies']['identity_trigger']['utility'], .5)
    assert close(overlap['original_first_success'], .4)
    covering = rows['one_covering_action']
    assert close(covering['planned_information_value'], 0)
    assert covering['ask'] is False
    assert close(covering['policies']['model_value']['utility'], 1)
    assert close(covering['policies']['identity_trigger']['utility'], .8)
    unreliable = rows['unreliable_reply']
    assert close(unreliable['policies']['model_value']['utility'], .4)
    assert close(unreliable['policies']['never_ask']['utility'], .5)
    prior = rows['wrong_prior']
    assert prior['ask'] is False
    assert close(prior['policies']['model_value']['utility'], .1)
    assert close(prior['policies']['always_ask']['utility'], .8)
    hidden = rows['uncovered_compatible']
    assert close(hidden['policies']['model_value']['success'], 0)
    assert close(hidden['policies']['model_value']['refusal_probability'], 0)
    assert close(hidden['candidate_support_probability'], 0)
    conflict = rows['uncovered_conflict']
    assert close(conflict['policies']['model_value']['refusal_probability'], 1)
    assert close(conflict['policies']['model_value']['utility'], -.1)
    unsure = rows['unsure_mismatch']
    assert close(unsure['policies']['model_value']['refusal_probability'], 1)
    assert close(unsure['policies']['never_ask']['utility'], .5)
    methods = json.loads((artifact / 'method-inputs.json').read_text())
    truth = json.loads((artifact / 'simulation-truth.json').read_text())
    assert set(methods) == set(truth) == set(rows)
    allowed = {'duration', 'shown', 'candidates', 'informative_weight', 'unsure_probability', 'question_cost'}
    assert all(set(m) == allowed for m in methods.values())
    with (artifact / 'summary.csv').open() as stream:
        assert len(list(csv.DictReader(stream))) == len(rows) * 4
    before = (artifact / 'summary.json').read_bytes()
    assert subprocess.run(command, capture_output=True, text=True).returncode != 0
    assert (artifact / 'summary.json').read_bytes() == before
    receipt = dict(status='passed', check_count=5,
                   checks=['known matched-channel and temporal-overlap values',
                           'wrong reply assumptions and wrong priors can reverse usefulness',
                           'compatible and conflicting uncovered targets remain distinct',
                           'synthetic truth stays separate from exact target-free method inputs',
                           'repeatable JSON/CSV artifacts and overwrite refusal'],
                   synthetic_only=True, real_data_access=False, real_model_calls=0,
                   empirical_performance_claim=False, command=command)
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--output', required=True, type=Path)
    print(json.dumps(run(p.parse_args().output.resolve()), indent=2))
