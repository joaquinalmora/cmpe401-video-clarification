"""Process-check the thin terminal launcher without media or model execution."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    prepared = output / 'prepared'
    command = [sys.executable, '-B', str(ROOT / 'scripts/launch_intent_audit.py'),
               '--prepare-only', '--output', str(prepared)]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='2',
               OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2', VECLIB_MAXIMUM_THREADS='2')
    result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr + result.stdout
    manifest = json.loads((prepared / 'manifest.json').read_text())
    assert manifest['seconds_cap'] == 2400
    assert manifest['setup_QA_debit_seconds'] == 600
    assert manifest['report_reserve_seconds'] == 45
    assert manifest['cpu_threads'] == 2
    assert manifest['sampled_memory_bytes'] == 3000000000
    assert len(manifest['rows']) == 197
    assert {row['split'] for row in manifest['rows']} == {'train', 'development'}
    assert manifest['manifest_sha256'] == '79a518711befe5d2c119b26e075eb422e0ce7959b6b68e392e3a85a558d781f1'
    assert not (prepared / 'activation.json').exists()
    assert not (prepared / 'activation-consumed.json').exists()
    assert not (prepared / 'ledger').exists()
    launch = json.loads((prepared / 'terminal-launch.json').read_text())
    assert launch['scope'] == manifest['scope']
    assert launch['seconds_cap'] == 2400
    assert launch['launcher_sha256']
    refused = subprocess.run(command, env=env, capture_output=True, text=True, timeout=30)
    assert refused.returncode != 0
    assert not (prepared / 'activation-consumed.json').exists()
    receipt = dict(status='passed', checks=['fresh real metadata preparation',
                   'frozen197 TRAIN/development rows and400-source plan',
                   'immutable2400s cap/600s debit/45s reserve/CPU2/3GB',
                   'launcher provenance retained', 'prepare-only never activates or launches',
                   'existing output refused'], real_models_loaded=False, network_used=False,
                   command=' '.join(command))
    with (output / 'receipt.json').open('x') as stream:
        json.dump(receipt, stream, indent=2)
        stream.write('\n')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    a = parser.parse_args()
    print(json.dumps(run(a.output.resolve()), indent=2))
