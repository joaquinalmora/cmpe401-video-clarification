"""Pure, target-free one-question sessions with deterministic hash-chain replay."""
import copy
import hashlib
import json
import math
import re
from .feedback_protocol import relation,crop_plan,valid_window

STRATEGIES=('filter','recover_if_empty','always_search')
REPLIES=('earlier','later','overlap','unsure')
ZERO='0'*64


def _number(value):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):raise ValueError('Finite numeric value required')
    return value


def _window(window,duration):
    if not isinstance(window,list) or len(window)!=2:raise ValueError('Two-element interval required')
    for value in window:_number(value)
    valid_window(window,duration)


def _prediction(value,initial=True):
    fields={'query','duration','video_sha256','checkpoint_sha256','backend','region','candidates'}
    if not isinstance(value,dict) or set(value)!=fields:raise ValueError('Exact target-free prediction fields required')
    if not isinstance(value['query'],str) or not value['query'].strip() or len(value['query'])>500:raise ValueError('Nonempty query up to500 characters required')
    duration=_number(value['duration'])
    if not 0<duration<=150:raise ValueError('Duration must be in(0,150]')
    for field in ['video_sha256','checkpoint_sha256']:
        if not isinstance(value[field],str) or not re.fullmatch('[0-9a-fA-F]{64}',value[field]):raise ValueError('SHA256 provenance required')
    if value['backend'] not in ['synthetic','moment_detr']:raise ValueError('Unknown retrieval backend')
    _window(value['region'],duration)
    if initial and value['region']!=[0,duration]:raise ValueError('Initial region must cover the complete clip')
    candidates=value['candidates']
    if not isinstance(candidates,list) or not (1 if initial else 0)<=len(candidates)<=10:raise ValueError('One to ten initial or zero to ten recovery candidates required')
    previous=1.
    for candidate in candidates:
        if not isinstance(candidate,dict) or set(candidate)!={'start','end','score'}:raise ValueError('Exact target-free candidate fields required')
        _window([candidate['start'],candidate['end']],duration);score=_number(candidate['score'])
        if not 0<=score<=previous:raise ValueError('Finite descending scores in[0,1] required')
        if candidate['start']<value['region'][0] or candidate['end']>value['region'][1]:raise ValueError('Absolute candidates must lie inside retrieval region')
        previous=score


def _request(request):
    if not isinstance(request,dict) or set(request)!={'strategy','max_recovery_calls'} or request['strategy'] not in STRATEGIES:
        raise ValueError('Exact supported strategy request required')
    if type(request['max_recovery_calls']) is not int or request['max_recovery_calls'] not in [0,1]:raise ValueError('Recovery budget is zero or one')


