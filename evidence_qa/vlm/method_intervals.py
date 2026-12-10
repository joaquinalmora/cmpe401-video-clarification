"""Mean IoU per method with a percentile bootstrap 95% interval, for the paper's results figure.

Second NExT-GQA test cohort; reads committed predictions and the public test annotations.
A missing prediction scores zero, as in the paper. --check asserts the means printed in Table 4.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from failure_analysis import REPORT, best

METHODS = [('timer1_7b', 'Time-R1-7B'), ('qwen25vl7b', 'Qwen2.5-VL-7B'), ('full_head', 'Full head (CLIP)'),
           ('text_time_head', 'Text-and-time head'), ('moment_detr_question', 'Moment-DETR'),
           ('middle_half', 'Fixed middle half'), ('zero_shot_clip', 'Zero-shot CLIP')]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--annotations', type=Path, required=True)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    predictions = json.loads((REPORT / 'test-predictions.json').read_text())
    grounding = json.loads((args.annotations / 'gsub_test.json').read_text())
    keys = list(predictions['timer1_7b'])
    labels = {k: grounding[k.split('-')[0]]['location'][k.split('-')[1]] for k in keys}
    draws = np.random.default_rng(401).integers(0, len(keys), size=(10_000, len(keys)))
    rows = []
    for name, label in METHODS:
        iou = np.array([best(predictions[name][k]['span'], labels[k])[0] if k in predictions[name] else 0.0
                        for k in keys])
        low, high = np.percentile(iou[draws].mean(axis=1), [2.5, 97.5])
        rows.append({'method': label, 'mean_iou': round(float(iou.mean()), 3),
                     'low': round(float(low), 3), 'high': round(float(high), 3)})
    print(json.dumps(rows, indent=2))
    if args.check:
        assert [r['mean_iou'] for r in rows] == [0.320, 0.270, 0.219, 0.207, 0.188, 0.166, 0.154], rows
        print('Table 4 means reproduced')


if __name__ == '__main__':
    main()
