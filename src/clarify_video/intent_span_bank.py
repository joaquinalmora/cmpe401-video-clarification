"""Target-free two-second interval bank and TRAIN-only feasibility reconstruction."""
import hashlib
import json
import math
import random
from pathlib import Path

from .feedback_protocol import relation
from .intent_candidate_audit import audit as original_audit, validate
from .intent_diagnostic_analysis import score_predictions
from .metrics import temporal_iou


def make_bank(duration, candidates):
    if not math.isfinite(duration) or not 0 < duration <= 150:
        raise ValueError('Bank requires a finite supported clip duration')
    points = [float(x) for x in range(0, math.ceil(duration), 2)] + [float(duration)]
    intervals = {}
    for candidate in candidates:
        coordinates = (float(candidate['start']), float(candidate['end']))
        if not 0 <= coordinates[0] < coordinates[1] <= duration:
            raise ValueError('Original proposal outside clip')
        intervals.setdefault(coordinates, dict(start=coordinates[0], end=coordinates[1],
                             original_rank=candidate['rank'], original_score=candidate['score']))
    for i, start in enumerate(points):
        for end in points[i+1:]:
            intervals.setdefault((start, end), dict(start=start, end=end, original_rank=None, original_score=None))
    return list(intervals.values())


def bank_digest(bank):
    return hashlib.sha256(json.dumps(bank, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def coverage(inputs, labels, sources, check=lambda: None, synthetic=False):
    groups = validate(inputs, labels, sources)
    original = original_audit(inputs, labels, sources, check)
    rows, banks = {}, {}
    for source in sources:
        check()
        ids = groups[source]
        item = inputs[ids[0]]
        bank = make_bank(item['duration'], item['candidates'])
        other = inputs[ids[1]]
        assert bank == make_bank(other['duration'], other['candidates'])
        banks[source] = dict(count=len(bank), sha256=bank_digest(bank))
        for episode in ids:
            item = inputs[episode]
            target = labels[episode]['target']
            choices = {}
            for name, pool in [('lattice', list(enumerate(bank))), ('compatible',
                    [(i,c) for i,c in enumerate(bank) if relation([c['start'],c['end']],item['shown']) == item['response']])]:
                best = max(pool, key=lambda pair: (temporal_iou([pair[1]['start'],pair[1]['end']], target), -pair[0])) if pool else None
                iou = temporal_iou([best[1]['start'],best[1]['end']], target) if best else 0.
                choices[name] = dict(bank_index=best[0] if best else None,
                                     interval=[best[1]['start'],best[1]['end']] if best else None,
                                     iou=iou, hit=iou >= .5)
            rows[episode] = choices
    metrics = {}
    for name in ['lattice', 'compatible']:
        metrics[name] = dict(hits=sum(row[name]['hit'] for row in rows.values()),
                             mean_iou=sum(row[name]['iou'] for row in rows.values())/len(rows),
                             fully_covered_pairs=sum(all(rows[i][name]['hit'] for i in ids) for ids in groups.values()),
                             privileged_oracle=True)
    diagnostic = [i for s in sources[:4] for i in groups[s]]
    limits = dict(minimum_covered_episodes=8 if synthetic else 170,
                  minimum_complete_pairs=4 if synthetic else 80,
                  diagnostic_episodes_required=8)
    conditions = dict(episode_headroom=metrics['lattice']['hits'] >= limits['minimum_covered_episodes'],
                      paired_headroom=metrics['lattice']['fully_covered_pairs'] >= limits['minimum_complete_pairs'],
                      diagnostic_all_covered=all(rows[i]['lattice']['hit'] for i in diagnostic))
    original_failures = [i for i in inputs if not original['per_episode'][i]['methods']['filter']['hit']]
    uncovered = [i for i in original_failures if not original['per_episode'][i]['methods']['candidate_oracle']['hit']]
    return dict(status='complete', source_count=len(sources), episode_count=len(inputs),
                original_oracle=original['methods']['candidate_oracle'],
                original_compatible_oracle=original['methods']['compatible_oracle'],
                lattice_oracle=metrics['lattice'], lattice_compatible_oracle=metrics['compatible'],
                previously_uncovered_filter_errors=len(uncovered),
                previously_uncovered_now_covered=sum(rows[i]['lattice']['hit'] for i in uncovered),
                bank_checks=dict(answer_independent=True, includes_exact_duration=True, deduplicated=True,
                                 max_size=max(row['count'] for row in banks.values())),
                banks=banks, per_episode=rows, feasibility=dict(passed=all(conditions.values()), conditions=conditions, thresholds=limits),
                model_fitting_authorized=False, encoder_localizer_calls=0,
                development_scored=False, confirmation_scored=False,
                scope='privileged TRAIN-only lattice coverage; no learned/generalization result')


def pair_order(sources, epoch):
    order=list(sources)
    random.Random(f'cmpe401-intent-span-capacity|701|{epoch}').shuffle(order)
    return order


def verify_capacity(inputs, labels, sources, output, epochs):
    output=Path(output); groups=validate(inputs,labels,sources)
    result=json.loads((output/'result.json').read_text())
    if (result['epochs'] != epochs or result['seed'] != 701 or result['updates'] != 2*len(sources)*epochs
            or result['source_count'] != 4 or not all(result['integrity'].values())):
        raise ValueError('Fixed matched capacity schedule/integrity differs')
    initial=[]; parameter_counts=[]
    for arm in ['anchor','feedback']:
        record=result['arms'][arm]
        initial.append(record['initial_sha256']);parameter_counts.append(record['parameters'])
        orders=json.loads((output/(arm+'-orders.json')).read_text())
        if orders != [pair_order(sources,e) for e in range(1,epochs+1)]:
            raise ValueError('Source-paired update order differs')
        history=json.loads((output/(arm+'-history.json')).read_text())
        if len(history) != epochs or any(r['epoch'] != e or r['updates'] != len(sources) or not math.isfinite(r['loss']) for e,r in enumerate(history,1)):
            raise ValueError('Complete finite capacity history required')
        for epoch in ([0,1,2] if epochs==2 else [0,1,10,25,50,100,200]):
            snap=json.loads((output/f'{arm}-epoch-{epoch:03}.json').read_text())
            for ids in groups.values():
                a,b=ids
                if snap['swapped'][a] != snap['clean'][b] or snap['swapped'][b] != snap['clean'][a]:
                    raise ValueError('Direct response swaps differ')
                if arm=='anchor' and snap['clean'][a] != snap['clean'][b]:
                    raise ValueError('Answer-zeroed selector is not invariant')
                for i in ids:
                    chosen=snap['clean'][i];bank=make_bank(inputs[i]['duration'],inputs[i]['candidates'])
                    if [chosen['start'],chosen['end']] not in [[c['start'],c['end']] for c in bank]:
                        raise ValueError('Selected interval is outside frozen bank')
            actual=score_predictions(snap['clean'],inputs,labels,groups)
            if snap['metrics'] != actual:
                raise ValueError('Cached paired selector metrics differ')
            if epoch==epochs and record['metrics'] != actual:
                raise ValueError('Final-only capacity metrics differ')
    if len(set(initial))!=1 or len(set(parameter_counts))!=1:
        raise ValueError('Matched parameter initialization/count differs')
    capacity=result['arms']['feedback']['metrics']['fully_resolved_pairs']
    if result['capacity'] != dict(fully_resolved_pairs=capacity, required_pairs=4, passed=capacity==4):
        raise ValueError('Fixed complete-pair capacity gate differs')
    artifacts={'training-progress.json'}
    for arm in ['anchor','feedback']:
        artifacts.update([arm+'-final.pt',arm+'-history.json',arm+'-orders.json'])
        artifacts.update(f'{arm}-epoch-{epoch:03}.json' for epoch in ([0,1,2] if epochs==2 else [0,1,10,25,50,100,200]))
    if set(result['artifact_sha256'])!=artifacts:
        raise ValueError('Complete capacity-owned artifact bindings required')
    for name,expected in result['artifact_sha256'].items():
        p=output/name
        if p.parent!=output or hashlib.sha256(p.read_bytes()).hexdigest()!=expected:
            raise ValueError('Capacity artifact changed: '+name)
    return dict(status='verified',source_count=4,epochs=epochs,updates=result['updates'],fully_resolved_pairs=capacity,
                encoder_localizer_calls=0,development_scored=False,confirmation_scored=False)
