"""One fixed TRAIN-only paired-intent memorization diagnostic; no development selection."""
import hashlib
import json
from pathlib import Path

import torch

from .feedback_model import criterion, objective, target_spans
from .feedback_study import load_state, proposals, state_digest, trainable_state
from .intent_learning import IntentLocalizer
from .intent_diagnostic_analysis import (capacity_endpoint, episode_order, score_predictions,
                                         snapshot_epochs, validate_inputs)


def save(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')
    temporary.replace(path)


@torch.no_grad()
def infer(model, inputs, features, check, answers=None):
    model.eval()
    selected = {}
    for episode, item in inputs.items():
        check()
        data = features[item['source_video_id']]
        response = item['response'] if answers is None else answers[episode]
        result = model(**data, shown_window=item['shown'], response=response)
        candidate = proposals(result, data['src_vid'].shape[1], item['duration'], item['candidates'])[0]
        selected[episode] = {key: candidate[key] for key in ['start', 'end', 'score']}
    return selected


def run_diagnostic(inputs, labels, features, base, output, check, epochs=200, seed=641, tiny=False):
    groups, swapped = validate_inputs(inputs, labels)
    snapshots = snapshot_epochs(epochs, tiny)
    if seed != 641 or set(features) != set(groups):
        raise ValueError('Fixed seed and exact TRAIN feature membership required')
    output = Path(output)
    original = state_digest(base.state_dict())
    base.eval()
    loss_module = criterion()
    expected_updates = len(inputs) * epochs * 2
    updates, arms = 0, {}
    integrity = dict(paired_initialization_exact=True, matched_order=True, base_unchanged=True,
                     anchor_answer_invariant=True, swap_consistent=True, reload_exact=True,
                     features_only_answer_bits=True, target_kwargs_refused=True,
                     matched_trainable_parameters=True, base_eval_and_gradient_free=True)
    try:
        for arm in ['anchor', 'feedback']:
            check()
            torch.manual_seed(seed)
            model = IntentLocalizer(base, answer_zeroed=arm == 'anchor')
            initial = trainable_state(model)
            parameters = [parameter for parameter in model.parameters() if parameter.requires_grad]
            parameter_count = sum(parameter.numel() for parameter in parameters)
            if not tiny and parameter_count != 182596:
                raise ValueError('Frozen diagnostic architecture differs')
            optimizer = torch.optim.AdamW(parameters, lr=1e-4, weight_decay=1e-4)
            initial_answer = model.adapter[0].weight[:, -3:].detach().clone()
            gradient = dict(adapter=0., head=0., answer_input_columns=0.)
            history, orders, last = [], [], None
            # Check every paired source's projected features; labels never enter these calls.
            with torch.no_grad():
                for ids in groups.values():
                    a, b = (inputs[episode] for episode in ids)
                    data = features[a['source_video_id']]
                    video, text = base.input_vid_proj(data['src_vid']), base.input_txt_proj(data['src_txt'])
                    model.answer_zeroed = False
                    first = model.adapter_features(video, text, data['src_vid_mask'], data['src_txt_mask'], a['shown'], a['response'])
                    second = model.adapter_features(video, text, data['src_vid_mask'], data['src_txt_mask'], b['shown'], b['response'])
                    model.answer_zeroed = True
                    zero = model.adapter_features(video, text, data['src_vid_mask'], data['src_txt_mask'], a['shown'], a['response'])
                    integrity['features_only_answer_bits'] &= (torch.equal(first[:, :, :-3], second[:, :, :-3])
                        and torch.equal(first[:, :, :-3], zero[:, :, :-3])
                        and not torch.equal(first[:, :, -3:], second[:, :, -3:])
                        and not bool(zero[:, :, -3:].any()))
                    model.answer_zeroed = arm == 'anchor'
                    try:
                        model(**data, shown_window=a['shown'], response=a['response'], target=labels[ids[0]]['target'])
                    except TypeError:
                        pass
                    else:
                        integrity['target_kwargs_refused'] = False
            for epoch in range(epochs + 1):
                check()
                if epoch:
                    model.train()
                    order = episode_order(inputs, seed, epoch)
                    orders.append(order)
                    losses = []
                    for episode in order:
                        check()
                        item = inputs[episode]
                        data = features[item['source_video_id']]
                        optimizer.zero_grad(set_to_none=True)
                        predicted = model(**data, shown_window=item['shown'], response=item['response'])
                        loss = objective(loss_module, predicted,
                                         target_spans([labels[episode]['target']], data['src_vid'].shape[1]))
                        if not torch.isfinite(loss):
                            raise ValueError('Nonfinite diagnostic training loss')
                        loss.backward()
                        gradient['adapter'] = max(gradient['adapter'], sum(float(parameter.grad.norm()) for parameter in model.adapter.parameters() if parameter.grad is not None))
                        gradient['head'] = max(gradient['head'], sum(float(parameter.grad.norm()) for parameter in list(model.span_head.parameters()) + list(model.class_head.parameters()) if parameter.grad is not None))
                        gradient['answer_input_columns'] = max(gradient['answer_input_columns'], float(model.adapter[0].weight.grad[:, -3:].norm()))
                        if base.training or any(parameter.grad is not None for parameter in base.parameters()):
                            raise ValueError('Frozen base acquired training mode or gradients')
                        torch.nn.utils.clip_grad_norm_(parameters, .1, error_if_nonfinite=True)
                        optimizer.step()
                        updates += 1
                        losses.append(float(loss.detach()))
                    history.append(dict(epoch=epoch, updates=len(order), mean_training_loss=sum(losses) / len(losses)))
                    save(output / f'{arm}-history.json', history)
                    save(output / f'{arm}-episode-order.json', orders)
                    save(output / 'training-progress.json', dict(arm=arm, epoch=epoch, updates=updates,
                                                                 expected_updates=expected_updates))
                if epoch in snapshots:
                    clean = infer(model, inputs, features, check)
                    wrong = infer(model, inputs, features, check, swapped)
                    for ids in groups.values():
                        a, b = ids
                        integrity['swap_consistent'] &= wrong[a] == clean[b] and wrong[b] == clean[a]
                        if arm == 'anchor':
                            integrity['anchor_answer_invariant'] &= clean[a] == clean[b] and clean == wrong
                    values = dict(clean=score_predictions(clean, inputs, labels, groups),
                                  swapped=score_predictions(wrong, inputs, labels, groups))
                    last = dict(epoch=epoch, arm=arm, clean=clean, swapped=wrong, metrics=values)
                    save(output / f'{arm}-epoch-{epoch:03}.json', last)
            state = trainable_state(model)
            checkpoint = output / f'{arm}-final.pt'
            torch.save(dict(state=state, arm=arm, seed=seed, epoch=epochs,
                            purpose='TRAIN-only fixed final epoch; no development selection'), checkpoint)
            load_state(model, torch.load(checkpoint, map_location='cpu', weights_only=True)['state'])
            reload_clean = infer(model, inputs, features, check)
            integrity['reload_exact'] &= reload_clean == last['clean']
            integrity['base_unchanged'] &= state_digest(base.state_dict()) == original
            if gradient['adapter'] <= 0 or gradient['head'] <= 0:
                raise ValueError('No diagnostic adapter/head gradient')
            changed = {prefix: sum(float((state[key] - initial[key]).abs().sum())
                                   for key in state if key.startswith(prefix))
                       for prefix in ['adapter.', 'span_head.', 'class_head.']}
            arms[arm] = dict(initial_state_sha256=state_digest(initial), final_state_sha256=state_digest(state),
                             trainable_parameters=parameter_count, updates=epochs * len(inputs),
                             max_gradient_norm=gradient, parameter_absolute_changes=changed,
                             answer_input_column_absolute_change=float((model.adapter[0].weight[:, -3:].detach() - initial_answer).abs().sum()),
                             final_metrics=last['metrics'], reload_clean=reload_clean,
                             checkpoint=checkpoint.name)
        integrity['paired_initialization_exact'] = arms['anchor']['initial_state_sha256'] == arms['feedback']['initial_state_sha256']
        integrity['matched_trainable_parameters'] = arms['anchor']['trainable_parameters'] == arms['feedback']['trainable_parameters']
        integrity['matched_order'] = json.loads((output / 'anchor-episode-order.json').read_text()) == json.loads((output / 'feedback-episode-order.json').read_text())
        if not all(integrity.values()):
            raise ValueError('TRAIN diagnostic integrity failed: ' + str(integrity))
        capacity = capacity_endpoint(arms['feedback']['final_metrics']['clean'], len(groups))
        artifact_names = ['training-progress.json']
        for arm in ['anchor', 'feedback']:
            artifact_names.extend([f'{arm}-history.json', f'{arm}-episode-order.json', f'{arm}-final.pt'])
            artifact_names.extend(f'{arm}-epoch-{epoch:03}.json' for epoch in snapshots)
        artifacts = {name: hashlib.sha256((output / name).read_bytes()).hexdigest() for name in artifact_names}
        result = dict(status='complete', tiny=tiny, epochs=epochs, seed=seed, updates=updates,
                      expected_updates=expected_updates, source_count=len(groups), episode_count=len(inputs),
                      primary_endpoint='train_fully_resolved_pairs', capacity=capacity,
                      training_integrity=integrity, arms=arms, base_state_sha256=original,
                      artifact_sha256=artifacts, development_scored=False, confirmation_scored=False,
                      advancement_authorized=False)
        save(output / 'result.json', result)
        return result
    except InterruptedError:
        save(output / 'result.json', dict(status='execution_incomplete', tiny=tiny, epochs=epochs, seed=seed,
             updates=updates, expected_updates=expected_updates, source_count=len(groups), episode_count=len(inputs),
             primary_endpoint='train_fully_resolved_pairs', capacity=None, arms=arms,
             development_scored=False, confirmation_scored=False, advancement_authorized=False))
        raise
