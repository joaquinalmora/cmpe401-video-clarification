"""Pure bounded long-video coordination; no models, media or annotations."""
import copy
import hashlib
import json
import math
import re
from .feedback_protocol import relation

SCOPE = 'long-video-coordinator-v1'
RECIPE = 'window150-stride120-v1'


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode()).hexdigest()


def _fields(value, expected):
    if not isinstance(value, dict) or set(value) != set(expected):
        raise ValueError('Exact target-free fields required: ' + ', '.join(sorted(expected)))


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError('Finite numeric value required')
    return value


def _sha(value):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{64}', value):
        raise ValueError('Lowercase SHA256 identity required')


def _union(regions):
    merged = []
    for start, end in sorted(regions):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(end, merged[-1][1])
        else:
            merged.append([start, end])
    return merged


def _coverage(state):
    requests = state['requests']
    planned = [r['region'] for r in requests]
    attempted = [r['region'] for r in requests if r['status'] != 'not_attempted']
    completed = [r['region'] for r in requests if r['status'] == 'complete']
    union = _union(completed)
    gaps, end = [], 0
    for start, stop in union:
        if start > end:
            gaps.append([end, start])
        end = stop
    if end < state['duration']:
        gaps.append([end, state['duration']])
    state['coverage'] = dict(planned_regions=planned, attempted_regions=attempted,
                             completed_regions=completed, searched_union=union,
                             completed_seconds=sum(b - a for a, b in union),
                             completed_window_seconds=sum(b - a for a, b in completed),
                             unsearched_regions=gaps)
    state['calls'] = dict(requested=len(requests), claimed=len(attempted),
                          completed=sum(r['status'] == 'complete' for r in requests),
                          failed=sum(r['status'] == 'failed' for r in requests),
                          cancelled=sum(r['status'] == 'cancelled' for r in requests))


