"""Independent stdlib cached checks of selected intended-occurrence outcomes; no model calls."""
import json
import math
from pathlib import Path

from .feedback_protocol import valid_window
from .metrics import temporal_iou


def verify_result(episodes, cheap, output, epochs, seeds):
    output = Path(output)
    result = json.loads((output / 'result.json').read_text())
    labels, inputs = episodes['labels'], episodes['method_inputs']
    dev = {i for i, label in labels.items() if label['split'] == 'development'}
    train = {i for i, label in labels.items() if label['split'] == 'train'}
    if result['primary'] != 'feedback_raw' or result['epochs'] != epochs or result['seeds'] != list(seeds):
        raise ValueError('Frozen primary/epoch/seed metadata differs')
    def paired_scores(selected):
        if set(selected) != dev:
            raise ValueError('Selected outcomes do not preserve all development episodes')
        grouped, hits = {}, 0
        for episode, candidate in selected.items():
            if set(candidate) != {'start', 'end', 'score'} or not math.isfinite(candidate['score']):
                raise ValueError('Selected interval/score required')
            window = [candidate['start'], candidate['end']]
            valid_window(window, inputs[episode]['duration'])
            overlap = temporal_iou(window, labels[episode]['target'])
            hits += overlap >= .5
            grouped.setdefault(labels[episode]['source_video_id'], []).append(overlap)
        if any(len(rows) != 2 for rows in grouped.values()):
            raise ValueError('Selected results lost source pairing')
        return hits, {s: sum(rows)/2 for s, rows in grouped.items()}
    def score(selected):
        hits, paired = paired_scores(selected)
        return hits, sum(paired.values())/len(paired)
    fits = {(r['family'], r['seed']): r for r in result['fits']}
    if set(fits) != {(family, seed) for family in ['anchor', 'feedback'] for seed in seeds}:
        raise ValueError('Matched fits differ')
    if len(result['fits']) != len(fits) or result['updates_completed'] != len(train)*epochs*2*len(seeds):
        raise ValueError('Fit/update accounting differs')
    paired = []
    for (family, seed), fit in fits.items():
        if len(fit['history']) != epochs+1 or fit['updates'] != len(train)*epochs:
            raise ValueError('Incomplete fitting history')
        order = json.loads((output / f'{family}-{seed}-episode-order.json').read_text())
        if len(order) != epochs+1 or order[0] or any(len(ids) != len(train) or set(ids) != train for ids in order[1:]):
            raise ValueError('Every paired training episode required each epoch')
        for mode, field in [('raw', 'raw_selected'), ('filtered', 'filtered_selected')]:
            best = max(fit['history'], key=lambda row: (row[mode+'_hits'], row[mode+'_mean_iou'], -row['epoch']))
            if fit[mode+'_epoch'] != best['epoch']:
                raise ValueError('Selected checkpoint does not follow frozen tie rule')
            saved = json.loads((output / f'{family}-{seed}-epoch-{best["epoch"]:02}.json').read_text())[mode]
            if saved != fit[field]:
                raise ValueError('Selected predictions differ from retained epoch')
            hits, overlap = score(fit[field])
            if hits != fit[mode+'_metrics']['hits'] or overlap != fit[mode+'_metrics']['mean_iou']:
                raise ValueError('Selected metrics do not reproduce')
        swapped_hits, swapped_iou = score(fit['swapped_raw_selected'])
        if swapped_hits != fit['swapped_raw_metrics']['hits'] or swapped_iou != fit['swapped_raw_metrics']['mean_iou']:
            raise ValueError('Swapped raw metrics do not reproduce')
        if family == 'anchor' and fit['raw_selected'] != fit['swapped_raw_selected']:
            raise ValueError('Anchor raw predictions changed with answer')
    for seed in seeds:
        a, f = fits[('anchor', seed)], fits[('feedback', seed)]
        a_order = (output / f'anchor-{seed}-episode-order.json').read_bytes()
        f_order = (output / f'feedback-{seed}-episode-order.json').read_bytes()
        if a_order != f_order:
            raise ValueError('Paired optimization episode order differs')
        paired.append(score(f['raw_selected'])[0]-max(score(a['raw_selected'])[0], score(a['filtered_selected'])[0]))
    def pooled(family, field):
        values = [paired_scores(fits[(family, seed)][field]) for seed in seeds]
        sources = list(values[0][1])
        mean_iou = sum(sum(row[1][s] for row in values)/len(values) for s in sources)/len(sources)
        return sum(v[0] for v in values), mean_iou
    controls = {}
    for name, selected in cheap.items():
        hits, source_scores = paired_scores({i: selected[i] for i in inputs if i in dev})
        # Match the declared within-source/across-seed aggregation order even for deterministic controls.
        mean_iou = sum(sum([value]*len(seeds))/len(seeds) for value in source_scores.values())/len(source_scores)
        controls[name] = (hits*len(seeds), mean_iou)
    controls['anchor'] = pooled('anchor', 'raw_selected')
    controls['anchor_filter'] = pooled('anchor', 'filtered_selected')
    priority = ['original', 'same_feedback_filter', 'frozen_crop', 'anchor', 'anchor_filter']
    strongest = max(priority, key=lambda name: (*controls[name], -priority.index(name)))
    feedback_hits, feedback_iou = pooled('feedback', 'raw_selected')
    swapped_hits, _ = pooled('feedback', 'swapped_raw_selected')
    control_hits, control_iou = controls[strongest]
    count = len(dev)*len(seeds)
    conditions = dict(remaining_error_reduction=control_hits < count and 5*feedback_hits >= 4*control_hits+count,
                      no_mean_iou_decline=feedback_iou >= control_iou,
                      paired_seeds_nonnegative=all(d >= 0 for d in paired),
                      raw_answer_swap_advantage=20*(feedback_hits-swapped_hits) >= count)
    for name, (hits, overlap) in controls.items():
        if result['control_metrics'][name]['total_hits'] != hits or result['control_metrics'][name]['mean_iou'] != overlap:
            raise ValueError('Cached control aggregate does not reproduce')
    if (result['strongest_control'] != strongest or result['primary_metrics']['total_hits'] != feedback_hits
            or result['primary_metrics']['trials'] != count
            or result['primary_metrics']['mean_iou'] != feedback_iou
            or result['swapped_raw_metrics']['total_hits'] != swapped_hits
            or result['paired_seed_hit_differences'] != paired
            or result['gate']['conditions'] != conditions or result['gate']['passed'] != all(conditions.values())):
        raise ValueError('Cached primary/control/swap/gate decision does not reproduce')
    return dict(status='verified', fits=len(fits), dev_source_pairs=len(dev)//2,
                total_seed_episodes=count, feedback_hits=feedback_hits, strongest_control=strongest,
                strongest_control_hits=control_hits, swapped_raw_hits=swapped_hits,
                gate_passed=all(conditions.values()), model_calls=0, fitting_calls=0)
