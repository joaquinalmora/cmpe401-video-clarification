"""Fixed-model development and frozen source-disjoint oracle evaluation.

No coefficient fitting or human labels. Run stages explicitly; evaluation cannot
start before an immutable development-only threshold freeze.
"""
import argparse
import json
import shutil
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import requests

from .data import ROOT, MIRROR, MIRROR_REV, choose_sample, digest, source_video_id, write_json
from .interaction import select_choices
from .policy import (FEATURES, download_budgeted, oracle_label, policy_features,
                     predict_probability, simulate_policy, validate_policy_dataset)

NAME = 'policy-followup-v2'
CONFIG = {'dev_count': 150, 'evaluation_count': 100, 'seed': 404,
          'network_payload_cap': 4_000_000_000, 'per_clip_cap': 45_000_000,
          'active_seconds_cap': 2700, 'min_free_disk_bytes': 5_000_000_000,
          'min_completion': .9, 'min_class_count': 5, 'question_cost': .05,
          'fixed_gap': .08, 'bootstrap_resamples': 2000, 'bootstrap_seed': 405}


def folder():
    return ROOT / 'reports' / NAME


def output():
    return ROOT / 'outputs' / NAME


def read(path):
    return json.loads(Path(path).read_text())


def implementation_hashes():
    return {name: digest(ROOT / 'src/clarify_video' / name) for name in
            ['followup.py', 'policy.py', 'data.py', 'interaction.py', 'inference.py', 'metrics.py']}


def prepare(config=None):
    cfg = dict(CONFIG if config is None else config)
    path = folder() / 'manifest.json'
    if path.exists():
        manifest = checked_manifest()
        if cfg != manifest['config']:
            raise ValueError('Existing preregistered settings differ')
        return manifest
    prior = read(ROOT / 'reports/policy-oracle-v1/manifest.json')
    model_path = ROOT / 'outputs/policy-oracle-v1/policy.json'
    model = read(model_path)
    if read(ROOT / 'reports/policy-oracle-v1/results.json')['model_sha256'] != digest(model_path):
        raise ValueError('Original model differs from verified first-run results')
    if model['feature_names'] != FEATURES:
        raise ValueError('Original model has an incompatible feature schema')
    annotation = ROOT / 'vendor/moment_detr/data'
    train = list(map(json.loads, (annotation / 'highlight_train_release.jsonl').read_text().splitlines()))
    val = list(map(json.loads, (annotation / 'highlight_val_release.jsonl').read_text().splitlines()))
    excluded = set(prior['excluded_prior_sources']) | {'RoripwjYFp8'}
    excluded.update(r['source_video_id'] for s in ['train', 'dev'] for r in prior[s])
    excluded.update(source_video_id(r['vid']) for r in val)
    rows = choose_sample(train, cfg['dev_count'] + cfg['evaluation_count'], cfg['seed'], excluded)
    mirror = read(ROOT / 'provenance/video_mirror.json')
    files = {Path(x['rfilename']).name: x['rfilename'] for x in mirror['siblings']}
    rows = [dict(r, source_video_id=source_video_id(r['vid']), mirror_path=files.get(r['vid'] + '.mp4')) for r in rows]
    dependencies = ['vendor/moment_detr/data/highlight_train_release.jsonl',
                    'vendor/moment_detr/data/highlight_val_release.jsonl',
                    'provenance/video_mirror.json', 'docs/followup-evaluation-plan.md',
                    'reports/policy-oracle-v1/manifest.json', 'reports/policy-oracle-v1/results.json',
                    'reports/policy-oracle-v1/audit.json', 'outputs/policy-oracle-v1/policy.json']
    manifest = {'config': cfg, 'created_at': datetime.now(timezone.utc).isoformat(),
                'dependency_hashes': {p: digest(ROOT / p) for p in dependencies},
                'implementation_hashes': implementation_hashes(),
                'excluded_sources': sorted(excluded), 'feature_names': FEATURES,
                'localizer_checkpoint_sha256': model['localizer_checkpoint_sha256'],
                'threshold_grid': prior['config']['threshold_grid'], 'gap_grid': prior['config']['gap_grid'],
                'dev': rows[:cfg['dev_count']], 'evaluation': rows[cfg['dev_count']:],
                'scope': 'Held out from this policy workflow; official-training sources potentially seen during upstream localizer training. Ideal-answer simulator, not human benefit.'}
    write_json(path, manifest)
    checked_manifest()
    return manifest


