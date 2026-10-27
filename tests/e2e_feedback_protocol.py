"""Synthetic feedback→crop→candidate pipeline; no arrays or model required."""
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))

def run():
    from clarify_video.feedback_protocol import simulate_response,filter_candidate,crop_plan,map_crop_candidates,pool_candidate
    shown=[4.,6.]
    assert simulate_response(shown,[[0.,2.],[2.,4.]],10.)=='earlier'
    assert simulate_response(shown,[[6.,7.],[8.,9.]],10.)=='later'
    assert simulate_response(shown,[[3.,5.],[5.,7.]],10.)=='overlap'
    assert simulate_response(shown,[[0.,2.],[8.,9.]],10.)=='unsure'
    for refs in [[],[[2.,2.]],[[0.,float('nan')]]]:
        try:simulate_response(shown,refs,10.)
        except ValueError:pass
        else:raise AssertionError('Invalid supervision accepted')
    candidates=[dict(start=4.,end=6.,score=.9,rank=1),dict(start=1.,end=3.,score=.8,rank=2),dict(start=10.,end=12.,score=.7,rank=3)]
    assert filter_candidate(candidates,shown,'earlier')['rank']==2
    assert filter_candidate(candidates,shown,'later')['rank']==3
    assert filter_candidate(candidates,shown,'overlap')['rank']==1
    assert filter_candidate(candidates,shown,'unsure')==candidates[0]
    assert filter_candidate(candidates[:1],shown,'earlier')==candidates[0]
    displayed=[5.3,8.7]
    before=crop_plan(displayed,'earlier',13.,7);after=crop_plan(displayed,'later',13.,7);overlap=crop_plan(displayed,'overlap',13.,7)
    assert (before['first'],before['stop'])==(0,3)
    assert (after['first'],after['stop'])==(4,7)
    assert (overlap['first'],overlap['stop'])==(0,7)
    assert after['support']==[8.,13.]
    for prediction in [[float('nan'),.6,.95],[.5,float('nan'),.95],[.5,.6,float('nan')],[.5,.6,float('inf')]]:
        try:map_crop_candidates([prediction],after,displayed,'later')
        except ValueError:pass
        else:raise AssertionError('Nonfinite crop prediction accepted')
    mapped=map_crop_candidates([[.5,.6,.95],[.5,1.,.99]],after,displayed,'later')
    assert len(mapped)==1 and abs(mapped[0]['start']-9.2)<1e-10 and abs(mapped[0]['end']-12.8)<1e-10
    assert pool_candidate(candidates,mapped,displayed,'later')['origin']=='crop'
    tie=[dict(start=10.,end=12.,score=.7,origin='crop')]
    assert pool_candidate(candidates,tie,displayed,'later')['rank']==3
    assert crop_plan([0.,4.],'earlier',13.,7) is None
    assert crop_plan([11.,13.],'later',13.,7) is None
    assert crop_plan(displayed,'unsure',13.,7) is None
    assert pool_candidate(candidates,[],shown,'unsure')==candidates[0]
    return dict(status='passed',mode='synthetic_metadata_only',checks=['all-reference unanimity and ambiguous feedback','touching boundaries and invalid references','same-feedback filter and deterministic original fallback','outward rounding for fractional boundaries','overlap context and non-even duration','2m clock mapping then relation enforcement','nonfinite crop predictions refused','original-first score ties','zero-region and unsure bypass'],command='.venv/bin/python -B tests/e2e_feedback_protocol.py')

if __name__=='__main__':
    result=run()
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open('x') as out:json.dump(result,out,indent=2);out.write('\n')
    print(json.dumps(result,indent=2))
