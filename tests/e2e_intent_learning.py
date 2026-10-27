"""Real tiny-tensor process checks for matched intended-occurrence learning."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='2',
               OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2', VECLIB_MAXIMUM_THREADS='2')
    command = [sys.executable, '-B', str(ROOT / 'scripts/run_intent_learning.py'),
               'fixture', '--output', str(output / 'tiny')]
    done = subprocess.run(command, env=env, capture_output=True, text=True, timeout=90)
    assert done.returncode == 0, done.stderr + done.stdout
    result = json.loads((output / 'tiny/result.json').read_text())
    assert result['status'] == 'complete' and result['tiny'] is True
    assert result['updates_completed'] == 72
    assert result['seeds'] == [551, 552, 553]
    assert result['paired_initialization_exact']
    assert result['matched_episode_order']
    assert result['base_unchanged']
    assert result['reload_exact']
    assert result['anchor_raw_swap_invariant']
    assert result['anchor_features_preserved']
    assert result['response_bits_only_removed']
    assert result['target_kwargs_refused']
    assert result['primary'] == 'feedback_raw'
    assert not result['confirmation_opened']
    assert len(result['fits']) == 6
    assert result['matched_trainable_parameters']
    for fit in result['fits']:
        assert len(fit['history']) == 3
        assert fit['updates'] == 12
        assert fit['adapter_gradient_nonzero'] and fit['head_gradient_nonzero']
        assert set(fit['raw_selected']) == set(fit['filtered_selected'])
        assert all(set(c) == {'start', 'end', 'score'} for c in fit['raw_selected'].values())
    gate_run = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/run_intent_learning.py'),
                              'gate-fixture', '--output', str(output / 'gates')],
                             env=env, capture_output=True, text=True, timeout=20)
    assert gate_run.returncode == 0, gate_run.stderr
    gates = json.loads((output / 'gates/result.json').read_text())
    assert gates == {'161_passes': True, '160_fails': False, '11_swap_hits_fails': False,
                     'stronger_control_raises_target': False, 'mean_iou_decline_fails': False,
                     'negative_seed_fails': False, 'ceiling_stops': False}
    verified = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/run_intent_learning.py'),
                                'verify-fixture', '--output', str(output / 'tiny')],
                               env=env, capture_output=True, text=True, timeout=30)
    assert verified.returncode == 0, verified.stderr
    result_path = output / 'tiny/result.json'
    before = result_path.read_bytes()
    changed = json.loads(before)
    changed['primary_metrics']['total_hits'] += 1
    result_path.write_text(json.dumps(changed))
    refused = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/run_intent_learning.py'),
                               'verify-fixture', '--output', str(output / 'tiny')],
                              env=env, capture_output=True, text=True, timeout=30)
    assert refused.returncode != 0
    result_path.write_bytes(before)
    for scenario, expected in [('privileged', 'Privileged'), ('confirmation', 'Confirmation'),
                               ('wrong_source', 'identity'), ('wrong_answer', 'supervision')]:
        bad = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/run_intent_learning.py'),
                              'fixture', '--output', str(output / scenario), '--scenario', scenario],
                             env=env, capture_output=True, text=True, timeout=30)
        assert bad.returncode != 0 and expected in bad.stderr, bad.stderr
        assert not (output / scenario / 'result.json').exists()
    receipt = dict(status='passed', real_models_loaded=False, synthetic_tensor_training=True,
                   checks=['matched initialized parameters and episode order',
                           'both intents every epoch', 'zero answer bits preserve anchor features',
                           'raw anchor swap invariance', 'target kwargs refused',
                           'copied heads/adapter gradients, frozen base',
                           'independent raw/filtered selection and exact reload',
                           'primary raw feedback and retained intervals/scores',
                           'exact remaining-error/swap/seed/IoU/ceiling gate arithmetic',
                           'privileged inputs/confirmation/wrong source/changed answer refused',
                           'cached endpoint/selection/gate verification and altered total refused'])
    with (output / 'receipt.json').open('x') as stream:
        json.dump(receipt, stream, indent=2)
        stream.write('\n')
    return receipt


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    print(json.dumps(run(args.output.resolve()), indent=2))
