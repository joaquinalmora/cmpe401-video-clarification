"""Temporal retrieval metrics. Human selections never replace predictions."""
import math


def temporal_iou(a, b):
    for window in (a, b):
        if len(window) != 2 or not all(math.isfinite(x) for x in window) or window[1] <= window[0]:
            raise ValueError(f'Invalid interval: {window}')
    overlap = max(0., min(a[1], b[1]) - max(a[0], b[0]))
    return overlap / (a[1] - a[0] + b[1] - b[0] - overlap)


def normalize_candidates(predictions, duration):
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError('Duration must be positive and finite')
    clean = []
    for start, end, score in predictions:
        if not all(math.isfinite(v) for v in (start, end, score)):
            continue
        start, end = max(0., min(duration, start)), max(0., min(duration, end))
        if end > start:
            clean.append({'start':start, 'end':end, 'score':score})
    clean.sort(key=lambda r:r['score'], reverse=True)
    return [dict(r, rank=i+1) for i,r in enumerate(clean)]


def evaluate(rows, expected_count):
    if expected_count < len(rows) or expected_count <= 0:
        raise ValueError('Expected count must cover completed rows and be positive')
    hits1 = hits3 = 0
    best1 = []
    for row in rows:
        if not row['references']:
            raise ValueError('Evaluation needs reference intervals')
        overlaps = [max(temporal_iou([c['start'],c['end']],gt) for gt in row['references'])
                    for c in row['candidates'][:3]]
        first = overlaps[0] if overlaps else 0.
        best1.append(first)
        hits1 += first >= .5
        hits3 += max(overlaps,default=0) >= .5
    n = len(rows)
    return {'planned_queries':expected_count, 'completed_queries':n, 'coverage':n/expected_count,
            'recall_at_1_iou_0_5_completed':hits1/n if n else None,
            'recall_at_3_iou_0_5_completed':hits3/n if n else None,
            'mean_top1_iou_completed':sum(best1)/n if n else None,
            'recall_at_1_iou_0_5_all_planned':hits1/expected_count,
            'recall_at_3_iou_0_5_all_planned':hits3/expected_count}
