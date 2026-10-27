"""Validate cached intent-audit inputs without collection, inference or fitting.

This adds checks around the preserved metadata scorer; it does not replace or
edit hash-bound historical code. Crop execution still requires independent
review. A structural pass never authorizes training or confirmation access.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_json(path):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError('Duplicate JSON key: ' + key)
            value[key] = item
        return value

    def nonfinite(value):
        raise ValueError('Nonfinite JSON value: ' + value)

    return json.loads(Path(path).read_text(), object_pairs_hook=unique,
                      parse_constant=nonfinite)


def write_json(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def verify(project_root, prepared, manifest_sha256, predictions, episodes,
           controls, output):
    project_root, prepared, predictions, episodes, controls, output = map(
        lambda p: Path(p).resolve(),
        (project_root, prepared, predictions, episodes, controls, output))
    if output.exists():
        raise ValueError('Preflight output already exists; no replacement')
    manifest_path = prepared / 'manifest.json'
    if digest(manifest_path) != manifest_sha256:
        raise ValueError('Manifest differs from the independently frozen hash')
    manifest = load_json(manifest_path)
    if (manifest['scope'] != 'video-intent-metadata-only'
            or manifest['candidate_source_count'] != 400
            or manifest['split_counts'] != dict(train=200, development=80,
                                                confirmation=120)
            or manifest['confirmation_outcomes_closed'] is not True
            or manifest['no_replacement'] is not True
            or manifest['source_pool_precedes_eligibility'] is not True):
        raise ValueError('Invalid frozen study structure or confirmation closure')
    rows = manifest['rows']
    if (len(rows) != 400
            or len({r['source_video_id'] for r in rows}) != 400
            or [r['split'] for r in rows] !=
            ['train'] * 200 + ['development'] * 80 + ['confirmation'] * 120):
        raise ValueError('Frozen 400-source membership/split sequence changed')
    source_path = project_root / 'scripts/prepare_intent_study.py'
    if digest(source_path) != manifest['preparation_source_sha256']:
        raise ValueError('Historical preparation source changed')
    annotations = Path(manifest['annotation_path'])
    exclusions_path = Path(manifest['exclusions_path'])
    if (annotations.name != 'highlight_train_release.jsonl'
            or digest(annotations) != manifest['annotation_sha256']
            or digest(exclusions_path) != manifest['exclusions_sha256']):
        raise ValueError('Frozen TRAIN annotation/exclusion inputs changed')
    exclusions = load_json(exclusions_path)
    if (exclusions['scope'] != 'all_prior_planned_source_groups'
            or exclusions.get('independently_verified') is not True
            or exclusions.get('source_identity_only') is not True
            or exclusions.get('participant_answers_read') is not False
            or exclusions.get('final_outcomes_read') is not False):
        raise ValueError('Reviewed source-only exclusion inventory required')
    if {r['source_video_id'] for r in rows} & set(exclusions['source_ids']):
        raise ValueError('Frozen pool overlaps prior planned sources')
    # Read these through the strict parser before using the frozen decoder.
    prediction_rows = load_json(predictions)
    supplied_episodes = load_json(episodes)
    supplied_controls = load_json(controls)
    for prediction in prediction_rows:
        candidates = prediction['candidates']
        if any(a['score'] < b['score']
               for a, b in zip(candidates, candidates[1:])):
            raise ValueError('Original candidates are not in descending score order')
    paths = [manifest_path, source_path, annotations, exclusions_path,
             predictions, episodes, controls,
             project_root / 'src/clarify_video/feedback_protocol.py',
             project_root / 'src/clarify_video/metrics.py',
             project_root / 'src/clarify_video/__init__.py']
    bindings = {str(p): digest(p) for p in paths}
    spec = importlib.util.spec_from_file_location('_frozen_intent_preparation',
                                                 source_path)
    frozen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(frozen)
    sys.path.insert(0, str(project_root / 'src'))
    try:
        from clarify_video.feedback_protocol import filter_candidate
    finally:
        sys.path.pop(0)
    with tempfile.TemporaryDirectory(prefix='intent-audit-preflight-') as tmp:
        temporary = Path(tmp)
        frozen.episodes(prepared, predictions, temporary / 'episodes')
        rebuilt_path = temporary / 'episodes/episodes.json'
        rebuilt = load_json(rebuilt_path)
        if supplied_episodes != rebuilt:
            raise ValueError('Episodes do not reproduce from frozen plan/predictions')
        for name in ['original', 'same_feedback_filter', 'frozen_crop']:
            if name not in supplied_controls:
                raise ValueError('All three cheap controls required')
        inputs = rebuilt['method_inputs']
        for name in ['original', 'same_feedback_filter']:
            if set(supplied_controls[name]) != set(inputs):
                raise ValueError('Control membership differs: ' + name)
            for episode, item in inputs.items():
                selected = (item['candidates'][0] if name == 'original' else
                            filter_candidate(item['candidates'], item['shown'],
                                             item['response']))
                expected = {key: selected[key] for key in ['start', 'end', 'score']}
                if supplied_controls[name][episode] != expected:
                    raise ValueError('Control does not reproduce: ' + name)
        frozen.audit_eligibility(episodes, controls, temporary / 'audit')
        feasibility_path = temporary / 'audit/feasibility.json'
        feasibility = load_json(feasibility_path)
        if any(digest(path) != expected for path, expected in bindings.items()):
            raise ValueError('Input/source changed during preflight')
        result = dict(
            status='structure_verified_pending_crop_execution_review',
            manifest_sha256=manifest_sha256, input_sha256=bindings,
            preflight_source_sha256=digest(Path(__file__)),
            episodes_reproduced=True,
            original_and_filtered_controls_reproduced=True,
            crop_execution_independently_verified=False,
            support_gate_status=feasibility['status'],
            counts=feasibility['counts'],
            ready_for_fitting_protocol=False, fitting_activated=False,
            confirmation_outcomes_closed=True,
            limitations=[
                'No crop generation or model execution is verified here.',
                'Prediction file provenance requires the future executor receipt.',
                'Exclusion completeness relies on its existing independent review.',
                'No new resource window, training or confirmation is authorized.'])
        output.mkdir(parents=True, exist_ok=False)
        shutil.copyfile(rebuilt_path, output / 'reconstructed-episodes.json')
        shutil.copyfile(feasibility_path, output / 'feasibility.json')
        write_json(output / 'preflight.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ['project-root', 'prepared', 'predictions', 'episodes',
                   'controls', 'output']:
        parser.add_argument('--' + option, type=Path, required=True)
    parser.add_argument('--manifest-sha256', required=True)
    args = parser.parse_args()
    verify(**vars(args))


if __name__ == '__main__':
    main()