def checked_manifest():
    manifest = read(folder() / 'manifest.json')
    for path, expected in manifest['dependency_hashes'].items():
        if digest(ROOT / path) != expected:
            raise ValueError('Preregistered dependency changed: ' + path)
    if implementation_hashes() != manifest['implementation_hashes']:
        raise ValueError('Implementation changed after preregistration')
    annotation = ROOT / 'vendor/moment_detr/data/highlight_train_release.jsonl'
    original = {r['qid']: r for r in map(json.loads, annotation.read_text().splitlines())}
    expected_rows = choose_sample(list(original.values()), manifest['config']['dev_count'] + manifest['config']['evaluation_count'],
                                  manifest['config']['seed'], set(manifest['excluded_sources']))
    if [r['qid'] for r in manifest['dev'] + manifest['evaluation']] != [r['qid'] for r in expected_rows]:
        raise ValueError('Manifest differs from seeded source selection')
    sources, qids = set(), set()
    for stage in ['dev', 'evaluation']:
        if len(manifest[stage]) != manifest['config'][stage + '_count']:
            raise ValueError('Manifest count differs from fixed design')
        for row in manifest[stage]:
            source = source_video_id(row['vid'])
            if source != row['source_video_id'] or source in sources or source in manifest['excluded_sources'] or row['qid'] in qids:
                raise ValueError('Repeated or excluded original source/query')
            if any(row[k] != original[row['qid']][k] for k in ['vid', 'query', 'duration', 'relevant_windows']):
                raise ValueError('Manifest differs from original annotation')
            sources.add(source); qids.add(row['qid'])
    return manifest


def checked_freeze():
    manifest = checked_manifest()
    if not (folder() / 'frozen.json').exists():
        raise ValueError('Freeze development thresholds before evaluation')
    frozen = read(folder() / 'frozen.json')
    if frozen['manifest_sha256'] != digest(folder() / 'manifest.json') or frozen['dev_sha256'] != digest(folder() / 'dev.json'):
        raise ValueError('Manifest/development evidence changed after freeze')
    original = read(ROOT / 'outputs/policy-oracle-v1/policy.json')
    expected = dict(original, threshold=frozen['learned_threshold'])
    if frozen['model'] != expected or frozen['localizer_checkpoint_sha256'] != manifest['localizer_checkpoint_sha256']:
        raise ValueError('Frozen model differs from original coefficients/scaler')
    rows = read(folder() / 'dev.json')['rows']
    search, gap_search, best, best_gap = select_thresholds(manifest, original, rows)
    if (frozen['threshold_search'] != search or frozen['gap_search'] != gap_search
            or frozen['learned_threshold'] != best['threshold'] or frozen['gap_threshold'] != best_gap['threshold']
            or frozen['original_threshold'] != original['threshold']):
        raise ValueError('Frozen thresholds differ from development-only selection')
    return frozen


