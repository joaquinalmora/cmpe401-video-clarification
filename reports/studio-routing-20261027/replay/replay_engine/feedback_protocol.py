"""Annotation simulator and prediction-only controls use separate interfaces."""
import math
from .metrics import normalize_candidates
RESPONSES=('earlier','later','overlap','unsure')


def valid_window(window,duration):
    if len(window)!=2 or not all(math.isfinite(v) for v in window) or not 0<=window[0]<window[1]<=duration:raise ValueError('Invalid interval')


def relation(window,shown):
    if window[1]<=shown[0]:return 'earlier'
    if window[0]>=shown[1]:return 'later'
    return 'overlap'


def simulate_response(shown,references,duration):
    valid_window(shown,duration)
    if not references:raise ValueError('Reference set must not be empty')
    for window in references:valid_window(window,duration)
    directions={relation(window,shown) for window in references}
    return next(iter(directions)) if len(directions)==1 else 'unsure'


def pool_candidate(candidates,crop_candidates,shown,response):
    if response not in RESPONSES:raise ValueError('Invalid categorical feedback')
    if response=='unsure':return dict(candidates[0])
    compatible=[c for c in candidates+crop_candidates if relation([c['start'],c['end']],shown)==response]
    return dict(max(compatible,key=lambda c:c['score'])) if compatible else dict(candidates[0])


def filter_candidate(candidates,shown,response):
    return pool_candidate(candidates,[],shown,response)


def crop_plan(shown,response,duration,frame_count):
    valid_window(shown,duration)
    if response not in RESPONSES:raise ValueError('Invalid categorical feedback')
    if response=='unsure':return None
    s,e=shown;w=e-s
    left,right=(0.,s) if response=='earlier' else (e,duration) if response=='later' else (max(0.,s-w),min(duration,e+w))
    if right<=left:return None
    first=max(0,min(frame_count,math.floor(left/2)))
    stop=max(0,min(frame_count,math.ceil(right/2)))
    if stop<=first:return None
    return dict(first=first,stop=stop,support=[2.*first,min(2.*stop,duration)],nominal_seconds=2.*(stop-first))


def map_crop_candidates(predictions,plan,shown,response):
    mapped=[];left,right=plan['support']
    for center,width,score in predictions:
        if not all(math.isfinite(v) for v in (center,width,score)):raise ValueError('Nonfinite crop prediction')
        start=max(left,left+(center-width/2)*plan['nominal_seconds'])
        end=min(right,left+(center+width/2)*plan['nominal_seconds'])
        if start<end and relation([start,end],shown)==response:mapped.append([start,end,score])
    return [dict(c,origin='crop') for c in normalize_candidates(mapped,right)]
