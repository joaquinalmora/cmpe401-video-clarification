"""Bind an already performed sample inspection to completed collection evidence.

This is specific to policy-oracle-v1 and its retained inspection notes. It does not
perform human review or create semantic labels. Run only after viewing its samples.
"""
import importlib.metadata
import json
import platform
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from clarify_video.data import ROOT, digest, source_video_id, write_json
from clarify_video.policy import validate_policy_dataset


def main():
    folder = ROOT / 'reports/policy-oracle-v1'
    manifest = json.loads((folder / 'manifest.json').read_text())
    dataset = json.loads((folder / 'dataset.json').read_text())
    inspection = json.loads((folder / 'inspection-notes.json').read_text())
    if dataset['manifest_sha256'] != digest(folder / 'manifest.json'):
        raise ValueError('Manifest changed after inference')
    annotation = ROOT / 'vendor/moment_detr/data'
    train_path = annotation / 'highlight_train_release.jsonl'
    val_path = annotation / 'highlight_val_release.jsonl'
    if manifest['annotation_sha256'] != digest(train_path) or manifest['validation_annotation_sha256'] != digest(val_path):
        raise ValueError('Original annotations changed')
    train = {row['qid']: row for row in map(json.loads, train_path.read_text().splitlines())}
    val_sources = {source_video_id(row['vid']) for row in map(json.loads, val_path.read_text().splitlines())}
    for selected in manifest['train'] + manifest['dev']:
        original = train[selected['qid']]
        for field in ['vid', 'query', 'duration', 'relevant_windows']:
            if selected[field] != original[field]:
                raise ValueError('Manifest row differs from original training annotation')
    structural = validate_policy_dataset(manifest, dataset, val_sources)
    expected = []
    for category in ['first_correct', 'repairable', 'unrepairable']:
        expected += [row['qid'] for row in dataset['rows']
                     if row['split'] == 'train' and row['oracle']['category'] == category][:3]
    if len(expected) != 9 or [row['qid'] for row in inspection['cases']] != expected:
        raise ValueError('Inspection is not the fixed category-stratified training sample')
    for row in dataset['rows']:
        video = ROOT / 'data/videos' / (row['vid'] + '.mp4')
        if digest(video) != row['video_sha256'] or video.stat().st_size != row['media_bytes']:
            raise ValueError('Media differs from inference-time record')
    write_json(folder / 'audit.json', {
        'status': 'reviewed_for_oracle_pipeline',
        'dataset_sha256': digest(folder / 'dataset.json'),
        'manifest_sha256': digest(folder / 'manifest.json'),
        'inspection_sha256': digest(folder / 'inspection-notes.json'),
        'structural': structural, 'sample_qids': expected,
        'media_hashes_verified': len(dataset['rows']),
        'inspection_kind': inspection['inspector'],
        'conclusion': inspection['conclusion'],
        'human_validated': False,
        'permitted_interpretation': 'Fit annotation-defined oracle opportunity labels. No human usefulness, complete semantic validation, or preview-validity claim.'})
    write_json(folder / 'environment.json', {
        'python': sys.version, 'platform': platform.platform(), 'machine': platform.machine(),
        'packages': {name: importlib.metadata.version(name) for name in ['numpy', 'torch', 'torchvision', 'requests', 'Pillow']},
        'device': 'CPU', 'localizer_threads': 4,
        'timing': 'Cumulative active collection includes model loading, downloads, inference, timeouts and progress writes; excludes pauses between runs and sample inspection.'})
    print(json.dumps(structural, indent=2))


if __name__ == '__main__':
    main()
