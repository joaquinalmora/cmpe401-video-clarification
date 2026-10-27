"""Synthetic process proof for the long-video model-side helper boundary.

No live helper is called. Failures include local/global coordinate confusion,
foreign bytes/durations, injected privileged fields, changed mode and deadlines.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = ['torch', 'numpy', 'scipy', 'clip', 'tensorflow', 'transformers', 'jax', 'sklearn']


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    source = output / 'generated-300.mp4'
    generation = ['ffmpeg', '-v', 'error', '-nostdin', '-f', 'lavfi', '-i',
        'color=black:s=320x180:r=2:d=300', '-vf',
        "drawbox=x=0:y=0:w=iw:h=ih:color=white:t=fill:enable='gte(t,149)*lt(t,151)'",
        '-an', '-c:v', 'libx264', '-threads', '1', '-filter_threads', '1', '-pix_fmt', 'yuv420p', str(source)]
    subprocess.run(generation, check=True, capture_output=True, timeout=30)
    source_sha = hashlib.sha256(source.read_bytes()).hexdigest()

    def worker(name, kind, request=None, expired=False, success=True):
        stage = output / name; stage.mkdir()
        cmd = [sys.executable, '-I', '-B', str(Path(__file__).resolve()), '--worker', kind,
               '--source', str(source), '--output', str(stage)]
        if request is not None:
            path = output / (name + '-request.json'); path.write_text(json.dumps(request) + '\n')
            cmd += ['--request', str(path)]
        if expired: cmd += ['--expired']
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=100,
            env=os.environ | {'PYTHONDONTWRITEBYTECODE': '1', 'OMP_NUM_THREADS': '2', 'OPENBLAS_NUM_THREADS': '2'})
        (output / (name + '.log')).write_text(result.stdout + result.stderr)
        assert (result.returncode == 0) == success, result.stdout + result.stderr
        if not success:
            assert not (stage / 'result.json').exists()
            return
        assert json.loads((stage / 'imports.json').read_text()) == []
        return json.loads((stage / 'result.json').read_text())

    coarse = worker('coarse', 'coarse')
    assert coarse['status'] == 'complete' and coarse['synthetic_fixture']
    assert coarse['real_model_calls'] == 0 and coarse['real_encoder_calls_confirmed'] == 0
    assert all(value == 0 for value in coarse['encoder_requests'].values())
    features = json.loads(Path(coarse['features_path']).read_text())
    assert len(features['video_features']) == 150 and features['frame_times'] == list(range(0, 300, 2))
    assert features['query_feature'] == [1, 0] + [0] * 510
    assert features['video_features'][74] == [0, 1] + [0] * 510
    assert features['video_features'][75][0] > .9 and features['video_features'][76] == [0, 1] + [0] * 510
    assert hashlib.sha256(Path(coarse['features_path']).read_bytes()).hexdigest() == coarse['features_sha256']
    assert hashlib.sha256(Path(coarse['frames_manifest_path']).read_bytes()).hexdigest() == coarse['frames_manifest_sha256']
    before = (output / 'coarse/result.json').read_bytes()
    repeated = subprocess.run([sys.executable, '-I', '-B', str(Path(__file__).resolve()), '--worker', 'coarse',
        '--source', str(source), '--output', str(output / 'coarse')], capture_output=True, text=True, timeout=15)
    assert repeated.returncode != 0 and (output / 'coarse/result.json').read_bytes() == before
    worker('coarse-expired', 'coarse', expired=True, success=False)
    checks = ['Actual300s frames create150 explicit synthetic global vectors with provenance and zero ML imports/forwards']

    for duration in [150, 60]:
        clip = output / f'window-{duration}.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-threads', '1', '-i', str(source),
            '-ss', '120', '-t', str(duration), '-an', '-c:v', 'libx264', '-threads', '1',
            '-filter_threads', '1', '-pix_fmt', 'yuv420p', str(clip)], check=True, capture_output=True, timeout=30)
        request = dict(backend='synthetic_long_window', operation='initial', query='Synthetic flash query',
            duration=duration, media_path=str(clip), video_sha256=hashlib.sha256(clip.read_bytes()).hexdigest(),
            checkpoint_sha256='b' * 64, region=[0, duration], cache_directory=str(output / 'cache'),
            fixture_scenario='normal', fixture_delay=.2)
        result = worker('retrieve-' + str(duration), 'retrieve', request)
        assert result['status'] == 'complete' and result['real_model_calls'] == 0
        assert result['prediction']['candidates'] == [dict(start=20,end=30,score=.8),dict(start=duration-30,end=duration-20,score=.7)]
        assert result['prediction']['region'] == [0, duration] and result['prediction']['backend'] == 'synthetic_long_window'
    checks.append('Separate synthetic long-window retrieval returns local150s/60s coordinates without relaxing the old12s backend')
    for name, change in [('wrong-hash', {'video_sha256': 'f' * 64}), ('wrong-duration', {'duration': 59}),
        ('target', {'target': [20,30]}), ('wrong-backend', {'backend': 'moment_detr'}),
        ('recovery', {'operation': 'recovery'}), ('wrong-region', {'region': [1,60]})]:
        worker('deny-' + name, 'retrieve', request | change, success=False)
    worker('retrieve-expired', 'retrieve', request, expired=True, success=False)
    assert hashlib.sha256(source.read_bytes()).hexdigest() == source_sha
    checks.append('Foreign bytes/duration/backend, privileged fields, recovery/global-region confusion and expired deadlines refuse results')
    receipt = dict(status='passed', checks=checks, synthetic_fixture=True, real_model_calls=0,
        live_path_executed=False, source_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [ROOT / 'src/clarify_video/long_video_model.py', Path(__file__).resolve()]})
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--worker', choices=['coarse', 'retrieve'])
    parser.add_argument('--source', type=Path)
    parser.add_argument('--request', type=Path)
    parser.add_argument('--expired', action='store_true')
    args = parser.parse_args()
    if args.worker:
        sys.path.insert(0, str(ROOT / 'src'))
        from clarify_video import long_video_model
        stop_at = time.time() - 1 if args.expired else time.time() + 90
        if args.worker == 'coarse':
            long_video_model.coarse(args.source, 'generated-model-fixture', 'Synthetic flash query', args.output, stop_at, 'synthetic')
        else:
            long_video_model.retrieve(json.loads(args.request.read_text()), args.output, stop_at, 'synthetic')
        loaded = [name for name in FORBIDDEN if name in sys.modules]
        (args.output / 'imports.json').write_text(json.dumps(loaded))
        assert not loaded, loaded
    else:
        print(json.dumps(run(args.output.resolve()), indent=2))
