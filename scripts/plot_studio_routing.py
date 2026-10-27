"""Plot a complete aggregate routing report without annotations or model access."""
import argparse
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICIES = ['original', 'filter', 'recover_if_empty', 'always_search']
LABELS = ['Original', 'Filter', 'Conditional', 'Always search']


def scoped(path):
    path = Path(path)
    if 'Confidential' in path.parts:
        raise ValueError('Confidential path forbidden')
    path = path.resolve()
    if 'Confidential' in path.parts or not any(path.is_relative_to(ROOT / name) for name in ['outputs', 'reports']):
        raise ValueError('Implementation reports/outputs only')
    return path


def plot(summary_path, output):
    summary_path = scoped(summary_path)
    output = scoped(output)
    if output.exists():
        raise FileExistsError('Fresh figure directory required')
    data = json.loads(summary_path.read_text())
    if data['scope'] != 'studio-routing-cached-report-v1' or not data['quality_published'] or data['run_outcome'] != 'complete' or data['sources'] != 70 or data['episodes'] != 140:
        raise ValueError('Complete fixed70/140 aggregate report required')
    values = [{'policy': policy, 'hits': data['policies'][policy]['hits'], 'logical_calls': data['policies'][policy]['logical_retrieval_calls']} for policy in POLICIES]
    output.mkdir(parents=True)
    os.environ['MPLCONFIGDIR'] = str(output / 'mpl-config')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.titleweight': 'bold'})
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
    for axis, field, title, limit in [(axes[0], 'hits', 'Temporal matches / 140 intents', 140), (axes[1], 'logical_calls', 'Requested retrievals / 140 intents', 280)]:
        bars = axis.bar(LABELS, [row[field] for row in values], color='#176B78', width=.62)
        axis.bar_label(bars, padding=4)
        axis.set_ylim(0, limit * 1.13)
        axis.set_title(title, loc='left', pad=18)
        axis.set_axisbelow(True)
        axis.grid(axis='y', alpha=.18)
        axis.tick_params(axis='x', labelsize=10)
    resources = data['resources']
    cohort = 'Synthetic fixture only: 70 generated sources and 140 intents.' if resources['synthetic_prediction_requests'] else '70 reused TRAIN sources; both intents retained. Descriptive comparison with simulated replies.'
    fig.text(.055, .065, cohort, fontsize=10)
    fig.text(.055, .02, f"Actual shared work: {resources['actual_initial_calls']} initial + {resources['actual_crop_calls']} crop requests. Policy calls are logical, not independent latency measurements.", fontsize=9)
    fig.subplots_adjust(left=.06, right=.985, top=.84, bottom=.22, wspace=.23)
    fig.savefig(output / 'quality-and-requests.png', dpi=180)
    plt.close(fig)
    receipt = {'status': 'plotted', 'summary_sha256': hashlib.sha256(summary_path.read_bytes()).hexdigest(), 'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'values': values, 'cohort_label': cohort, 'actual_shared_initials': resources['actual_initial_calls'], 'actual_shared_crops': resources['actual_crop_calls'], 'annotation_targets_read': False, 'model_calls': 0}
    (output / 'plot-data.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--summary', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(plot(args.summary, args.output), indent=2))