def collect(stage, localizer_factory=None, downloader=download_budgeted, max_cases=None):
    if stage not in ['dev', 'evaluation']:
        raise ValueError('Unknown collection stage')
    manifest = checked_manifest(); cfg = manifest['config']
    frozen_hash = None
    if stage == 'evaluation':
        checked_freeze()
        frozen_hash = digest(folder() / 'frozen.json')
    elif (folder() / 'frozen.json').exists():
        raise ValueError('Development is frozen')
    result_path = folder() / (stage + '.json')
    if result_path.exists():
        audit(stage)
        return read(result_path)
    mh = digest(folder() / 'manifest.json')
    progress_path = output() / (stage + '-progress.json')
    budget_path = output() / 'budget.json'
    progress = read(progress_path) if progress_path.exists() else {
        'manifest_sha256': mh, 'frozen_sha256': frozen_hash, 'rows': [], 'failures': [],
        'checkpoint_sha256': manifest['localizer_checkpoint_sha256']}
    if progress['manifest_sha256'] != mh or progress['frozen_sha256'] != frozen_hash:
        raise ValueError('Collection inputs changed since start')
    if (progress['rows'] or progress['failures'] or stage == 'evaluation') and not budget_path.exists():
        raise ValueError('Cannot resume without cumulative budget')
    ledger = read(budget_path) if budget_path.exists() else {'network_bytes': 0, 'active_seconds': 0.}
    if stage == 'evaluation':
        previous_budget = read(folder() / 'dev.json')['budget']
        if any(ledger[key] < previous_budget[key] for key in ['network_bytes', 'active_seconds']):
            raise ValueError('Cumulative budget decreased between stages')
    previous = ledger['active_seconds']; started = time.perf_counter()
    def persist():
        ledger['active_seconds'] = previous + time.perf_counter() - started
        write_json(budget_path, ledger)
    if localizer_factory is None:
        from .inference import Localizer
        localizer_factory = Localizer
    localizer = localizer_factory()
    if localizer.checkpoint_sha != manifest['localizer_checkpoint_sha256']:
        raise ValueError('Localizer changed')
    processed = {r['qid'] for r in progress['rows'] + progress['failures']}
    attempted = 0
    for row in manifest[stage]:
        if row['qid'] in processed:
            continue
        persist()
        if (ledger['network_bytes'] >= cfg['network_payload_cap'] or ledger['active_seconds'] >= cfg['active_seconds_cap']
                or shutil.disk_usage(ROOT).free < cfg['min_free_disk_bytes'] or (max_cases is not None and attempted >= max_cases)):
            write_json(progress_path, progress)
            print('Paused within fixed cumulative limits; completed cases/failures retained.', flush=True)
            return progress
        try:
            if not row['mirror_path']:
                raise ValueError('Selected video absent from pinned mirror')
            video = ROOT / 'data/videos' / (row['vid'] + '.mp4')
            size = downloader(f'https://huggingface.co/datasets/{MIRROR}/resolve/{MIRROR_REV}/{row["mirror_path"]}',
                              video, cfg['per_clip_cap'], cfg['network_payload_cap'], ledger, persist)
            prediction = localizer.predict(video, row['query'], row['duration'])
            choices = select_choices(prediction['candidates'])
            progress['rows'].append(dict(prediction, qid=row['qid'], vid=row['vid'], source_video_id=row['source_video_id'],
                split=stage, media_bytes=size, choices=choices, references=row['relevant_windows'],
                oracle=oracle_label(choices, row['relevant_windows']), features=policy_features(choices, row['duration'])))
        except (ValueError, OSError, RuntimeError, requests.RequestException) as exc:
            progress['failures'].append({'qid': row['qid'], 'vid': row['vid'], 'split': stage, 'error': str(exc)})
        finally:
            persist(); write_json(progress_path, progress)
        processed.add(row['qid']); attempted += 1
        if len(processed) % 10 == 0 or len(processed) == len(manifest[stage]):
            print(f'{stage}: {len(processed)}/{len(manifest[stage])}; failures={len(progress["failures"])}; cumulative payload={ledger["network_bytes"]/1e6:.1f} MB', flush=True)
    result = dict(progress, status='collection_complete', budget=dict(ledger))
    write_json(result_path, result)
    audit(stage)
    return result


def audit(stage):
    manifest = checked_manifest()
    path = folder() / (stage + '.json')
    if not path.exists():
        raise ValueError('Complete ' + stage + ' collection first')
    data = read(path)
    if data['manifest_sha256'] != digest(folder() / 'manifest.json') or data['checkpoint_sha256'] != manifest['localizer_checkpoint_sha256']:
        raise ValueError('Dataset provenance mismatch')
    if any(r['split'] != stage for r in data['rows'] + data['failures']):
        raise ValueError('Dataset partition changed')
    if stage == 'evaluation':
        checked_freeze()
        if data['frozen_sha256'] != digest(folder() / 'frozen.json'):
            raise ValueError('Evaluation configuration changed')
    # Reuse v1 structural audit without changing v1's two-partition semantics.
    adapted = dict(data, rows=[dict(r, split='train') for r in data['rows']],
                   failures=[dict(r, split='train') for r in data['failures']],
                   counts={'train': dict(Counter(r['oracle']['category'] for r in data['rows'])), 'dev': {}})
    structural = validate_policy_dataset({'train': manifest[stage], 'dev': [],
        'excluded_prior_sources': manifest['excluded_sources']}, adapted)
    for row in data['rows']:
        video = ROOT / 'data/videos' / (row['vid'] + '.mp4')
        if digest(video) != row['video_sha256'] or video.stat().st_size != row['media_bytes']:
            raise ValueError('Media changed since inference')
    return {'structural': structural, 'media_hashes_verified': len(data['rows']),
            'counts': adapted['counts']['train'], 'completion': len(data['rows']) / len(manifest[stage]),
            'dataset_sha256': digest(path), 'human_validated': False}