def _initial(inputs):
    common = {'source_id', 'video_sha256', 'duration', 'query', 'checkpoint_sha256', 'method', 'call_budget'}
    if not isinstance(inputs, dict) or inputs.get('method') not in ['coarse', 'uniform']:
        raise ValueError('Supported coarse or uniform method required')
    _fields(inputs, common | ({'coarse_index'} if inputs['method'] == 'coarse' else set()))
    for key, limit in [('source_id', 200), ('query', 500)]:
        if not isinstance(inputs[key], str) or not inputs[key].strip() or len(inputs[key]) > limit:
            raise ValueError('Nonempty bounded source identity and query required')
    for key in ['video_sha256', 'checkpoint_sha256']:
        _sha(inputs[key])
    duration = _number(inputs['duration'])
    if not 150 < duration <= 300:
        raise ValueError('Initial long-video scope is (150,300] seconds')
    windows, start = [], 0
    while True:
        windows.append([start, min(start + 150, duration)])
        if windows[-1][1] == duration:
            break
        start += 120
    budget = inputs['call_budget']
    if type(budget) is not int or not 1 <= budget <= len(windows):
        raise ValueError('Integer window budget from one through available windows required')
    if inputs['method'] == 'coarse':
        index = inputs['coarse_index']
        _fields(index, {'scope', 'source_id', 'video_sha256', 'duration', 'query_sha256',
                        'encoder_sha256', 'recipe', 'entries'})
        if (index['scope'] != 'long-video-coarse-relevance-v1' or index['recipe'] != RECIPE or
            any(index[key] != inputs[key] for key in ['source_id', 'video_sha256', 'duration']) or
            index['query_sha256'] != hashlib.sha256(inputs['query'].encode()).hexdigest()):
            raise ValueError('Coarse index must bind this source, query and window recipe')
        _sha(index['encoder_sha256'])
        if not isinstance(index['entries'], list) or len(index['entries']) != len(windows):
            raise ValueError('Exactly one coarse relevance entry per window required')
        relevance = {}
        for entry in index['entries']:
            _fields(entry, {'window_id', 'relevance'})
            identifier = entry['window_id']
            if type(identifier) is not int or identifier not in range(len(windows)) or identifier in relevance:
                raise ValueError('Unique chronological window IDs required')
            relevance[identifier] = _number(entry['relevance'])
        selected = sorted(relevance, key=lambda i: (-relevance[i], i))[:budget]
    else:
        selected = [len(windows) // 2] if budget == 1 else [
            i * (len(windows) - 1) // (budget - 1) for i in range(budget)]
    input_hash = _hash(inputs)
    requests = [dict(window_id=i, region=windows[i],
                     request_sha256=_hash(dict(plan_sha256=input_hash, window_id=i, region=windows[i])),
                     status='not_attempted') for i in selected]
    state = dict(status='ready', duration=duration, windows=windows, requests=requests,
                 skipped_window_ids=[i for i in range(len(windows)) if i not in selected],
                 candidates=[], shown=None, selected=None, reply=None)
    _coverage(state)
    return state


def plan(inputs):
    return dict(scope=SCOPE, input=copy.deepcopy(inputs), events=[], state=_initial(inputs))


def _apply(previous, kind, payload):
    state = copy.deepcopy(previous)
    if kind == 'claim':
        _fields(payload, {'window_id'})
        if state['status'] != 'ready' or type(payload['window_id']) is not int:
            raise ValueError('Only a ready coordinator can claim its next window')
        request = next(r for r in state['requests'] if r['status'] == 'not_attempted')
        if request['window_id'] != payload['window_id']:
            raise ValueError('Claims must follow the frozen window priority')
        request['status'] = 'running'
        state['status'] = 'searching'
    elif kind == 'result':
        _fields(payload, {'window_id', 'request_sha256', 'candidates'})
        if state['status'] != 'searching':
            raise ValueError('A result requires an outstanding claimed call')
        request = next(r for r in state['requests'] if r['status'] == 'running')
        if (type(payload['window_id']) is not int or request['window_id'] != payload['window_id'] or
            request['request_sha256'] != payload['request_sha256']):
            raise ValueError('Window result does not match the frozen request')
        candidates = payload['candidates']
        if not isinstance(candidates, list) or not 1 <= len(candidates) <= 10:
            raise ValueError('One through ten local candidates required')
        offset, stop = request['region']
        prior_score = 1
        for rank, candidate in enumerate(candidates):
            _fields(candidate, {'start', 'end', 'score'})
            start, end, score = [_number(candidate[k]) for k in ['start', 'end', 'score']]
            if not 0 <= start < end <= stop - offset or not 0 <= score <= prior_score:
                raise ValueError('Window-local endpoints and descending scores in [0,1] required')
            prior_score = score
            start, end = offset + start, offset + end
            origin = dict(window_id=request['window_id'], candidate_rank=rank, score=score)
            duplicate = next((c for c in state['candidates'] if c['start'] == start and c['end'] == end), None)
            if duplicate is None:
                state['candidates'].append(dict(start=start, end=end, origins=[origin]))
            else:
                duplicate['origins'].append(origin)
        request['status'] = 'complete'
        complete = all(r['status'] == 'complete' for r in state['requests'])
        state['status'] = 'awaiting_reply' if complete else 'ready'
        if complete:
            state['shown'] = copy.deepcopy(state['candidates'][0])
            state['selected'] = copy.deepcopy(state['shown'])
    elif kind == 'reply':
        _fields(payload, {'reply'})
        if state['status'] != 'awaiting_reply' or payload['reply'] not in ['earlier', 'later', 'overlap', 'unsure']:
            raise ValueError('One valid reply is allowed after all windows complete')
        reply = payload['reply']
        state['reply'] = reply
        shown = state['shown']
        compatible = [c for c in state['candidates']
                      if relation([c['start'], c['end']], [shown['start'], shown['end']]) == reply]
        state['selected'] = copy.deepcopy(shown if reply == 'unsure' else compatible[0] if compatible else None)
        state['status'] = 'complete' if state['selected'] is not None else 'unresolved'
    elif kind == 'fail':
        _fields(payload, {'window_id', 'request_sha256', 'reason'})
        if state['status'] != 'searching':
            raise ValueError('Failure requires an outstanding claim')
        request = next(r for r in state['requests'] if r['status'] == 'running')
        if (type(payload['window_id']) is not int or payload['window_id'] != request['window_id'] or
            payload['request_sha256'] != request['request_sha256'] or
            not isinstance(payload['reason'], str) or not payload['reason'].strip() or len(payload['reason']) > 500):
            raise ValueError('Failure must identify its request and bounded reason')
        request['status'] = 'failed'
        state.update(status='failed', selected=None, failure_reason=payload['reason'])
    elif kind == 'cancel':
        _fields(payload, set())
        if state['status'] not in ['ready', 'searching', 'awaiting_reply']:
            raise ValueError('Only an active coordinator can be cancelled')
        for request in state['requests']:
            if request['status'] == 'running':
                request['status'] = 'cancelled'
        state.update(status='cancelled', selected=None)
    elif kind == 'finish':
        _fields(payload, set())
        if state['status'] != 'awaiting_reply':
            raise ValueError('Finish requires a completed initial batch')
        state['status'] = 'complete'
    else:
        raise ValueError('Unknown coordinator event')
    _coverage(state)
    return state


def transition(trace, kind, payload):
    state = replay(trace)
    event = dict(sequence=len(trace['events']), type=kind, payload=copy.deepcopy(payload),
                 previous=trace['events'][-1]['sha256'] if trace['events'] else _hash(trace['input']))
    result = copy.deepcopy(trace)
    result['state'] = _apply(state, kind, payload)
    result['events'].append(dict(event, sha256=_hash(event)))
    return result


def replay(trace):
    _fields(trace, {'scope', 'input', 'events', 'state'})
    if trace['scope'] != SCOPE or not isinstance(trace['events'], list):
        raise ValueError('Versioned coordinator trace required')
    state = _initial(trace['input'])
    if len(trace['events']) > 2 * len(state['requests']) + 1:
        raise ValueError('Trace exceeds the finite event allowance')
    previous = _hash(trace['input'])
    for number, event in enumerate(trace['events']):
        _fields(event, {'sequence', 'type', 'payload', 'previous', 'sha256'})
        content = {k: event[k] for k in ['sequence', 'type', 'payload', 'previous']}
        if (type(event['sequence']) is not int or event['sequence'] != number or
            event['previous'] != previous or event['sha256'] != _hash(content)):
            raise ValueError('Coordinator event hash or order differs')
        state = _apply(state, event['type'], event['payload'])
        previous = event['sha256']
    if _hash(state) != _hash(trace['state']):
        raise ValueError('Stored coordinator state differs from replay')
    return state