def _hash(event):
    return hashlib.sha256(json.dumps(event,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def _compatible(prediction,reply,shown):
    return [candidate for candidate in prediction['candidates'] if relation([candidate['start'],candidate['end']],shown)==reply]


def _complete(state,pool,success_reason,empty_reason):
    result=copy.deepcopy(state)
    result.update(status='complete' if pool else 'unresolved',selected=copy.deepcopy(max(pool,key=lambda c:c['score'])) if pool else None,
                  reason=success_reason if pool else empty_reason)
    return result


def _apply(state,initial,request,kind,payload):
    state=copy.deepcopy(state)
    if kind=='reply':
        if state['status']!='awaiting_reply' or set(payload)!={'reply'} or payload['reply'] not in REPLIES:raise ValueError('One valid answer is allowed while awaiting reply')
        reply=payload['reply'];state['reply']=reply
        if reply=='unsure':return _complete(state,[initial['candidates'][0]],'unsure_kept_shown','')
        originals=_compatible(initial,reply,state['shown'])
        if request['strategy']=='filter' or request['strategy']=='recover_if_empty' and originals:
            return _complete(state,originals,'compatible_original','no_compatible_original')
        if state['recovery_attempts']>=request['max_recovery_calls']:
            return _complete(state,originals,'recovery_budget_exhausted_original_fallback','recovery_budget_exhausted')
        crop=crop_plan(state['shown'],reply,state['duration'],math.ceil(state['duration']/2))
        if crop is None:return _complete(state,originals,'empty_recovery_region_original_fallback','empty_recovery_region')
        state.update(status='pending_recovery',region=crop['support'],recovery_attempts=state['recovery_attempts']+1,
                     retrieval_calls=state['retrieval_calls']+1,reason='recovery_requested')
        return state
    if kind=='recovery_prediction':
        if state['status']!='pending_recovery' or set(payload)!={'prediction'}:raise ValueError('Recovery requires a pending request')
        prediction=payload['prediction'];_prediction(prediction,initial=False)
        if any(prediction[k]!=initial[k] for k in ['query','duration','video_sha256','checkpoint_sha256','backend']) or prediction['region']!=state['region']:
            raise ValueError('Recovery provenance/locked region mismatch')
        originals=_compatible(initial,state['reply'],state['shown']);crops=_compatible(prediction,state['reply'],state['shown'])
        return _complete(state,originals+crops,'recovery_selected_compatible','no_compatible_candidate_after_recovery')
    if kind=='cancel':
        if payload or state['status'] not in ['awaiting_reply','pending_recovery']:raise ValueError('Only an active session can be cancelled')
        state.update(status='cancelled',selected=None,reason='user_cancelled')
        return state
    if kind=='finish':
        if payload or state['status']!='awaiting_reply':raise ValueError('Finish without question requires awaiting reply')
        return _complete(state,[initial['candidates'][0]],'finished_without_question','')
    if kind=='recovery_failed':
        if state['status']!='pending_recovery' or set(payload)!={'reason'} or not isinstance(payload['reason'],str) or not payload['reason'].strip() or len(payload['reason'])>500:
            raise ValueError('Pending recovery and a nonempty error reason up to500 characters required')
        return _complete(state,_compatible(initial,state['reply'],state['shown']),'recovery_failed_original_fallback','recovery_failed_no_compatible_candidate')
    raise ValueError('Unknown or illegal event')


def _calculate(trace):
    if not isinstance(trace,dict) or set(trace)!={'schema_version','request','events','state'} or type(trace['schema_version']) is not int or trace['schema_version']!=1:
        raise ValueError('Exact version1 trace required')
    _request(trace['request'])
    if not isinstance(trace['events'],list) or not trace['events']:raise ValueError('Initial prediction event required')
    previous=ZERO;state=None;initial=None
    for seq,event in enumerate(trace['events']):
        if not isinstance(event,dict) or set(event)!={'seq','type','payload','previous_sha256','sha256'} or type(event['seq']) is not int or event['seq']!=seq or event['previous_sha256']!=previous:
            raise ValueError('Event chain sequence or previous hash differs')
        body={key:event[key] for key in ['seq','type','payload','previous_sha256']}
        if event['sha256']!=_hash(body):raise ValueError('Event hash differs')
        previous=event['sha256'];payload=event['payload']
        if not isinstance(payload,dict):raise ValueError('Exact event payload required')
        if seq==0:
            if event['type']!='initial_prediction' or set(payload)!={'prediction','request'} or _hash(payload['request'])!=_hash(trace['request']):raise ValueError('Initial event must bind prediction and request')
            initial=payload['prediction'];_prediction(initial)
            state=dict(status='awaiting_reply',query=initial['query'],duration=initial['duration'],backend=initial['backend'],
                       shown=[initial['candidates'][0]['start'],initial['candidates'][0]['end']],selected=None,reply=None,
                       region=copy.deepcopy(initial['region']),recovery_attempts=0,retrieval_calls=1,reason='awaiting_reply')
        else:state=_apply(state,initial,trace['request'],event['type'],payload)
    return state


def replay(trace):
    """Validate chain and legal actions, recalculate state, reject stored-state edits."""
    state=_calculate(trace)
    if _hash(trace['state'])!=_hash(state):raise ValueError('Stored state differs from deterministic replay')
    return copy.deepcopy(state)


def _append(trace,kind,payload):
    replay(trace)
    result=copy.deepcopy(trace)
    body=dict(seq=len(result['events']),type=kind,payload=copy.deepcopy(payload),previous_sha256=result['events'][-1]['sha256'])
    result['events'].append(body|dict(sha256=_hash(body)))
    result['state']=_calculate(result)
    return result


def start(prediction,strategy='recover_if_empty',max_recovery_calls=1):
    request=dict(strategy=strategy,max_recovery_calls=max_recovery_calls);_request(request);_prediction(prediction)
    body=dict(seq=0,type='initial_prediction',payload=dict(prediction=copy.deepcopy(prediction),request=copy.deepcopy(request)),previous_sha256=ZERO)
    trace=dict(schema_version=1,request=request,events=[body|dict(sha256=_hash(body))],state={})
    trace['state']=_calculate(trace)
    return trace


def respond(trace,reply):
    return _append(trace,'reply',dict(reply=reply))


def recover(trace,prediction):
    return _append(trace,'recovery_prediction',dict(prediction=prediction))


def cancel(trace):
    return _append(trace,'cancel',{})


def fail_recovery(trace,reason):
    return _append(trace,'recovery_failed',dict(reason=reason))


def finish(trace):
    return _append(trace,'finish',{})
