"""Actual generated-video coarse frame-grid proof; no model or dataset access."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / 'scripts/prepare_long_video_frames.py'


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    source = output / 'generated-300.mp4'
    generation = ['ffmpeg', '-v', 'error', '-nostdin', '-f', 'lavfi', '-i',
                  'color=black:s=320x180:r=2:d=300', '-vf',
                  "drawbox=x=0:y=0:w=iw:h=ih:color=white:t=fill:enable='gte(t,149)*lt(t,151)'",
                  '-an', '-c:v', 'libx264', '-threads', '1', '-filter_threads', '1',
                  '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(source)]
    subprocess.run(generation, check=True, capture_output=True, timeout=30)
    source_sha = hashlib.sha256(source.read_bytes()).hexdigest()
    request = dict(source_id='generated-coarse-frame-fixture', video_sha256=source_sha, duration=300)
    inputs = output / 'request.json'
    inputs.write_text(json.dumps(request) + '\n')
    destination = output / 'prepared'
    command = [sys.executable, '-I', '-B', str(CLI), '--input', str(inputs),
               '--source', str(source), '--output', str(destination)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=100)
    (output / 'preparation.log').write_text(result.stdout + result.stderr)
    assert result.returncode == 0, result.stdout + result.stderr
    manifest_path = destination / 'manifest.json'
    manifest = json.loads(manifest_path.read_text())
    assert manifest['status'] == 'complete'
    assert manifest['frame_count'] == 150 and manifest['frame_times'] == list(range(0, 300, 2))
    assert manifest['canonical_frame_count'] == 9000
    raw = Path(manifest['raw_path']).read_bytes()
    assert len(raw) == 150 * 224 * 224 * 3
    assert hashlib.sha256(raw).hexdigest() == manifest['raw_sha256']
    assert hashlib.sha256(source.read_bytes()).hexdigest() == source_sha
    frame_bytes = 224 * 224 * 3
    center = (112 * 224 + 112) * 3
    levels = {str(i * 2): raw[i * frame_bytes + center] for i in [0, 74, 75, 76, 149]}
    assert levels['0'] < 20 and levels['148'] < 20 and levels['150'] > 230
    assert levels['152'] < 20 and levels['298'] < 20
    assert manifest['real_model_calls'] == 0 and manifest['real_encoder_calls'] == 0
    assert manifest['coordinator_requests_completed'] == 0
    original_manifest = manifest_path.read_bytes()
    repeated = subprocess.run(command, capture_output=True, text=True, timeout=15)
    assert repeated.returncode != 0 and manifest_path.read_bytes() == original_manifest
    wrong = output / 'wrong-request.json'
    wrong.write_text(json.dumps(request | {'video_sha256': 'f' * 64}))
    denied = subprocess.run([sys.executable, '-I', '-B', str(CLI), '--input', str(wrong),
        '--source', str(source), '--output', str(output / 'wrong-source')], capture_output=True, text=True, timeout=15)
    assert denied.returncode != 0 and not (output / 'wrong-source').exists()
    fakebin = output / 'fakebin'; fakebin.mkdir()
    fake = fakebin / 'ffmpeg'
    fake.write_text('#!' + sys.executable + '\nimport time\ntime.sleep(30)\n'); fake.chmod(0o700)
    timeout = output / 'timeout'
    timed = subprocess.run(command[:-1] + [str(timeout), '--seconds-cap', '1'],
        capture_output=True, text=True, timeout=10,
        env=os.environ | {'PATH': str(fakebin) + os.pathsep + os.environ['PATH']})
    assert timed.returncode != 0
    failure = json.loads((timeout / 'manifest.json').read_text())
    assert failure['status'] == 'failed' and failure['error']['type'] == 'TimeoutExpired'
    assert failure['frame_count'] is None and failure['coordinator_requests_completed'] == 0
    receipt = dict(status='passed', checks=[
        'Actual CFR30 timeline has9000 frames and exactly150 selected global frames at0,2,...,298',
        'Independent raw RGB probes verify global148 dark,150 bright,152 dark plus first/final frames',
        'Source/raw/request hashes and overwrite/wrong-source refusals preserve evidence',
        'A lower whole-stage timeout retains failed frame-preparation evidence without completing retrieval'],
        pixel_levels=levels, synthetic_fixture=True, real_model_calls=0, real_encoder_calls=0,
        generation_command=generation, preparation_command=command,
        source_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in [CLI, Path(__file__).resolve()]},
        manifest_sha256=hashlib.sha256(original_manifest).hexdigest())
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    print(json.dumps(run(parser.parse_args().output.resolve()), indent=2))
