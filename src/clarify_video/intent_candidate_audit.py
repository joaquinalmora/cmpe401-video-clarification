"""TRAIN-only proposal ceilings; privileged oracles are never inference methods."""
from collections import Counter

from .feedback_protocol import filter_candidate, relation
from .intent_diagnostic_analysis import validate_inputs
from .metrics import temporal_iou


def validate(inputs, labels, sources):
    if len(sources) != len(set(sources)) or set(sources) != {v['source_video_id'] for v in inputs.values()}:
        raise ValueError('Exact unique frozen TRAIN source order required')
    groups, _ = validate_inputs(inputs, labels, source_count=len(sources))
    if any(len(item['candidates']) != 10 for item in inputs.values()):
        raise ValueError('Exactly ten unchanged original candidates required')
    return groups


def select_controls(method_inputs):
    """Only target-free method inputs reach the deployable selection rules."""
    return {episode: dict(original=item['candidates'][0],
                          filter=filter_candidate(item['candidates'], item['shown'], item['response']))
            for episode, item in method_inputs.items()}


def audit(inputs, labels, sources, check=lambda: None):
    groups = validate(inputs, labels, sources)
    controls = select_controls(inputs)
    rows = {}
    for episode, item in inputs.items():
        check()
        target = labels[episode]['target']
        candidates = item['candidates']
        compatible = [c for c in candidates if relation([c['start'], c['end']], item['shown']) == item['response']]
        # These two selections are privileged diagnostic oracles, separated from controls.
        def oracle(pool):
            return max(pool, key=lambda c: (temporal_iou([c['start'], c['end']], target), -c['rank'])) if pool else None
        chosen = dict(controls[episode], candidate_oracle=oracle(candidates), compatible_oracle=oracle(compatible))
        scored = {}
        for name, candidate in chosen.items():
            overlap = temporal_iou([candidate['start'], candidate['end']], target) if candidate else 0.
            scored[name] = dict(rank=candidate['rank'] if candidate else None,
                                interval=[candidate['start'], candidate['end']] if candidate else None,
                                iou=overlap, hit=overlap >= .5)
        rows[episode] = dict(source_video_id=item['source_video_id'], response=item['response'],
                             compatible_count=len(compatible), methods=scored)
    methods = {}
    for name in ['original', 'filter', 'candidate_oracle', 'compatible_oracle']:
        methods[name] = dict(hits=sum(row['methods'][name]['hit'] for row in rows.values()),
                             success=sum(row['methods'][name]['hit'] for row in rows.values())/len(rows),
                             mean_iou=sum(row['methods'][name]['iou'] for row in rows.values())/len(rows),
                             fully_covered_pairs=sum(all(rows[i]['methods'][name]['hit'] for i in ids) for ids in groups.values()),
                             privileged_oracle=name.endswith('oracle'))
    errors = [row for row in rows.values() if not row['methods']['filter']['hit']]
    repairable = sum(row['methods']['candidate_oracle']['hit'] for row in errors)
    compatible_repairable = sum(row['methods']['compatible_oracle']['hit'] for row in errors)
    return dict(status='complete', source_count=len(sources), episode_count=len(inputs),
                source_order=sources, methods=methods, per_episode=rows,
                response_counts=dict(Counter(item['response'] for item in inputs.values())),
                filter_errors=dict(total=len(errors), candidate_repairable=repairable,
                                   compatible_repairable=compatible_repairable, uncovered=len(errors)-repairable,
                                   covered_but_relation_excluded=repairable-compatible_repairable),
                model_calls=0, fitting_calls=0, development_scored=False, confirmation_scored=False,
                fit_authorized=False, scope='TRAIN diagnostic ceilings; no deployable oracle claim')
