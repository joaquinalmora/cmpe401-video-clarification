"""Replay copied generated-video features and decisions using standard-library Python."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text())


def verify(output):
    output = output.resolve()
    if 'Confidential' in output.parts or output.exists():
        raise ValueError('Fresh non-confidential output required')
    manifest = read(ROOT / 'manifest.json')
    for name, expected in manifest['files'].items():
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError('Copied replay file differs: ' + name)
    sys.path.insert(0, str(ROOT))
    from replay_engine import long_video, long_video_index
    for module in [long_video, long_video_index]:
        if not Path(module.__file__).resolve().is_relative_to(ROOT / 'replay_engine'):
            raise ValueError('Replay engine import escaped the bundle')
    features = read(ROOT / 'features.json')
    recorded = read(ROOT / 'index.json')
    computed = long_video_index.score(features)
    differences = [abs(a-b) for a,b in zip(computed['frame_cosines'], recorded['frame_cosines'], strict=True)]
    differences += [abs(a['relevance']-b['relevance']) for a,b in
                    zip(computed['index']['entries'], recorded['index']['entries'], strict=True)]
    if max(differences) > 1e-12:
        raise ValueError('Recorded cosine/mean values differ beyond 1e-12')
    # Only floating-point scores receive tolerance; provenance/counts remain exact.
    computed['frame_cosines'] = recorded['frame_cosines']
    computed['index']['entries'] = recorded['index']['entries']
    if computed != recorded:
        raise ValueError('Feature identity or index metadata differs')
    trace = read(ROOT / 'trace.json')
    if trace['input']['coarse_index'] != recorded['index']:
        raise ValueError('Decision trace does not use the recorded feature index')
    state = long_video.replay(trace)
    receipt = dict(status='verified', evidence_mode=manifest['evidence_mode'],
                   coarse_frames=len(features['frame_times']), events=len(trace['events']),
                   selected=state['selected'], max_cosine_or_mean_difference=max(differences),
                   new_model_calls=0, encoder_reproduction=False, quality_scored=False,
                   manifest_sha256=hashlib.sha256((ROOT/'manifest.json').read_bytes()).hexdigest(),
                   scope='Recorded feature arithmetic and coordinator decisions; unsigned local integrity hashes')
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x') as stream:
        stream.write(json.dumps(receipt, indent=2, allow_nan=False)+'\n')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    print(json.dumps(verify(parser.parse_args().output), indent=2))
