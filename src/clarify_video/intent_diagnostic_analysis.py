"""TRAIN-only paired-capacity validation and cached reconstruction; no model imports."""
import hashlib
import json
import math
from pathlib import Path
import random

from .feedback_protocol import relation, valid_window
from .metrics import temporal_iou

METHOD_FIELDS = {'source_video_id', 'vid', 'qid', 'query', 'duration', 'shown', 'candidates', 'response'}
INTEGRITY_KEYS = {'paired_initialization_exact', 'matched_order', 'base_unchanged',
                  'anchor_answer_invariant', 'swap_consistent', 'reload_exact',
                  'features_only_answer_bits', 'target_kwargs_refused',
                  'matched_trainable_parameters', 'base_eval_and_gradient_free'}


def validate_inputs(inputs, labels, source_count=4):
    if set(inputs) != set(labels):
        raise ValueError('Both paired episodes and labels must be preserved')
    groups = {}
    for episode, item in inputs.items():
        label = labels[episode]
        if set(item) != METHOD_FIELDS or set(label) != {'source_video_id', 'split', 'target'}:
            raise ValueError('Privileged or unknown inference field')
        if label['split'] != 'train':
            raise ValueError('TRAIN-only diagnostic refuses other splits')
        if item['source_video_id'] != label['source_video_id'] or item['vid'].rsplit('_', 2)[0] != item['source_video_id']:
            raise ValueError('Source/clip identity differs')
        if not math.isfinite(item['duration']) or item['duration'] <= 0:
            raise ValueError('Finite positive duration required')
        valid_window(label['target'], item['duration'])
        valid_window(item['shown'], item['duration'])
        if item['response'] not in ['earlier', 'later', 'overlap'] or relation(label['target'], item['shown']) != item['response']:
            raise ValueError('Truthful answer differs from frozen supervision')
        if not 1 <= len(item['candidates']) <= 10:
            raise ValueError('One to ten original candidates required')
        for rank, candidate in enumerate(item['candidates'], 1):
            if set(candidate) != {'start', 'end', 'score', 'rank'}:
                raise ValueError('Privileged or unknown candidate inference field')
            valid_window([candidate['start'], candidate['end']], item['duration'])
            if not math.isfinite(candidate['score']) or candidate['rank'] != rank:
                raise ValueError('Finite scores and original ranking required')
            if rank > 1 and candidate['score'] > item['candidates'][rank - 2]['score']:
                raise ValueError('Original scores must remain descending')
        first = item['candidates'][0]
        if item['shown'] != [first['start'], first['end']]:
            raise ValueError('Shown interval differs from original first prediction')
        groups.setdefault(item['source_video_id'], []).append(episode)
    if len(groups) != source_count or any(len(ids) != 2 for ids in groups.values()):
        raise ValueError('Exactly four source-paired TRAIN sources required')
    swapped = {}
    for ids in groups.values():
        a, b = (inputs[i] for i in ids)
        if any(a[k] != b[k] for k in METHOD_FIELDS - {'response'}) or a['response'] == b['response']:
            raise ValueError('Paired inputs must differ only in their answer')
        earlier, later = sorted((labels[i]['target'] for i in ids), key=lambda target: target[0])
        if later[0] - earlier[1] < 2:
            raise ValueError('Paired targets require the frozen two-second gap')
        swapped[ids[0]], swapped[ids[1]] = b['response'], a['response']
    return groups, swapped


def snapshot_epochs(epochs, tiny=False):
    if (epochs, tiny) not in [(200, False), (2, True)]:
        raise ValueError('Fixed diagnostic schedule required')
    return [0, 1, 2] if tiny else [0, 1, 10, 25, 50, 100, 200]


def episode_order(episodes, seed, epoch):
    order = list(episodes)
    random.Random(f'cmpe401-intent-train-diagnostic|{seed}|{epoch}').shuffle(order)
    return order


def score_predictions(selected, inputs, labels, groups):
    if set(selected) != set(inputs):
        raise ValueError('Raw predictions must retain every TRAIN episode')
    per_episode = {}
    for episode, candidate in selected.items():
        if set(candidate) != {'start', 'end', 'score'} or not math.isfinite(candidate['score']):
            raise ValueError('Raw interval and finite score required')
        window = [candidate['start'], candidate['end']]
        valid_window(window, inputs[episode]['duration'])
        overlap = temporal_iou(window, labels[episode]['target'])
        per_episode[episode] = dict(iou=overlap, hit=overlap >= .5)
    sources = {}
    for source, ids in groups.items():
        a, b = (selected[i] for i in ids)
        hits = sum(per_episode[i]['hit'] for i in ids)
        sources[source] = dict(hits=hits, resolved=hits == 2,
                               start_difference=b['start'] - a['start'],
                               end_difference=b['end'] - a['end'])
    return dict(hits=sum(row['hit'] for row in per_episode.values()), episodes=len(inputs),
                mean_iou=sum(row['iou'] for row in per_episode.values()) / len(inputs),
                fully_resolved_pairs=sum(row['resolved'] for row in sources.values()),
                source_results=sources, per_episode=per_episode)


