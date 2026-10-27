"""Write descriptive pilot results from retained machine-readable evidence."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from clarify_video.data import ROOT


def main():
    folder = ROOT / 'reports/policy-oracle-v1'
    data = json.loads((folder / 'dataset.json').read_text())
    result = json.loads((folder / 'results.json').read_text())
    audit = json.loads((folder / 'audit.json').read_text())
    if result['dataset_sha256'] != audit['dataset_sha256']:
        raise ValueError('Results and audit describe different data')
    counts = data['counts']
    n = {s: sum(counts[s].values()) for s in ['train', 'dev']}
    b = data['budget']
    lines = [
        '# Automatic oracle-opportunity policy — first pilot', '',
        '**Interpretation:** completed local training feasibility experiment. The ideal-answer simulator and development threshold selection do not establish independent human benefit.', '',
        '## Completion, resources, and provenance', '',
        f'- Completed {len(data["rows"])}/250 selected queries: {n["train"]}/200 training and {n["dev"]}/50 development; {len(data["failures"])} failures retained without replacement.',
        f'- Conservative downloaded payload: {b["network_bytes"]:,} bytes ({b["network_bytes"]/1e9:.3f} GB), within the 4 GB cap.',
        f'- Cumulative active collection: {b["active_seconds"]:.2f} seconds ({b["active_seconds"]/60:.2f} minutes), including model loading, downloads, feature extraction, inference, timeout and progress writes. Pauses between runs and manual sample inspection are excluded.',
        f'- Feature cache hits: {sum(r["feature_cache_hit"] for r in data["rows"])}/{len(data["rows"])}. Summed feature time: {sum(r["feature_seconds"] for r in data["rows"]):.2f} seconds; summed localizer forward time: {sum(r["localizer_seconds"] for r in data["rows"]):.2f} seconds.',
        f'- Fit plus development threshold selection and checkpoint save/reload: {result["fit_and_selection_seconds"]:.4f} seconds. CPU-only model: {result["model_parameters"]} learned parameters. Peak memory not measured.',
        '- Seed 403; original source groups separated across train/development; all earlier pilot sources and official-validation sources excluded. Both partitions still come from the released localizer\'s original training split.',
        '- One raw-stream timeout initially interrupted collection. The failed case was retained, the handler repaired with a regression test, and the original cumulative budget resumed. Aborted read allowances are conservatively charged.', '',
        '## Label prevalence', '',
        '| Partition | First correct | Repairable | Unrepairable at IoU 0.5 |',
        '| --- | ---: | ---: | ---: |']
    for split in ['train', 'dev']:
        c=counts[split]
        lines.append(f'| {split} | {c.get("first_correct",0)} | {c.get("repairable",0)} | {c.get("unrepairable",0)} |')
    lines += ['', 'The positive training target is repairable only. No human labels were used. The nine training-case frame inspection and complete source/feature/annotation/media checks are recorded in `inspection-notes.json` and `audit.json`. Midpoint previews, broad subjective queries, multiple disjoint references, and near-threshold cases limit semantic interpretation.', '',
              '## Development selection results — ideal-answer simulation', '',
              f'Learned threshold: **{result["selected_threshold"]}**. Development-tuned gap threshold: **{result["dev_tuned_gap_threshold"]}**. Both were selected on these same development queries. Fixed-gap threshold remains 0.08; question cost remains 0.05.', '',
              '| Policy | Matches | Recall | Questions | Rescued misses | Utility |',
              '| --- | ---: | ---: | ---: | ---: | ---: |']
    labels = {'direct':'Direct answer', 'always':'Always ask', 'fixed_gap':'Fixed gap 0.08',
              'dev_tuned_gap':'Development-tuned gap', 'learned':'Learned logistic policy'}
    for key, metrics in result['evaluations']['dev'].items():
        lines.append(f'| {labels[key]} | {metrics["hits"]}/{metrics["queries"]} | {metrics["recall"]:.1%} | {metrics["questions"]} | {metrics["rescues"]} | {metrics["utility"]:.3f} |')
    lines += ['', '**Critical interpretation:** The development partition contains zero repairable cases. Threshold selection therefore favors never asking (learned threshold 1.01, tuned gap 0). The learned decision ties direct answer and provides no evidence of learned rescue ability. The coefficients were fitted, but the selected operating point disables questions for every input. The first split and outcome are retained; no replacement split or threshold was substituted to manufacture gains.', '', 'Utility = (matches − 0.05 × questions) / completed queries. An ideal answer always selects an offered matching candidate when one exists. Thus the simulator cannot reproduce the uncertain responses observed in the earlier human pilot. Missing targets outside the offered set cannot be rescued.', '',
              'No independent final test was evaluated. The saved artifact reloaded with identical development predictions; `decide-policy` also requires the same localizer checkpoint and feature schema. The current human-review page does not apply this policy automatically.', '',
              '## Reproduction and retained artifacts', '',
              '- `manifest.json`: fixed selection, exclusions, hashes and hyperparameters.',
              '- `dataset.json`: predictions, references, labels, features, failures and cumulative budget.',
              '- `inspection-notes.json`, `audit.json`: limited reference-exposed sample inspection and structural checks.',
              '- `results.json`: all threshold candidates, train/development policy comparisons, per-query decisions and training loss.',
              '- `environment.json`: local runtime and dependency versions.',
              '- Ignored `outputs/policy-oracle-v1/policy.json`: saved coefficients, scaler and threshold.',
              '- `docs/research-log.md`: interruption, decisions, checkpoints and interpretation.', '',
              f'Model SHA-256: `{result["model_sha256"]}`. Dataset SHA-256: `{result["dataset_sha256"]}`.', '']
    (folder / 'summary.md').write_text('\n'.join(lines))
    print(json.dumps({'train':n['train'],'dev':n['dev'],'failures':len(data['failures']),
                      'dev_metrics':result['evaluations']['dev']},indent=2))


if __name__ == '__main__':
    main()
