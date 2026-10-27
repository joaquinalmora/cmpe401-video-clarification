"""Run the actual fixture API/replay flow in a source copy without a model venv.

Supply a freshly installed six-package controller. This test never installs
packages, loads a model, opens existing browser profiles or reads datasets.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(output, python):
    if 'Confidential' in output.parts or not output.is_relative_to(ROOT / 'outputs'):
        raise ValueError('Use a fresh implementation output directory')
    output.mkdir(parents=True, exist_ok=False)
    project = output / 'source/video-clarification'
    project.mkdir(parents=True)
    for directory in ['src', 'scripts', 'tests', 'docs', 'web']:
        shutil.copytree(ROOT / directory, project / directory,
                        ignore=shutil.ignore_patterns('Confidential', '__pycache__', '.DS_Store'))
    for name in ['requirements-studio-control.lock.txt', 'requirements-studio-standalone.lock.txt']:
        shutil.copyfile(ROOT / name, project / name)
    hashes = {str(p.relative_to(project)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in project.rglob('*') if p.is_file()}
    assert not (project / '.venv').exists()
    assert not (project.parent / 'time-series-benchmark').exists()
    env = os.environ | dict(PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='2',
                            OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2', VECLIB_MAXIMUM_THREADS='2')
    env.pop('PYTHONPATH', None)
    probe = subprocess.run([str(python), '-I', '-B', '-c',
        "import importlib.metadata as m,importlib.util,json; "
        "print(json.dumps({'packages':{n:m.version(n) for n in "
        "['psutil','requests','certifi','charset-normalizer','idna','urllib3']},"
        "'scientific_available':{n:importlib.util.find_spec(n) is not None for n in "
        "['numpy','scipy','torch','tensorflow']}}))"],
        capture_output=True, text=True, env=env, timeout=15)
    (output / 'environment.log').write_text(probe.stdout + probe.stderr)
    assert probe.returncode == 0, probe.stderr
    environment = json.loads(probe.stdout)
    expected = dict(line.strip().split('==') for line in
                    (project / 'requirements-studio-standalone.lock.txt').read_text().splitlines()
                    if line.strip() and not line.startswith('#'))
    assert environment['packages'] == expected, environment
    assert not any(environment['scientific_available'].values()), environment
    command = [str(python), '-I', '-B', str(project / 'tests/e2e_video_studio.py'),
               '--output', str(project / 'outputs/first-use'), '--transport', 'stdio']
    result = subprocess.run(command, capture_output=True, text=True, env=env, timeout=90)
    (output / 'flow.log').write_text(result.stdout + result.stderr)
    assert all(hashlib.sha256((project / name).read_bytes()).hexdigest() == digest
               for name, digest in hashes.items()), 'The fixture flow modified copied source'
    receipt = dict(status='passed' if result.returncode == 0 else 'failed', command=command,
                   environment=environment, copied_source_files=len(hashes), source_sha256=hashes,
                   copied_sources_unchanged=True, model_environment_present=False,
                   model_assets_present=False, participant_storage_access=False,
                   real_model_calls=0, transport='stdio; browser/TCP acceptance is separate',
                   flow_returncode=result.returncode)
    if result.returncode == 0:
        receipt['flow'] = json.loads((project / 'outputs/first-use/receipt.json').read_text())
        controls = list((project / 'outputs/first-use/prepared/sessions').glob('*/**/config.json'))
        assert len(controls) == 2
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    assert result.returncode == 0, (output / 'flow.log').read_text()[-4000:]
    return dict(status='passed', checks=len(receipt['flow']['checks']),
                copied_source_files=len(hashes), real_model_calls=0, output=str(output))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--python', type=Path, required=True, help='Isolated lightweight controller Python')
    args = parser.parse_args()
    print(json.dumps(run(args.output.resolve(), args.python.absolute()), indent=2))
