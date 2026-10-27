"""Enumerate fixed hypothetical truth separately from target-free question plans.

This script has no real-data input option. Its examples verify decision logic and
expose assumptions; their values are not observed video or human performance.
"""
import argparse
import copy
import csv
import hashlib
import json
import math
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from clarify_video.feedback_protocol import relation
from clarify_video.metrics import temporal_iou
from clarify_video.question_value import plan, REPLIES, TOLERANCE
from explain_question_value import permitted


def fixtures():
    balanced = dict(duration=12., shown=[0., 2.],
                    candidates=[dict(start=0., end=2., weight=.5),
                                dict(start=8., end=10., weight=.5)],
                    informative_weight=.5, unsure_probability=.2, question_cost=.1)
    truth = dict(states=[dict(start=0., end=2., probability=.5),
                         dict(start=8., end=10., probability=.5)],
                 informative_weight=.5, unsure_probability=.2)
    geometry = dict(duration=12., shown=[5., 6.],
                    candidates=[dict(start=5., end=6., weight=.4),
                                dict(start=0., end=5., weight=.3),
                                dict(start=0., end=6., weight=.3)],
                    informative_weight=1., unsure_probability=0., question_cost=.2)
    geometry_truth = dict(states=[dict(start=c['start'], end=c['end'], probability=c['weight'])
                                  for c in geometry['candidates']],
                          informative_weight=1., unsure_probability=0.)
    covering = dict(duration=12., shown=[0., 2.],
                    candidates=[dict(start=0., end=2., weight=.4),
                                dict(start=0., end=4., weight=.3),
                                dict(start=2., end=4., weight=.3)],
                    informative_weight=1., unsure_probability=0., question_cost=.2)
    covering_truth = dict(states=[dict(start=c['start'], end=c['end'], probability=c['weight'])
                                  for c in covering['candidates']],
                          informative_weight=1., unsure_probability=0.)
    perfect = balanced | dict(informative_weight=1., unsure_probability=0.)
    return {
        'balanced_match': (balanced, truth),
        'geometry_overlap': (geometry, geometry_truth),
        'one_covering_action': (covering, covering_truth),
        'unreliable_reply': (balanced | dict(informative_weight=.8, unsure_probability=0.),
                             truth | dict(informative_weight=0., unsure_probability=0.)),
        'wrong_prior': (perfect | dict(question_cost=.2,
                                      candidates=[dict(start=0., end=2., weight=.9),
                                                  dict(start=8., end=10., weight=.1)]),
                        dict(states=[dict(start=0., end=2., probability=.1),
                                     dict(start=8., end=10., probability=.9)],
                             informative_weight=1., unsure_probability=0.)),
        'uncovered_compatible': (perfect, dict(states=[dict(start=4., end=6., probability=1.)],
                                             informative_weight=1., unsure_probability=0.)),
        'uncovered_conflict': (perfect | dict(shown=[4., 6.],
                                              candidates=[dict(start=4., end=6., weight=.5),
                                                          dict(start=8., end=10., weight=.5)]),
                              dict(states=[dict(start=0., end=2., probability=1.)],
                                   informative_weight=1., unsure_probability=0.)),
        'unsure_mismatch': (perfect, truth | dict(informative_weight=1., unsure_probability=1.)),
    }


def reward(action, candidates, truth):
    # A model-mismatch refusal returns no interval and earns zero hit utility.
    if action is None:
        return 0.
    candidate = candidates[action]
    return float(temporal_iou([candidate['start'], candidate['end']],
                              [truth['start'], truth['end']]) >= .5)


