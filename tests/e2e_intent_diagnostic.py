"""Process checks of the fixed TRAIN-only capacity diagnostic, using tiny random tensors."""
import argparse
import hashlib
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
    checks = []

    def invoke(name, scenario='valid'):
        command = [sys.executable, '-B', str(ROOT / 'scripts/run_intent_diagnostic.py'),
                   'fixture', '--output', str(output / name), '--scenario', scenario]
        result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=90)
        (output / (name + '.log')).write_text(result.stdout + result.stderr)
        return result

    good = invoke('valid')
    assert good.returncode == 0, good.stderr
    result = json.loads((output / 'valid/result.json').read_text())
    assert result['status'] == 'complete' and result['tiny'] is True
    assert result['epochs'] == 2 and result['seed'] == 641
    assert result['updates'] == 32 and result['expected_updates'] == 32
    assert result['source_count'] == 4 and result['episode_count'] == 8
    assert result['primary_endpoint'] == 'train_fully_resolved_pairs'
    assert 0 <= result['capacity']['fully_resolved_pairs'] <= 4
    assert result['capacity']['source_count'] == 4
    assert all(result['training_integrity'].values()), result['training_integrity']
    checks.extend(['fixed final-epoch endpoint and all paired updates',
                   'matched initialization/order and frozen-base integrity',
                   'answer-bit isolation, anchor invariance and exact paired swaps',
                   'final checkpoint reload and retained raw intervals'])
    verify = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/run_intent_diagnostic.py'),
                             'verify', '--output', str(output / 'valid')],
                            env=env, capture_output=True, text=True, timeout=30)
    assert verify.returncode == 0, verify.stderr
    path = output / 'valid/result.json'
    before = path.read_bytes()
    changed = json.loads(before)
    changed['capacity']['fully_resolved_pairs'] += 1
    path.write_text(json.dumps(changed))
    bad_verify = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/run_intent_diagnostic.py'),
                                 'verify', '--output', str(output / 'valid')],
                                env=env, capture_output=True, text=True, timeout=30)
    assert bad_verify.returncode != 0
    path.write_bytes(before)
    changed = json.loads(before)
    changed['training_integrity'] = {}
    path.write_text(json.dumps(changed))
    empty_integrity = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/run_intent_diagnostic.py'),
                                     'verify', '--output', str(output / 'valid')],
                                    env=env, capture_output=True, text=True, timeout=30)
    assert empty_integrity.returncode != 0
    path.write_bytes(before)
    checks.append('cached pair-capacity reconstruction and altered endpoint refusal')
    for scenario, expected in [('development', 'TRAIN'), ('confirmation', 'TRAIN'),
                               ('target_input', 'Privileged'), ('candidate_target', 'Privileged'), ('wrong_query', 'Paired'),
                               ('missing_episode', 'paired'), ('wrong_answer', 'answer')]:
        bad = invoke(scenario, scenario)
        assert bad.returncode != 0 and expected.lower() in bad.stderr.lower(), bad.stderr
        assert not (output / scenario / 'result.json').exists()
    checks.append('development, confirmation, target, query, pair and answer refusals')
    interrupted = invoke('interrupted', 'interrupted')
    assert interrupted.returncode != 0
    partial = json.loads((output / 'interrupted/result.json').read_text())
    assert partial['status'] == 'execution_incomplete'
    assert partial['capacity'] is None and partial['updates'] < partial['expected_updates']
    checks.append('interruption remains incomplete without scientific endpoint')
    repeat = invoke('valid')
    assert repeat.returncode != 0
    checks.append('existing evidence refused')
    refused = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/run_intent_diagnostic.py'),
                              'fixture', '--output', str(output / 'tuned'), '--epochs', '3'],
                             env=env, capture_output=True, text=True, timeout=10)
    assert refused.returncode != 0 and 'unrecognized arguments' in refused.stderr
    checks.append('public CLI refuses schedule retuning')
    # Exercise the actual worker entrypoint: unsafe input paths must fail before opening them.
    case = output / 'worker-path-boundary'
    prepared = case / 'prepared'
    prepared.mkdir(parents=True)
    import runpy
    runner = runpy.run_path(str(ROOT / 'scripts/run_intent_diagnostic.py'))
    audit = runner['AUDIT']
    rows = [dict(source_video_id='synthetic-' + str(i),
                 cache_path=str(audit / 'original' / f'case-{i:04}' / 'features.npz'),
                 prediction_path=str(audit / 'original' / f'case-{i:04}' / 'prediction.json'))
            for i in range(4)]
    manifest = dict(scope=runner['SCOPE'], project_root=str(ROOT), **runner['FIXED'],
                    source_sha256={}, input_sha256={str(audit / 'unselected-must-not-open.json'): '0'*64},
                    selected_sources=[row['source_video_id'] for row in rows], cache_rows=rows,
                    baseline_checkpoint=str(ROOT / 'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt'))
    (prepared / 'manifest.json').write_text(json.dumps(manifest))
    (prepared / 'activation-consumed.json').write_text('{}')
    cfg = dict(prepared=str(prepared),
               manifest_sha256=hashlib.sha256((prepared / 'manifest.json').read_bytes()).hexdigest(),
               activation_sha256=hashlib.sha256((prepared / 'activation-consumed.json').read_bytes()).hexdigest())
    (case / 'config.json').write_text(json.dumps(cfg))
    blocked = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/run_intent_diagnostic.py'),
                              '--worker', '--output', str(case), '--stop-at', '0'],
                             env=env, capture_output=True, text=True, timeout=10)
    (case / 'refusal.log').write_text(blocked.stdout + blocked.stderr)
    assert blocked.returncode != 0 and 'TRAIN worker input paths' in blocked.stderr, blocked.stderr
    checks.append('actual worker refuses unselected paths before opening them')
    receipt = dict(status='passed', checks=checks, check_count=len(checks),
                   real_models_loaded=False, synthetic_tensor_training=True,
                   development_scored=False, confirmation_scored=False)
    with (output / 'receipt.json').open('x') as stream:
        json.dump(receipt, stream, indent=2)
        stream.write('\n')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.output.resolve()), indent=2))
