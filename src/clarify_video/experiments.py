"""Exploratory error diagnosis and source-disjoint adaptation sampling."""
import json
from collections import Counter

from .data import ROOT, choose_sample, source_video_id, write_json
from .metrics import temporal_iou


def diagnose(row):
    overlaps = [max(temporal_iou([c['start'], c['end']], ref)
                    for ref in row['references']) for c in row['candidates']]
    first = next((i + 1 for i, value in enumerate(overlaps) if value >= .5), None)
    category = ('top1_hit' if first == 1 else
                'top3_ranking_error' if first is not None and first <= 3 else 'no_top3_match')
    return {'category': category, 'candidate_ious': overlaps,
            'first_matching_rank': first, 'any_candidate_hit': first is not None,
            'reference_count': len(row['references'])}


def split_training_rows(train_rows, validation_rows, train_count, dev_count, seed):
    if train_count <= 0 or dev_count <= 0:
        raise ValueError('Training and development counts must both be positive')
    if len({r['qid'] for r in train_rows}) != len(train_rows):
        raise ValueError('Duplicate query IDs in training annotations')
    excluded = {source_video_id(r['vid']) for r in validation_rows} | {'RoripwjYFp8'}
    sample = choose_sample(train_rows, train_count + dev_count, seed, excluded)
    sample = [dict(r, source_video_id=source_video_id(r['vid'])) for r in sample]
    return {'train': sample[:train_count], 'dev': sample[train_count:]}


def analyze_baseline():
    baseline = json.loads((ROOT / 'reports/baseline_validation.json').read_text())
    rows = [dict(qid=r['qid'], query=r['query'], vid=r['vid'], **diagnose(r))
            for r in baseline['rows']]
    report = {'run_id': baseline['run_id'], 'threshold_iou': .5,
              'scope': 'Reference-based error diagnosis; no ambiguity labels or human-interaction results.',
              'counts': dict(Counter(r['category'] for r in rows)),
              'any_candidate_hits': sum(r['any_candidate_hit'] for r in rows),
              'rows': rows}
    write_json(ROOT / 'reports/baseline_diagnostics.json', report)
    return report