def evaluate(method, decision, truth, ask):
    success = refusal = 0.
    for state in truth['states']:
        mass = state['probability']
        if not ask:
            success += mass * reward(decision['no_question_action'], method['candidates'], state)
            continue
        category = relation([state['start'], state['end']], method['shown'])
        rho, unsure = truth['informative_weight'], truth['unsure_probability']
        for reply in REPLIES:
            likelihood = unsure if reply == 'unsure' else (1-unsure)*(rho*(category == reply)+(1-rho)/3)
            action = decision['reply_decisions'][reply]['action']
            success += mass * likelihood * reward(action, method['candidates'], state)
            refusal += mass * likelihood * (action is None)
    return dict(ask=ask, success=success, refusal_probability=refusal,
                question_cost=method['question_cost'] if ask else 0.,
                utility=success-(method['question_cost'] if ask else 0.))


def write_json(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def run(output):
    output = permitted(output)
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    examples = fixtures()
    methods = {name: value[0] for name, value in examples.items()}
    truth = {name: value[1] for name, value in examples.items()}
    write_json(output / 'method-inputs.json', methods)
    write_json(output / 'simulation-truth.json', truth)
    decisions, rows = {}, []
    for name, method in methods.items():
        unchanged = copy.deepcopy(method)
        decision = plan(method)  # Only method inputs cross this boundary.
        assert method == unchanged
        decisions[name] = decision
        triggers = dict(model_value=decision['ask'], never_ask=False, always_ask=True,
                        identity_trigger=decision['identity_information_value']-method['question_cost'] > TOLERANCE)
        policies = {policy: evaluate(method, decision, truth[name], ask)
                    for policy, ask in triggers.items()}
        support = math.fsum(state['probability'] * max(reward(a, method['candidates'], state)
                                                       for a in range(len(method['candidates'])))
                            for state in truth[name]['states'])
        original = math.fsum(state['probability'] * reward(0, method['candidates'], state)
                             for state in truth[name]['states'])
        rows.append(dict(name=name, ask=decision['ask'], planned_net_value=decision['net_value'],
                         planned_prior_value=decision['prior_value'],
                         planned_information_value=decision['information_value'],
                         candidate_support_probability=support, original_first_success=original,
                         policies=policies))
    write_json(output / 'plans.json', decisions)
    result = dict(synthetic_only=True, empirical_performance_claim=False,
                  real_data_access=False, real_model_calls=0, planning_calls=len(methods),
                  simulation='exact enumeration of declared synthetic priors, replies and hit utility',
                  controls='all triggers share the same shown interval and IoU post-reply decoder',
                  refusal_utility=0, cases=rows,
                  limitations=['Matched-model decision quality is guaranteed by construction, not an empirical discovery.',
                               'Weights and reply assumptions are hypothetical; no human reliability was estimated.',
                               'A compatible reply does not prove that the intended interval is retrieved.'])
    write_json(output / 'summary.json', result)
    with (output / 'summary.csv').open('x', newline='') as stream:
        fields = ['case', 'policy', 'ask', 'success', 'refusal_probability', 'question_cost', 'utility']
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            for name, values in row['policies'].items():
                writer.writerow(dict(case=row['name'], policy=name, **values))
    source_paths = [Path(__file__), ROOT / 'scripts/explain_question_value.py',
                    ROOT / 'tests/e2e_question_value.py', ROOT / 'tests/e2e_question_value_simulator.py',
                    *[ROOT / 'src/clarify_video' / (name+'.py')
                      for name in ['__init__', 'question_value', 'feedback_protocol', 'metrics']]]
    files = ['method-inputs.json', 'simulation-truth.json', 'plans.json', 'summary.json', 'summary.csv']
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    write_json(output / 'receipt.json', dict(status='complete', synthetic_only=True,
               real_data_access=False, real_model_calls=0, cases=len(rows), planning_calls=len(methods),
               source_sha256={str(p.resolve()): sha(p) for p in source_paths},
               artifact_sha256={name: sha(output/name) for name in files}, seconds=time.monotonic()-started))
    return dict(status='complete', synthetic_only=True, cases=len(rows), output=str(output))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    print(json.dumps(run(parser.parse_args().output), indent=2))
