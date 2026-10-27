"""Synthetic process checks for cached intent-audit integrity; no model imports."""
import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def run(project_root):
    checks = []
    with tempfile.TemporaryDirectory(prefix='intent-preflight-e2e-') as directory:
        base = Path(directory)
        root = base / 'project'
        for name in ['scripts/prepare_intent_study.py',
                     'src/clarify_video/__init__.py',
                     'src/clarify_video/feedback_protocol.py',
                     'src/clarify_video/metrics.py']:
            destination = root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(project_root / name, destination)
        source = root / 'scripts/prepare_intent_study.py'
        spec = importlib.util.spec_from_file_location('fixture_preparation', source)
        frozen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(frozen)
        annotations = base / 'highlight_train_release.jsonl'
        annotations.write_text(''.join(json.dumps(dict(
            qid=i, vid=f'fixture-{i:03}_0.0_20.0', query='synthetic query',
            duration=20., relevant_windows=[[0., 2.], [16., 18.]])) + '\n'
            for i in range(410)))
        excluded = base / 'exclusions.json'
        save(excluded, dict(scope='all_prior_planned_source_groups',
                            source_ids=[], input_sha256={},
                            independently_verified=True, source_identity_only=True,
                            participant_answers_read=False, final_outcomes_read=False,
                            synthetic=True))
        prepared = base / 'prepared'
        frozen.plan(annotations, excluded, prepared)
        manifest_path = prepared / 'manifest.json'
        manifest = json.loads(manifest_path.read_text())
        predictions = base / 'predictions.json'
        rows = []
        for i, row in enumerate(manifest['rows'][:280]):
            pair = row['intended_pair']
            shown = pair[i % 2] if i % 3 else [8., 10.]
            candidates = [dict(start=w[0], end=w[1], score=.99 - rank * .01,
                               rank=rank + 1)
                          for rank, w in enumerate([shown, *pair] + [shown] * 7)]
            rows.append(dict(source_video_id=row['source_video_id'],
                             vid=row['vid'], qid=row['qid'], candidates=candidates))
        save(predictions, rows)
        frozen.episodes(prepared, predictions, base / 'episodes')
        episodes_path = base / 'episodes/episodes.json'
        episodes = json.loads(episodes_path.read_text())
        controls = {name: {} for name in
                    ['original', 'same_feedback_filter', 'frozen_crop']}
        for episode, item in episodes['method_inputs'].items():
            compatible = [c for c in item['candidates'] if
                          frozen.relation([c['start'], c['end']], item['shown'])
                          == item['response']]
            selected = max(compatible, key=lambda c: c['score']) if compatible else item['candidates'][0]
            for name in controls:
                candidate = item['candidates'][0] if name == 'original' else selected
                controls[name][episode] = {k: candidate[k] for k in ['start', 'end', 'score']}
        controls_path = base / 'controls.json'
        save(controls_path, controls)

        def invoke(name, ok=True, expected=None, frozen_hash=None):
            output = base / name
            command = [sys.executable, '-I', '-S', '-B',
                       str(ROOT / 'scripts/preflight_intent_audit.py'),
                       '--project-root', str(root), '--prepared', str(prepared),
                       '--manifest-sha256', frozen_hash or sha(manifest_path),
                       '--predictions', str(predictions), '--episodes', str(episodes_path),
                       '--controls', str(controls_path), '--output', str(output)]
            result = subprocess.run(command, capture_output=True, text=True, timeout=20)
            if ok:
                assert result.returncode == 0, result.stderr
            else:
                assert result.returncode != 0, name + ': unsafe input accepted'
                if expected:
                    assert expected in result.stderr, result.stderr
                if name != 'valid':
                    assert not output.exists(), name + ': failed validation wrote output'
            checks.append(name)
            return output

        output = invoke('valid')
        verified = json.loads((output / 'preflight.json').read_text())
        assert verified['counts'] == dict(train=200, development=80)
        assert verified['episodes_reproduced']
        assert verified['original_and_filtered_controls_reproduced']
        assert not verified['crop_execution_independently_verified']
        assert not verified['ready_for_fitting_protocol']
        assert not verified['fitting_activated']
        invoke('valid', ok=False, expected='already exists')
        invoke('bad-manifest-hash', ok=False, expected='frozen hash', frozen_hash='0' * 64)
        episode = next(iter(episodes['labels']))
        for name, mutate in [
            ('altered-target', lambda e: e['labels'][episode].update(target=[4., 6.])),
            ('altered-screening', lambda e: e['screening'].update(candidate_sources=2)),
            ('altered-query', lambda e: e['method_inputs'][episode].update(qid=-1)),
            ('altered-answer', lambda e: e['method_inputs'][episode].update(response='overlap')),
            ('privileged-input', lambda e: e['method_inputs'][episode].update(target=[0., 2.])),
            ('missing-episode', lambda e: e['method_inputs'].pop(episode)),
        ]:
            changed = copy.deepcopy(episodes)
            mutate(changed)
            save(episodes_path, changed)
            invoke(name, ok=False, expected='do not reproduce')
        save(episodes_path, episodes)
        for method in ['original', 'same_feedback_filter']:
            changed = copy.deepcopy(controls)
            changed[method][episode] = dict(start=4., end=6., score=.123)
            save(controls_path, changed)
            # Show the actual historical gap: its scorer accepts this evidence.
            frozen.audit_eligibility(episodes_path, controls_path,
                                     base / ('historical-accepts-' + method))
            invoke('altered-' + method, ok=False, expected='does not reproduce')
        save(controls_path, controls)
        changed_rows = copy.deepcopy(rows)
        confirmation = manifest['rows'][280]
        changed_rows.append(dict(changed_rows[0], **{
            k: confirmation[k] for k in ['source_video_id', 'vid', 'qid']}))
        save(predictions, changed_rows)
        invoke('confirmation-prediction', ok=False, expected='Confirmation outcomes remain closed')
        changed_rows = copy.deepcopy(rows)
        changed_rows[0]['candidates'][0]['score'] = -.5
        save(predictions, changed_rows)
        invoke('unsorted-predictions', ok=False, expected='descending score')
        save(predictions, rows)
        controls_path.write_text('{"original": {}, "original": {}}')
        invoke('duplicate-json-key', ok=False, expected='Duplicate JSON key')
        controls_path.write_text('{"original": NaN}')
        invoke('nonfinite-json', ok=False, expected='Nonfinite JSON')
        save(controls_path, controls)
        original_exclusions = json.loads(excluded.read_text())
        save(excluded, dict(original_exclusions, independently_verified=False))
        save(manifest_path, dict(manifest, exclusions_sha256=sha(excluded)))
        invoke('unreviewed-exclusions', ok=False, expected='Reviewed source-only')
        save(excluded, original_exclusions)
        save(manifest_path, manifest)
        source.write_text(source.read_text() + '\n# changed historical source\n')
        invoke('changed-historical-source', ok=False, expected='Historical preparation source changed')
    return dict(status='passed', mode='synthetic_no_models_or_network', checks=checks,
                check_count=len(checks), real_data_scored=False,
                historical_scorer_control_mismatch_reproduced=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-root', type=Path, default=ROOT)
    parser.add_argument('--receipt', type=Path)
    args = parser.parse_args()
    result = run(args.project_root)
    if args.receipt:
        with args.receipt.open('x') as stream:
            json.dump(result, stream, indent=2)
            stream.write('\n')
    print(json.dumps(result, indent=2))
