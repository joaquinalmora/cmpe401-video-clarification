"""Archive freeze metadata without weights; restore byte-identical local artifacts."""
import hashlib
import json
from pathlib import Path

from .data import digest, write_json

NAME = 'policy-followup-v2'


def read(path):
    return json.loads(Path(path).read_text())


def serialized_hash(value):
    return hashlib.sha256((json.dumps(value, indent=2, allow_nan=False) + '\n').encode()).hexdigest()


def archive(root):
    root = Path(root)
    folder = root / 'reports' / NAME
    record = read(folder / 'frozen.json')
    original = read(root / 'outputs/policy-oracle-v1/policy.json')
    if record['model'] != dict(original, threshold=record['learned_threshold']):
        raise ValueError('Frozen model cannot be reconstructed from original policy')
    model_hash = serialized_hash(record['model'])
    if model_hash != digest(root / 'outputs' / NAME / 'policy.json'):
        raise ValueError('Local policy differs from freeze')
    record['model'] = None
    public = {'frozen_sha256': digest(folder / 'frozen.json'), 'policy_sha256': model_hash,
              'record': record, 'restoration': 'Restore original v1 policy, then replace only its threshold with the recorded learned_threshold.'}
    path = folder / 'freeze-record.json'
    if path.exists() and read(path) != public:
        raise ValueError('Refusing to overwrite a different archived freeze')
    write_json(path, public)
    return public


def restore(root):
    root = Path(root)
    folder = root / 'reports' / NAME
    public = read(folder / 'freeze-record.json')
    record = public['record']
    if record['model'] is not None:
        raise ValueError('Public freeze metadata must not contain weights')
    original = read(root / 'outputs/policy-oracle-v1/policy.json')
    record['model'] = dict(original, threshold=record['learned_threshold'])
    targets = [(folder / 'frozen.json', record, public['frozen_sha256']),
               (root / 'outputs' / NAME / 'policy.json', record['model'], public['policy_sha256'])]
    # Validate both reconstructed artifacts before creating either file.
    for path, value, expected in targets:
        if serialized_hash(value) != expected or (path.exists() and digest(path) != expected):
            raise ValueError('Reconstruction or existing artifact differs from recorded hash')
    for path, value, _ in targets:
        if not path.exists():
            write_json(path, value)
    return {'matches': True, 'frozen_sha256': public['frozen_sha256'], 'policy_sha256': public['policy_sha256']}
