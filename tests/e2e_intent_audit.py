"""Repeatable synthetic process audit; never load released models or real outcomes."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    checks = []
    for scenario in ['complete', 'missing_media', 'support_failure', 'ceiling',
                     'no_episodes', 'failure', 'crop_failure', 'hard_exit', 'source_timeout', 'monitor_failure', 'watcher_error']:
        case = output / scenario
        command = [sys.executable, '-B', str(ROOT / 'scripts/run_intent_audit.py'),
                   'fixture', '--output', str(case), '--scenario', scenario]
        result = subprocess.run(command, capture_output=True, text=True, timeout=90,
                                env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1',
                                     'OMP_NUM_THREADS': '2', 'OPENBLAS_NUM_THREADS': '2',
                                     'MKL_NUM_THREADS': '2', 'VECLIB_MAXIMUM_THREADS': '2'})
        assert result.returncode == 0, result.stderr + result.stdout
        summary = json.loads((case / 'fixture-summary.json').read_text())
        assert summary['ledger_reconciled']
        assert summary['owned_children_ended']
        assert summary['activation_replay_refused']
        assert summary['activation_expiry_refused']
        assert summary['process_tree_enforcement_exercised']
        assert not summary['fitting_activated']
        assert summary['confirmation_not_inspected'] == 120
        if scenario in ['failure', 'crop_failure', 'hard_exit', 'source_timeout', 'monitor_failure', 'watcher_error']:
            assert summary['status'] == 'execution_incomplete', summary
            assert 'support_gate_status' not in summary
            if scenario == 'monitor_failure':
                assert summary['partial_execution']['original']['progress']['attempted'] == []
                prepared = case / 'course/video-clarification/outputs/audit'
                control = json.loads((prepared / 'original/control.json').read_text())
                assert control['termination_reason'] == 'supervisor_exception'
                assert control['cleanup']['clean']
            if scenario == 'watcher_error':
                prepared = case / 'course/video-clarification/outputs/audit'
                control = json.loads((prepared / 'original/control.json').read_text())
                assert control['termination_reason'] == 'controller_monitor_error'
                assert control['cleanup']['clean']
        else:
            assert summary['status'] == 'complete', summary
            assert summary['original_sources'] == 280
            assert summary['denominator'] == 400
            assert summary['crop_execution_verified']
            if scenario == 'complete':
                assert summary['paired_episodes'] == 560
                assert summary['counts'] == {'train': 200, 'development': 80}
                assert summary['support_gate_status'] == 'support_passed_pending_resource_and_protocol_review'
            elif scenario == 'missing_media':
                assert summary['paired_episodes'] == 558
                assert summary['screening']['missing_predictions'] == 1
            elif scenario in ['support_failure', 'no_episodes']:
                assert summary['support_gate_status'] == 'insufficient_support'
            else:
                assert summary['support_gate_status'] == 'cheap_control_ceiling'
            prepared = case / 'course/video-clarification/outputs/audit'
            verified = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/run_intent_audit.py'),
                                       'verify', '--prepared', str(prepared)],
                                      capture_output=True, text=True, timeout=30)
            assert verified.returncode == 0, verified.stderr
            if scenario == 'complete':
                # Integrity checks must reject changes through the public offline CLI.
                for relative in ['controls.json', 'crop/result.json', 'predictions.json',
                                 'original-job.json', 'crop-job.json', 'original/config.json',
                                 'manifest.json', 'ledger/plan.json', 'ledger/state.json', 'activation-consumed.json']:
                    path = prepared / relative
                    before = path.read_bytes()
                    path.write_bytes(before + b' ')
                    refused = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/run_intent_audit.py'),
                                              'verify', '--prepared', str(prepared)], capture_output=True, text=True, timeout=30)
                    assert refused.returncode != 0, relative
                    path.write_bytes(before)
                    checks.append('tamper-' + relative)
                # Workers reject privileged/confirmation fields before requiring a launch receipt.
                worker_cfg = json.loads((prepared / 'original/config.json').read_text())
                original_job = json.loads((prepared / 'original-job.json').read_text())
                import copy
                import hashlib
                for name, alter in [
                    ('target-field', lambda j: j['rows'][0].update(target=[0., 2.])),
                    ('confirmation', lambda j: j['rows'][0].update(split='confirmation')),
                    ('wrong-source', lambda j: j['rows'][0].update(source_video_id='wrong')),
                ]:
                    changed = copy.deepcopy(original_job)
                    alter(changed)
                    folder = case / name
                    folder.mkdir()
                    job_path = folder / 'job.json'
                    job_path.write_text(json.dumps(changed))
                    cfg = dict(worker_cfg, job_path=str(job_path), job_sha256=hashlib.sha256(job_path.read_bytes()).hexdigest())
                    (folder / 'config.json').write_text(json.dumps(cfg))
                    refused = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/run_intent_audit.py'),
                                              '--worker', '--output', str(folder), '--stop-at', '0'], capture_output=True, text=True, timeout=10)
                    assert refused.returncode != 0 and not (folder / 'result.json').exists(), name
                    assert any(s in refused.stderr for s in ['Privileged', 'Confirmation', 'identity differs']), refused.stderr
                    checks.append(name)
        checks.append(scenario)
    receipt = dict(status='passed', checks=checks, mode='synthetic_processes_only',
                   real_data_scored=False, output=str(output))
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.output.resolve()), indent=2))