def capacity_endpoint(metrics, source_count):
    resolved = metrics['fully_resolved_pairs']
    interpretation = ('complete_tiny_cohort_memorization' if resolved == source_count
                      else 'partial_answer_conditioned_capacity' if resolved
                      else 'capacity_not_established_under_fixed_schedule')
    return dict(fully_resolved_pairs=resolved, source_count=source_count,
                interpretation=interpretation, scope='training examples only; no advancement')


def verify_diagnostic(inputs, labels, output, epochs, seed, tiny=False):
    output = Path(output)
    groups, swapped = validate_inputs(inputs, labels)
    if seed != 641:
        raise ValueError('Fixed diagnostic seed required')
    snapshots = snapshot_epochs(epochs, tiny)
    result = json.loads((output / 'result.json').read_text())
    expected_updates = len(inputs) * epochs * 2
    expected = dict(status='complete', epochs=epochs, seed=seed, tiny=tiny,
                    updates=expected_updates, expected_updates=expected_updates,
                    source_count=len(groups), episode_count=len(inputs),
                    primary_endpoint='train_fully_resolved_pairs')
    if any(result[key] != value for key, value in expected.items()):
        raise ValueError('Diagnostic completion or fixed schedule differs')
    if set(result['training_integrity']) != INTEGRITY_KEYS or not all(value is True for value in result['training_integrity'].values()):
        raise ValueError('Recorded training integrity failed')
    if set(result['arms']) != {'anchor', 'feedback'}:
        raise ValueError('Both matched arms required')
    orders, initializations, finals = {}, {}, {}
    for arm in ['anchor', 'feedback']:
        recorded = result['arms'][arm]
        orders[arm] = json.loads((output / f'{arm}-episode-order.json').read_text())
        expected_orders = [episode_order(inputs, seed, epoch) for epoch in range(1, epochs + 1)]
        if orders[arm] != expected_orders:
            raise ValueError('Fixed paired episode order differs')
        history = json.loads((output / f'{arm}-history.json').read_text())
        if len(history) != epochs or any(row['epoch'] != i or row['updates'] != len(inputs)
                                          or not math.isfinite(row['mean_training_loss'])
                                          for i, row in enumerate(history, 1)):
            raise ValueError('Complete finite fixed-epoch history required')
        if recorded['updates'] != epochs * len(inputs):
            raise ValueError('Arm update accounting differs')
        initializations[arm] = recorded['initial_state_sha256']
        for epoch in snapshots:
            payload = json.loads((output / f'{arm}-epoch-{epoch:03}.json').read_text())
            if payload['epoch'] != epoch or payload['arm'] != arm:
                raise ValueError('Snapshot identity differs')
            clean, wrong = payload['clean'], payload['swapped']
            for ids in groups.values():
                a, b = ids
                if wrong[a] != clean[b] or wrong[b] != clean[a]:
                    raise ValueError('Paired answer swap does not reproduce its other member')
                if arm == 'anchor' and clean[a] != clean[b]:
                    raise ValueError('Answer-zeroed anchor is not invariant')
            scores = dict(clean=score_predictions(clean, inputs, labels, groups),
                          swapped=score_predictions(wrong, inputs, labels, groups))
            if payload['metrics'] != scores:
                raise ValueError('Cached raw snapshot metrics differ')
            if epoch == epochs:
                finals[arm] = scores
                if recorded['final_metrics'] != scores:
                    raise ValueError('Final epoch endpoint differs')
        if recorded['reload_clean'] != json.loads((output / f'{arm}-epoch-{epochs:03}.json').read_text())['clean']:
            raise ValueError('Reloaded predictions differ from final epoch')
    if initializations['anchor'] != initializations['feedback'] or orders['anchor'] != orders['feedback']:
        raise ValueError('Matched initialization/order differs')
    expected_capacity = capacity_endpoint(finals['feedback']['clean'], len(groups))
    if result['capacity'] != expected_capacity:
        raise ValueError('Cached pair-capacity endpoint differs')
    expected_artifacts = {'training-progress.json'}
    for arm in ['anchor', 'feedback']:
        expected_artifacts.update([f'{arm}-history.json', f'{arm}-episode-order.json', f'{arm}-final.pt'])
        expected_artifacts.update(f'{arm}-epoch-{epoch:03}.json' for epoch in snapshots)
    if set(result['artifact_sha256']) != expected_artifacts:
        raise ValueError('Complete diagnostic artifact bindings required')
    for name, expected_hash in result['artifact_sha256'].items():
        path = output / name
        if path.parent != output or hashlib.sha256(path.read_bytes()).hexdigest() != expected_hash:
            raise ValueError('Diagnostic artifact binding differs: ' + name)
    return dict(status='verified', source_pairs=len(groups), episodes=len(inputs),
                updates=expected_updates, fully_resolved_pairs=expected_capacity['fully_resolved_pairs'],
                snapshot_count=len(snapshots) * 2, model_calls=0, fitting_calls=0,
                development_scored=False, confirmation_scored=False)
