"""Matched answer/anchor adaptation on the frozen paired intended-occurrence cohort."""
import json
from pathlib import Path
import random

import torch

from .feedback_model import FeedbackLocalizer, criterion, objective, target_spans
from .feedback_protocol import filter_candidate, valid_window, relation
from .feedback_study import trainable_state, state_digest, load_state, proposals
from .metrics import temporal_iou

METHOD_FIELDS = {'source_video_id', 'vid', 'qid', 'query', 'duration', 'shown', 'candidates', 'response'}


def save(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')
    temporary.replace(path)


class IntentLocalizer(FeedbackLocalizer):
    def __init__(self, base, answer_zeroed=False):
        super().__init__(base)
        self.answer_zeroed = answer_zeroed

    def adapter_features(self, video, text, video_mask, text_mask, shown_window, response):
        if response not in ['earlier', 'later', 'overlap']:
            raise ValueError('Truthful categorical answer required')
        window = video.new_tensor(shown_window)
        n = video_mask[0].sum()
        t = (torch.arange(video.shape[1], device=video.device, dtype=video.dtype)+.5)/n
        a, b = window/(2*n)
        temporal = torch.stack([t, a.expand_as(t), b.expand_as(t), t-a, t-b], dim=-1).unsqueeze(0)
        query = (text*text_mask.unsqueeze(-1)).sum(1)/text_mask.sum(1, keepdim=True)
        answer = video.new_zeros(1, video.shape[1], 3)
        if not self.answer_zeroed:
            answer[:, :, ['earlier', 'later', 'overlap'].index(response)] = 1
        return torch.cat([video, query.unsqueeze(1).expand(-1, video.shape[1], -1), temporal, answer], dim=-1)

    def residual(self, video, text, video_mask, text_mask, shown_window, response):
        features = self.adapter_features(video, text, video_mask, text_mask, shown_window, response)
        return self.adapter(features)*video_mask.unsqueeze(-1)


def validate(episodes):
    inputs, labels = episodes['method_inputs'], episodes['labels']
    if set(inputs) != set(labels):
        raise ValueError('Episode/label membership differs')
    groups = {}
    for episode, item in inputs.items():
        label = labels[episode]
        if set(item) != METHOD_FIELDS or set(label) != {'source_video_id', 'split', 'target'}:
            raise ValueError('Privileged or unknown inference field')
        if label['split'] not in ['train', 'development']:
            raise ValueError('Confirmation outcomes remain closed')
        if item['source_video_id'] != label['source_video_id'] or item['vid'].rsplit('_', 2)[0] != item['source_video_id']:
            raise ValueError('Source/clip identity differs')
        if item['response'] not in ['earlier', 'later', 'overlap']:
            raise ValueError('Wrong intended-occurrence response')
        valid_window(label['target'], item['duration'])
        valid_window(item['shown'], item['duration'])
        if relation(label['target'], item['shown']) != item['response']:
            raise ValueError('Answer does not match frozen supervision')
        groups.setdefault(item['source_video_id'], []).append(episode)
    swapped = {}
    for ids in groups.values():
        if len(ids) != 2 or len({labels[i]['split'] for i in ids}) != 1:
            raise ValueError('Both intent episodes must remain source-paired')
        a, b = (inputs[i] for i in ids)
        if any(a[k] != b[k] for k in METHOD_FIELDS-{'response'}) or a['response'] == b['response']:
            raise ValueError('Paired inputs must differ only in their answer')
        swapped[ids[0]], swapped[ids[1]] = b['response'], a['response']
    return groups, swapped


def metrics(selected, labels):
    source = {}
    per_episode = {}
    for episode, candidate in selected.items():
        target = labels[episode]['target']
        score = temporal_iou([candidate['start'], candidate['end']], target)
        per_episode[episode] = dict(iou=score, hit=score >= .5)
        source.setdefault(labels[episode]['source_video_id'], []).append(per_episode[episode])
    paired = {key: dict(success=sum(r['hit'] for r in rows)/2,
                        mean_iou=sum(r['iou'] for r in rows)/2) for key, rows in source.items()}
    return dict(hits=sum(row['hit'] for row in per_episode.values()), episodes=len(selected),
                success=sum(r['success'] for r in paired.values())/len(paired),
                mean_iou=sum(r['mean_iou'] for r in paired.values())/len(paired),
                source_results=paired, per_episode=per_episode)


@torch.no_grad()
def infer(model, ids, method_inputs, features, stop, swapped=None):
    model.eval()
    raw, filtered = {}, {}
    for episode in ids:
        stop()
        item = method_inputs[episode]
        data = features[item['source_video_id']]
        response = item['response'] if swapped is None else swapped[episode]
        output = model(**data, shown_window=item['shown'], response=response)
        candidates = proposals(output, data['src_vid'].shape[1], item['duration'], item['candidates'])
        a = candidates[0]
        b = filter_candidate(candidates, item['shown'], response)
        raw[episode] = {k: a[k] for k in ['start', 'end', 'score']}
        filtered[episode] = {k: b[k] for k in ['start', 'end', 'score']}
    return raw, filtered


def gate(feedback_hits, control_hits, count, feedback_iou, control_iou, swapped_hits, paired_differences):
    ceiling = control_hits == count
    conditions = dict(remaining_error_reduction=not ceiling and 5*feedback_hits >= 4*control_hits+count,
                      no_mean_iou_decline=feedback_iou >= control_iou,
                      paired_seeds_nonnegative=all(d >= 0 for d in paired_differences),
                      raw_answer_swap_advantage=20*(feedback_hits-swapped_hits) >= count)
    return dict(passed=all(conditions.values()), comparator_ceiling=ceiling, conditions=conditions,
                required_success=None if ceiling else (4*control_hits+count)/(5*count),
                raw_success=feedback_hits/count, raw_swapped_success=swapped_hits/count)


def aggregate(records):
    sources = list(records[0]['source_results'])
    paired = {s: {k: sum(r['source_results'][s][k] for r in records)/len(records)
                  for k in ['success', 'mean_iou']} for s in sources}
    return dict(total_hits=sum(r['hits'] for r in records), trials=sum(r['episodes'] for r in records),
                success=sum(r['success'] for r in paired.values())/len(paired),
                mean_iou=sum(r['mean_iou'] for r in paired.values())/len(paired), source_results=paired)


def run_study(episodes, features, base, cheap_controls, output, stop,
              epochs=12, seeds=(551, 552, 553), tiny=False):
    output = Path(output)
    inputs, labels = episodes['method_inputs'], episodes['labels']
    groups, swapped = validate(episodes)
    train = [i for i in inputs if labels[i]['split'] == 'train']
    dev = [i for i in inputs if labels[i]['split'] == 'development']
    if not train or not dev:
        raise ValueError('Both training and development episodes required')
    original = state_digest(base.state_dict())
    loss_module = criterion()
    fits, initialization, orders = [], {}, {}
    updates = 0
    reloads, anchor_swap, anchor_preserved, bits_only, refused = [], [], [], [], []
    for seed in seeds:
        for family in ['anchor', 'feedback']:
            stop()
            torch.manual_seed(seed)
            model = IntentLocalizer(base, answer_zeroed=family == 'anchor')
            state = trainable_state(model)
            initialization[(family, seed)] = state_digest(state)
            parameters = [p for p in model.parameters() if p.requires_grad]
            optimizer = torch.optim.AdamW(parameters, lr=1e-4, weight_decay=1e-4)
            history, best, epoch_orders = [], {}, []
            adapter_gradient = head_gradient = False
            for epoch in range(epochs+1):
                stop()
                order, losses = [], []
                if epoch:
                    model.train()
                    order = list(train)
                    random.Random(f'cmpe401-intent-matched|{seed}|{epoch}').shuffle(order)
                    for episode in order:
                        stop()
                        item = inputs[episode]
                        data = features[item['source_video_id']]
                        optimizer.zero_grad(set_to_none=True)
                        predicted = model(**data, shown_window=item['shown'], response=item['response'])
                        loss = objective(loss_module, predicted, target_spans([labels[episode]['target']], data['src_vid'].shape[1]))
                        if not torch.isfinite(loss):
                            raise ValueError('Nonfinite training loss')
                        loss.backward()
                        adapter_gradient |= any(p.grad is not None and bool(p.grad.abs().sum()) for p in model.adapter.parameters())
                        head_gradient |= any(p.grad is not None and bool(p.grad.abs().sum()) for p in list(model.span_head.parameters())+list(model.class_head.parameters()))
                        if any(p.grad is not None for p in base.parameters()):
                            raise ValueError('Frozen base acquired gradients')
                        torch.nn.utils.clip_grad_norm_(parameters, .1, error_if_nonfinite=True)
                        optimizer.step()
                        updates += 1
                        losses.append(float(loss.detach()))
                    save(output / 'training-progress.json', dict(seed=seed, family=family, epoch=epoch,
                         updates_completed=updates, expected_updates=len(train)*epochs*2*len(seeds)))
                epoch_orders.append(order)
                raw, filtered = infer(model, dev, inputs, features, stop)
                values = {name: metrics(chosen, labels) for name, chosen in [('raw', raw), ('filtered', filtered)]}
                history.append(dict(epoch=epoch, updates=len(order), mean_training_loss=sum(losses)/len(losses) if losses else None,
                                    raw_hits=values['raw']['hits'], raw_mean_iou=values['raw']['mean_iou'],
                                    filtered_hits=values['filtered']['hits'], filtered_mean_iou=values['filtered']['mean_iou']))
                save(output / f'{family}-{seed}-epoch-{epoch:02}.json', dict(raw=raw, filtered=filtered, metrics=values))
                for name, chosen in [('raw', raw), ('filtered', filtered)]:
                    key = (values[name]['hits'], values[name]['mean_iou'], -epoch)
                    if name not in best or key > best[name]['key']:
                        path = output / f'{family}-{seed}-{name}.pt'
                        torch.save(dict(state=trainable_state(model), family=family, seed=seed, epoch=epoch,
                                        purpose='selected on project development; no confirmation'), path)
                        best[name] = dict(key=key, epoch=epoch, selected=chosen, metrics=values[name], checkpoint=str(path))
                save(output / f'{family}-{seed}-history.json', history)
            orders[(family, seed)] = epoch_orders
            save(output / f'{family}-{seed}-episode-order.json', epoch_orders)
            load_state(model, torch.load(best['raw']['checkpoint'], map_location='cpu', weights_only=True)['state'])
            clean, _ = infer(model, dev, inputs, features, stop)
            wrong, _ = infer(model, dev, inputs, features, stop, swapped)
            reloads.append(clean == best['raw']['selected'])
            if family == 'anchor':
                anchor_swap.append(clean == wrong)
            load_state(model, torch.load(best['filtered']['checkpoint'], map_location='cpu', weights_only=True)['state'])
            _, selected_filter = infer(model, dev, inputs, features, stop)
            reloads.append(selected_filter == best['filtered']['selected'])
            sample = features[inputs[train[0]]['source_video_id']]
            shown = inputs[train[0]]['shown']
            with torch.no_grad():
                v, t = base.input_vid_proj(sample['src_vid']), base.input_txt_proj(sample['src_txt'])
                model.answer_zeroed = False
                full = model.adapter_features(v, t, sample['src_vid_mask'], sample['src_txt_mask'], shown, 'earlier')
                model.answer_zeroed = True
                zero = model.adapter_features(v, t, sample['src_vid_mask'], sample['src_txt_mask'], shown, 'earlier')
                anchor_preserved.append(torch.equal(full[:, :, :-3], zero[:, :, :-3]))
                bits_only.append(bool(full[:, :, -3:].sum()) and not bool(zero[:, :, -3:].sum()))
                model.answer_zeroed = family == 'anchor'
            try:
                model(**sample, shown_window=shown, response='earlier', target=[0., 1.])
            except TypeError:
                refused.append(True)
            if state_digest(base.state_dict()) != original:
                raise ValueError('Frozen original model changed')
            if not adapter_gradient or not head_gradient:
                raise ValueError('No adapter/head learning gradient')
            fits.append(dict(family=family, seed=seed, history=history, updates=len(train)*epochs,
                             trainable_parameters=sum(p.numel() for p in parameters),
                             adapter_gradient_nonzero=adapter_gradient, head_gradient_nonzero=head_gradient,
                             raw_epoch=best['raw']['epoch'], filtered_epoch=best['filtered']['epoch'],
                             raw_selected=clean, filtered_selected=selected_filter,
                             raw_metrics=metrics(clean, labels), filtered_metrics=metrics(selected_filter, labels),
                             swapped_raw_selected=wrong, swapped_raw_metrics=metrics(wrong, labels)))
            save(output / 'fit-results.json', fits)
    pooled = {}
    for name, selected in cheap_controls.items():
        pooled[name] = aggregate([metrics({i: selected[i] for i in dev}, labels)]*len(seeds))
    anchor = [r for r in fits if r['family'] == 'anchor']
    feedback = [r for r in fits if r['family'] == 'feedback']
    pooled['anchor'] = aggregate([r['raw_metrics'] for r in anchor])
    pooled['anchor_filter'] = aggregate([r['filtered_metrics'] for r in anchor])
    raw = aggregate([r['raw_metrics'] for r in feedback])
    filtered = aggregate([r['filtered_metrics'] for r in feedback])
    swapped_metrics = aggregate([r['swapped_raw_metrics'] for r in feedback])
    priority = ['original', 'same_feedback_filter', 'frozen_crop', 'anchor', 'anchor_filter']
    strongest = max(priority, key=lambda k: (pooled[k]['total_hits'], pooled[k]['mean_iou'], -priority.index(k)))
    control = pooled[strongest]
    paired = [f['raw_metrics']['hits']-max(a['raw_metrics']['hits'], a['filtered_metrics']['hits'])
              for f, a in zip(feedback, anchor, strict=True)]
    decision = gate(raw['total_hits'], control['total_hits'], raw['trials'], raw['mean_iou'],
                    control['mean_iou'], swapped_metrics['total_hits'], paired)
    import numpy as np
    sources = list(raw['source_results'])
    rng = np.random.default_rng(557)
    indices = rng.integers(0, len(sources), size=(10000, len(sources)))
    differences = {k: np.array([raw['source_results'][s][k]-control['source_results'][s][k] for s in sources])
                   for k in ['success', 'mean_iou']}
    ci = {k: np.percentile(v[indices].mean(1), [2.5, 97.5]).tolist() for k, v in differences.items()}
    initially_correct = [i for i in dev if temporal_iou([cheap_controls['original'][i]['start'], cheap_controls['original'][i]['end']], labels[i]['target']) >= .5]
    harmed = sum(not r['raw_metrics']['per_episode'][i]['hit'] for r in feedback for i in initially_correct)
    result = dict(status='complete', tiny=tiny, primary='feedback_raw',
                  updates_completed=updates, epochs=epochs, seeds=list(seeds), fits=fits,
                  paired_initialization_exact=all(initialization[('anchor', s)] == initialization[('feedback', s)] for s in seeds),
                  matched_episode_order=all(orders[('anchor', s)] == orders[('feedback', s)] for s in seeds),
                  matched_trainable_parameters=len({r['trainable_parameters'] for r in fits}) == 1,
                  initialization_state_sha256={f'{family}-{seed}': value for (family, seed), value in initialization.items()},
                  base_state_sha256=original,
                  base_unchanged=state_digest(base.state_dict()) == original, reload_exact=all(reloads),
                  anchor_raw_swap_invariant=all(anchor_swap), anchor_features_preserved=all(anchor_preserved),
                  response_bits_only_removed=all(bits_only), target_kwargs_refused=len(refused) == len(fits),
                  strongest_control=strongest, control_metrics=pooled, primary_metrics=raw,
                  secondary_filtered_feedback_metrics=filtered, swapped_raw_metrics=swapped_metrics,
                  paired_seed_hit_differences=paired, gate=decision,
                  conditional_source_bootstrap_95=ci, bootstrap_seed=557, bootstrap_resamples=10000,
                  initially_correct_episode_count=len(initially_correct), initially_correct_trials=len(initially_correct)*len(seeds),
                  initially_correct_harmed= harmed, confirmation_opened=False, human_benefit_established=False)
    for key in ['paired_initialization_exact', 'matched_episode_order', 'matched_trainable_parameters', 'base_unchanged', 'reload_exact',
                'anchor_raw_swap_invariant', 'anchor_features_preserved', 'response_bits_only_removed', 'target_kwargs_refused']:
        if not result[key]:
            raise ValueError('Matched training integrity failed: ' + key)
    save(output / 'result.json', result)
    return result