def gaps(rows):
    return np.array([r['choices'][0]['score'] - r['choices'][1]['score'] if len(r['choices']) > 1 else 2. for r in rows])


def select_thresholds(manifest, model, rows):
    cfg = manifest['config']
    p = predict_probability(model, [policy_features(r['choices'], r['duration']) for r in rows])
    g = gaps(rows)
    search = [{'threshold': t, 'metrics': simulate_policy(rows, p >= t, cfg['question_cost'])} for t in manifest['threshold_grid']]
    gap_search = [{'threshold': t, 'metrics': simulate_policy(rows, g < t, cfg['question_cost'])} for t in manifest['gap_grid']]
    best = max(search, key=lambda r: (r['metrics']['utility'], -r['metrics']['questions'], r['threshold']))
    best_gap = max(gap_search, key=lambda r: (r['metrics']['utility'], -r['metrics']['questions'], -r['threshold']))
    return search, gap_search, best, best_gap


def freeze():
    if (folder() / 'frozen.json').exists() or (output() / 'evaluation-progress.json').exists():
        raise ValueError('Cannot retune a frozen/started evaluation')
    manifest = checked_manifest(); cfg = manifest['config']; review = audit('dev')
    rows = read(folder() / 'dev.json')['rows']; positive = review['counts'].get('repairable', 0)
    if review['completion'] < cfg['min_completion'] or min(positive, len(rows) - positive) < cfg['min_class_count']:
        raise ValueError('Insufficient development completion/category support; stop without resampling')
    model = read(ROOT / 'outputs/policy-oracle-v1/policy.json')
    search, gap_search, best, best_gap = select_thresholds(manifest, model, rows)
    frozen = {'manifest_sha256': digest(folder() / 'manifest.json'), 'dev_sha256': digest(folder() / 'dev.json'),
              'created_at': datetime.now(timezone.utc).isoformat(), 'dev_audit': review,
              'learned_threshold': best['threshold'], 'gap_threshold': best_gap['threshold'],
              'original_threshold': model['threshold'], 'model': dict(model, threshold=best['threshold']),
              'localizer_checkpoint_sha256': model['localizer_checkpoint_sha256'],
              'threshold_search': search, 'gap_search': gap_search}
    write_json(folder() / 'frozen.json', frozen)
    write_json(output() / 'policy.json', frozen['model'])
    checked_freeze()
    return frozen


def calculate():
    manifest = checked_manifest(); frozen = checked_freeze(); cfg = manifest['config']
    review = audit('evaluation'); data = read(folder() / 'evaluation.json'); rows = data['rows']
    if not rows:
        raise ValueError('No completed evaluation cases')
    p = predict_probability(frozen['model'], [policy_features(r['choices'], r['duration']) for r in rows])
    g = gaps(rows); n = len(rows)
    decisions = {'direct': np.zeros(n, dtype=bool), 'always': np.ones(n, dtype=bool),
                 'fixed_gap': g < cfg['fixed_gap'], 'dev_tuned_gap': g < frozen['gap_threshold'],
                 'original_learned': p >= frozen['original_threshold'], 'learned': p >= frozen['learned_threshold']}
    evaluations = {name: simulate_policy(rows, decision, cfg['question_cost']) for name, decision in decisions.items()}
    first = np.array([r['oracle']['top1_hit'] for r in rows], dtype=float)
    any_hit = np.array([r['oracle']['any_hit'] for r in rows], dtype=float)
    can_ask = np.array([len(r['choices']) > 1 for r in rows])
    rng = np.random.default_rng(cfg['bootstrap_seed'])
    indices = rng.integers(n, size=(cfg['bootstrap_resamples'], n))
    intervals = {}
    for name, decision in decisions.items():
        ask = decision & can_ask
        gain = np.where(ask, any_hit, first) - first
        delta = {'recall': gain, 'question_rate': ask.astype(float), 'utility': gain - cfg['question_cost'] * ask}
        intervals[name] = {key: {'difference': float(value.mean()),
            'percentile_95': np.quantile(value[indices].mean(axis=1), [.025, .975]).tolist()} for key, value in delta.items()}
        evaluations[name]['planned_queries'] = len(manifest['evaluation'])
        evaluations[name]['hits_per_planned_query'] = evaluations[name]['hits'] / len(manifest['evaluation'])
    return {'scope': manifest['scope'], 'manifest_sha256': digest(folder() / 'manifest.json'),
            'frozen_sha256': digest(folder() / 'frozen.json'), 'evaluation_sha256': digest(folder() / 'evaluation.json'),
            'audit': review, 'budget': data['budget'], 'evaluations': evaluations, 'paired_bootstrap_vs_direct': intervals,
            'bootstrap': {'resamples': cfg['bootstrap_resamples'], 'seed': cfg['bootstrap_seed'], 'unit': 'original source video'},
            'support_sufficient': review['completion'] >= cfg['min_completion'] and review['counts'].get('repairable', 0) >= cfg['min_class_count'],
            'predictions': [{'qid': r['qid'], 'source_video_id': r['source_video_id'], 'probability': float(prob),
                             'ask': bool(d and len(r['choices']) > 1)} for r, prob, d in zip(rows, p, decisions['learned'])],
            'human_status': 'No human answers collected or used. Ideal-answer oracle only.'}


