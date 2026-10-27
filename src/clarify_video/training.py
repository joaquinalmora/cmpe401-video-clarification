"""Bounded CPU adaptation pilot. Never updates weights on official validation."""
import argparse
import json
import math
import random
import re
import sys
import time
from pathlib import Path

import numpy as np
import torch

from .data import MIRROR, MIRROR_REV, ROOT, SOURCE_REV, digest, download, write_json
from .experiments import split_training_rows
from .inference import Localizer, feature_cache_path
from .metrics import evaluate, normalize_candidates


def read_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def run_training(name='cpu-adaptation-v1', train_count=16, dev_count=8,
                 epochs=5, seed=401, learning_rate=1e-5):
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,60}', name):
        raise ValueError('Run name must use lowercase letters, numbers, hyphens, or underscores')
    if not 1 <= epochs <= 20 or not math.isfinite(learning_rate) or not 0 < learning_rate <= .001:
        raise ValueError('Pilot requires 1–20 epochs and a positive learning rate <= .001')
    report_dir, work_dir = ROOT / 'reports' / name, ROOT / 'outputs' / name
    if (report_dir / 'results.json').exists():
        raise ValueError('This experiment is already complete; use a new run name')
    sys.path.insert(0, str(ROOT / 'vendor/moment_detr'))
    from moment_detr.model import build_model
    from moment_detr.start_end_dataset import StartEndDataset, start_end_collate, prepare_batch_inputs
    from moment_detr.span_utils import span_cxw_to_xx
    annotation_dir = ROOT / 'vendor/moment_detr/data'
    train_path = annotation_dir / 'highlight_train_release.jsonl'
    val_path = annotation_dir / 'highlight_val_release.jsonl'
    config = {'name': name, 'train_count': train_count, 'dev_count': dev_count,
              'epochs': epochs, 'seed': seed, 'learning_rate': learning_rate,
              'batch_size': 1, 'weight_decay': .0001, 'gradient_clip': .1,
              'source_revision': SOURCE_REV, 'device': 'cpu', 'threads': 4,
              'encoder': 'Frozen CLIP ViT-B/32; same normalized demo features as baseline',
              'loss': 'Upstream span L1, generalized IoU, classification, saliency, and configured auxiliary losses',
              'selection': 'Dev Recall@1 IoU .5, then mean top1 IoU, then earliest epoch; includes epoch 0',
              'train_annotation_sha256': digest(train_path), 'val_annotation_sha256': digest(val_path)}
    config_path = report_dir / 'config.json'
    if config_path.exists() and json.loads(config_path.read_text()) != config:
        raise ValueError('Existing run has different settings; use a new name')
    write_json(config_path, config)
    parts = split_training_rows(read_rows(train_path), read_rows(val_path), train_count, dev_count, seed)
    mirror = json.loads((ROOT / 'provenance/video_mirror.json').read_text())
    files = {Path(r['rfilename']).name: r['rfilename'] for r in mirror['siblings']}
    for partition, rows in parts.items():
        for row in rows:
            row['adaptation_split'] = partition
            row['mirror_path'] = files.get(row['vid'] + '.mp4')
    manifest = {'source_split': 'official_train_only', 'sampling_seed': seed,
                'selection': 'One query per source group, sampled before inference; excludes every official-validation source and previous pizza source. No replacement for failed downloads.',
                'development_caveat': 'Disjoint from this adaptation training, but drawn from the original training split used by the released checkpoint. Not an unseen-pretraining test set.',
                'mirror_repo': MIRROR, 'mirror_revision': MIRROR_REV, **parts}
    write_json(report_dir / 'manifest.json', manifest)
    work_dir.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    records, used = [], 0
    for row in parts['train'] + parts['dev']:
        path = ROOT / 'data/videos' / f'{row["vid"]}.mp4'
        record = {'qid': row['qid'], 'vid': row['vid'], 'split': row['adaptation_split']}
        try:
            if not row['mirror_path']:
                raise ValueError('Selected video missing from pinned mirror')
            remaining = 450_000_000 - used
            if remaining <= 0:
                raise ValueError('450 MB video budget exhausted')
            size = download(f'https://huggingface.co/datasets/{MIRROR}/resolve/{MIRROR_REV}/{row["mirror_path"]}', path, min(45_000_000, remaining))
            used += size
            record.update(status='ready', bytes=size, sha256=digest(path))
        except Exception as exc:
            record.update(status='failed', error=str(exc))
            records.append(record)
            write_json(report_dir / 'downloads.json', records)
            raise
        records.append(record)
        write_json(report_dir / 'downloads.json', records)
        print(f'Download {len(records)}/{train_count + dev_count}: ready', flush=True)
    download_seconds = time.perf_counter() - started
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    torch.set_num_threads(4)
    feature_start = time.perf_counter()
    localizer = Localizer()
    initial_checkpoint_sha = localizer.checkpoint_sha
    feature_dir = work_dir / 'features'
    (feature_dir / 'video').mkdir(parents=True, exist_ok=True)
    (feature_dir / 'text').mkdir(parents=True, exist_ok=True)
    preparation = []
    for row in parts['train'] + parts['dev']:
        prediction = localizer.predict(ROOT / 'data/videos' / f'{row["vid"]}.mp4', row['query'], row['duration'])
        cache = feature_cache_path(prediction['video_sha256'], row['query'])
        with np.load(cache, allow_pickle=False) as features:
            np.savez_compressed(feature_dir / 'video' / f'{row["vid"]}.npz', features=features['video'])
            np.savez_compressed(feature_dir / 'text' / f'qid{row["qid"]}.npz', last_hidden_state=features['text'])
        preparation.append({'qid': row['qid'], 'feature_cache_hit': prediction['feature_cache_hit'],
                            'feature_seconds': prediction['feature_seconds']})
        print(f'Features {len(preparation)}/{train_count + dev_count}: ready', flush=True)
    feature_seconds = time.perf_counter() - feature_start
    del localizer
    checkpoint_path = ROOT / 'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt'
    with torch.serialization.safe_globals([argparse.Namespace]):
        checkpoint = torch.load(checkpoint_path, map_location='cpu', weights_only=True)
    options = checkpoint['opt']; options.device = 'cpu'
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    model, criterion = build_model(options)
    model.load_state_dict(checkpoint['model'])
    datasets = {}
    for partition, rows in parts.items():
        path = work_dir / f'{partition}.jsonl'
        path.write_text(''.join(json.dumps(r) + '\n' for r in rows))
        datasets[partition] = StartEndDataset(
            dset_name='qvhighlights', data_path=str(path),
            v_feat_dirs=str(feature_dir / 'video'), q_feat_dir=str(feature_dir / 'text'),
            ctx_mode='video_tef', max_q_l=77, max_v_l=75,
            normalize_v=False, normalize_t=False, max_windows=5, clip_len=2,
            load_labels=partition == 'train', span_loss_type='l1', txt_drop_ratio=0)

    @torch.no_grad()
    def assess(partition):
        model.eval()
        predictions = []
        for sample in datasets[partition]:
            meta, batched = start_end_collate([sample])
            inputs, _ = prepare_batch_inputs(batched, 'cpu')
            output = model(**inputs)
            context_length = int(inputs['src_vid_mask'][0].sum())
            spans = span_cxw_to_xx(output['pred_spans'][0]) * (context_length * 2)
            scores = output['pred_logits'][0].softmax(-1)[:, 0]
            candidates = normalize_candidates(torch.cat([spans, scores[:, None]], dim=1).tolist(), meta[0]['duration'])
            predictions.append({'qid': meta[0]['qid'], 'vid': meta[0]['vid'],
                                'references': meta[0]['relevant_windows'], 'candidates': candidates})
        return {'metrics': evaluate(predictions, len(datasets[partition])), 'rows': predictions}

    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate, weight_decay=.0001)
    baseline = assess('dev')
    def selection_key(result):
        m = result['metrics']
        return m['recall_at_1_iou_0_5_completed'], m['mean_top1_iou_completed']
    best_result, best_epoch = baseline, 0
    history = [{'epoch': 0, 'dev': baseline['metrics']}]
    torch.save({'model': model.state_dict(), 'config': config, 'epoch': 0}, work_dir / 'best.pt')
    train_started = time.perf_counter()
    update_count = 0
    for epoch in range(1, epochs + 1):
        model.train(); criterion.train()
        order = list(range(len(datasets['train']))); random.shuffle(order)
        losses, gradient_norms = [], []
        for index in order:
            _, batch = start_end_collate([datasets['train'][index]])
            inputs, targets = prepare_batch_inputs(batch, 'cpu')
            optimizer.zero_grad(set_to_none=True)
            output = model(**inputs)
            terms = criterion(output, targets)
            loss = sum(value * criterion.weight_dict[key] for key, value in terms.items() if key in criterion.weight_dict)
            if not torch.isfinite(loss):
                raise ValueError('Non-finite training loss')
            loss.backward()
            norm = torch.nn.utils.clip_grad_norm_(model.parameters(), .1, error_if_nonfinite=True)
            optimizer.step(); update_count += 1
            losses.append(float(loss.detach())); gradient_norms.append(float(norm))
        result = assess('dev')
        history.append({'epoch': epoch, 'mean_training_loss': sum(losses) / len(losses),
                        'max_preclip_gradient_norm': max(gradient_norms), 'dev': result['metrics']})
        write_json(report_dir / 'history.json', history)
        if selection_key(result) > selection_key(best_result):
            best_result, best_epoch = result, epoch
            torch.save({'model': model.state_dict(), 'config': config, 'epoch': epoch}, work_dir / 'best.pt')
        print(f'Epoch {epoch}/{epochs}: loss={history[-1]["mean_training_loss"]:.4f}, dev R@1={result["metrics"]["recall_at_1_iou_0_5_completed"]:.3f}', flush=True)
    training_seconds = time.perf_counter() - train_started
    torch.save({'model': model.state_dict(), 'optimizer': optimizer.state_dict(),
                'config': config, 'epoch': epochs}, work_dir / 'final.pt')
    changed = sum(not torch.equal(tensor.cpu(), checkpoint['model'][key]) for key, tensor in model.state_dict().items())
    best = torch.load(work_dir / 'best.pt', map_location='cpu', weights_only=True)
    model.load_state_dict(best['model'])
    reloaded = assess('dev')
    if reloaded != best_result:
        raise ValueError('Reloaded checkpoint did not reproduce the selected predictions')
    report = {'status': 'complete', 'config': config, 'manifest_file': 'manifest.json',
              'scope': manifest['development_caveat'], 'trainable_parameters': sum(p.numel() for p in model.parameters()),
              'initial_checkpoint_sha256': initial_checkpoint_sha, 'changed_state_tensors': changed,
              'encoder_trained': False, 'optimizer_steps': update_count,
              'download_seconds': download_seconds, 'video_bytes': used,
              'feature_preparation_seconds': feature_seconds, 'feature_preparation': preparation,
              'training_and_dev_seconds': training_seconds,
              'baseline_dev': baseline, 'selected_epoch': best_epoch, 'selected_dev': best_result,
              'final_epoch_dev': result, 'history': history,
              'selected_checkpoint_reload_verified': True,
              'best_checkpoint_sha256': digest(work_dir / 'best.pt'),
              'final_checkpoint_sha256': digest(work_dir / 'final.pt'),
              'clarification_status': 'Not trained. No human interaction evaluation.'}
    write_json(report_dir / 'results.json', report)
    print(f'Complete. Selected epoch {best_epoch}; retained best.pt and final.pt in {work_dir}', flush=True)
    return report
