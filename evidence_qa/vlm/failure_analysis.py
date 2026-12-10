"""Recompute the paper's "Where the models still fail" numbers for the second NExT-GQA test cohort.

Reads the committed predictions and the public NExT-GQA test annotations; makes no model call.
--check asserts the values printed in paper/main.tex.
"""
import argparse
import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / 'reports/nextgqa-vlm-20261124'


def best(span, labels):
    """Best IoU and IoP of one predicted span against any labeled span."""
    a, b = span
    iou = iop = 0.0
    for c, d in labels:
        inter = max(0.0, min(b, d) - max(a, c))
        iou = max(iou, inter / (max(b, d) - min(a, c)))
        iop = max(iop, inter / (b - a) if b > a else 0.0)
    return iou, iop


def analyse(predictions, grounding, questions):
    keys = list(predictions['timer1_7b'])
    rows = {k: questions[k] for k in keys}
    labels = {k: [tuple(s) for s in grounding[k.split('-')[0]]['location'][k.split('-')[1]]] for k in keys}
    durations = {k: grounding[k.split('-')[0]]['duration'] for k in keys}
    methods = {name: predictions[name] for name in ['timer1_7b', 'qwen25vl7b', 'full_head']}
    methods['fixed_guess'] = {k: {'span': [durations[k] / 4, 3 * durations[k] / 4]} for k in keys}
    kinds = {k: 'causal' if rows[k]['type'].startswith('C') else 'temporal' for k in keys}
    result = {'questions': len(keys), 'by_type_count': {t: sum(v == t for v in kinds.values()) for t in ['causal', 'temporal']}}
    result['by_type_mean_iou'] = {
        name: {t: round(float(np.mean([best(pred[k]['span'], labels[k])[0] for k in keys if kinds[k] == t])), 3)
               for t in ['causal', 'temporal']}
        for name, pred in methods.items()}
    result['median_seconds'] = {
        'label_span': round(float(np.median([max(d - c for c, d in labels[k]) for k in keys])), 1),
        'video': round(float(np.median([durations[k] for k in keys])), 1),
        **{name: round(float(np.median([p[k]['span'][1] - p[k]['span'][0] for k in keys])), 1)
           for name, p in methods.items() if name != 'fixed_guess'}}
    timer = predictions['timer1_7b']
    correct = [k for k in keys if rows[k][f"a{timer[k]['answer_index']}"] == rows[k]['answer']]
    ungrounded = [k for k in correct if best(timer[k]['span'], labels[k])[1] < .5]
    result['timer1_answers'] = {'correct': len(correct), 'correct_without_iop_0_5': len(ungrounded)}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--annotations', type=Path, required=True,
                        help='folder with the NExT-GQA test files gsub_test.json and test.csv')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    predictions = json.loads((REPORT / 'test-predictions.json').read_text())
    grounding = json.loads((args.annotations / 'gsub_test.json').read_text())
    with (args.annotations / 'test.csv').open() as stream:
        questions = {f"{r['video_id']}-{r['qid']}": r for r in csv.DictReader(stream)}
    result = analyse(predictions, grounding, questions)
    print(json.dumps(result, indent=2))
    if args.check:
        assert result['questions'] == 200 and result['by_type_count'] == {'causal': 108, 'temporal': 92}
        means = result['by_type_mean_iou']
        assert (means['timer1_7b'], means['full_head'], means['fixed_guess']) == (
            {'causal': 0.339, 'temporal': 0.298}, {'causal': 0.253, 'temporal': 0.178},
            {'causal': 0.182, 'temporal': 0.147}), means
        assert result['median_seconds'] == {'label_span': 4.3, 'video': 34.5, 'timer1_7b': 10.0,
                                            'qwen25vl7b': 5.0, 'full_head': 12.0}, result['median_seconds']
        assert result['timer1_answers'] == {'correct': 159, 'correct_without_iop_0_5': 102}
        print('paper values reproduced')


if __name__ == '__main__':
    main()