def evaluate():
    if (folder() / 'results.json').exists():
        raise ValueError('Evaluation already saved; use reproduce to verify it')
    result = calculate()
    write_json(folder() / 'results.json', result)
    frozen = checked_freeze()
    lines = ['# Frozen policy follow-up — results', '', result['scope'], '',
             'Development audit: ' + json.dumps(frozen['dev_audit']['counts']) + '.',
             f'Frozen learned threshold: {frozen["learned_threshold"]}; tuned gap: {frozen["gap_threshold"]}. Coefficients and scaler unchanged.', '',
             'Evaluation categories: ' + json.dumps(result['audit']['counts']) + '.',
             f'Evaluation completion: {result["audit"]["completion"]:.1%}; minimum support gate: {result["support_sufficient"]}.', '',
             '| Policy | Matches/completed | Questions | Rescues | Utility |',
             '| --- | ---: | ---: | ---: | ---: |']
    for name, m in result['evaluations'].items():
        lines.append(f'| {name} | {m["hits"]}/{m["queries"]} | {m["questions"]} | {m["rescues"]} | {m["utility"]:.4f} |')
    ci = result['paired_bootstrap_vs_direct']['learned']['utility']
    lines += ['', f'Learned minus direct utility: {ci["difference"]:.4f}; paired source-bootstrap 95% percentile interval {ci["percentile_95"]}.',
              '', f'Cumulative media payload: {result["budget"]["network_bytes"]:,} bytes; active collection: {result["budget"]["active_seconds"]:.2f} seconds.',
              '', 'Failures remain in dev.json and evaluation.json and are never replaced. Full comparisons, bootstrap intervals, and planned-query coverage are in results.json.',
              '', 'The selected operating point is fixed before evaluation. This experiment does not establish human clarification benefit, preview validity, or generalization to sources unseen during upstream localizer training. No production/review UI was switched to this policy.',
              '', 'Reproduce without new downloads or threshold changes: `.venv/bin/python scripts/run_followup.py reproduce`. Local retained media are required for the integrity audit.']
    (folder() / 'summary.md').write_text('\n'.join(lines) + '\n')
    return result


def reproduce():
    result = calculate()
    saved = read(folder() / 'results.json')
    if result != saved:
        raise ValueError('Retained evidence does not reproduce saved evaluation')
    frozen = checked_freeze()
    if read(output() / 'policy.json') != frozen['model']:
        raise ValueError('Saved policy differs from frozen model')
    artifact = {'matches': True, 'results_sha256': digest(folder() / 'results.json'),
                'frozen_sha256': digest(folder() / 'frozen.json'), 'new_downloads': 0,
                'threshold_retuned': False, 'coefficient_refit': False,
                'verified_predictions': len(result['predictions'])}
    write_json(folder() / 'reproduction-verification.json', artifact)
    return artifact


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'dev', 'freeze', 'evaluation', 'report', 'reproduce'])
    args = parser.parse_args()
    if args.stage == 'prepare':
        value = prepare(); print('Preregistered', len(value['dev']), 'development and', len(value['evaluation']), 'evaluation sources.')
    elif args.stage in ['dev', 'evaluation']:
        collect(args.stage)
    elif args.stage == 'freeze':
        value = freeze(); print('Frozen thresholds:', value['learned_threshold'], value['gap_threshold'])
    elif args.stage == 'report':
        value = evaluate(); print(json.dumps(value['evaluations'], indent=2))
    else:
        print(json.dumps(reproduce(), indent=2))
