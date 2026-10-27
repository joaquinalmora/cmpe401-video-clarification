"""Reference-free CLIP window selection and bounded fresh-case collection."""
import json
import math
import shutil
import time
from pathlib import Path
import numpy as np
from .data import write_json
from .metrics import temporal_iou


def project_query(text_tokens,projection):
    tokens=np.asarray(text_tokens,dtype=np.float64);matrix=np.asarray(projection,dtype=np.float64)
    if tokens.ndim!=2 or matrix.ndim!=2 or tokens.shape[1]!=matrix.shape[0] or not len(tokens):raise ValueError('Invalid cached text/projection shapes')
    q=tokens[-1]@matrix;norm=np.linalg.norm(q)
    if not np.isfinite(q).all() or norm==0:raise ValueError('Invalid projected CLIP query')
    return q/norm


def replace_third(choices,duration,video_features,joint_query):
    if len(choices)<3:return [dict(c) for c in choices]
    frames=np.asarray(video_features,dtype=np.float64);q=np.asarray(joint_query,dtype=np.float64)
    if frames.ndim!=2 or frames.shape[1:]!=q.shape or not len(frames) or not np.isfinite(frames).all() or not np.isfinite(q).all():raise ValueError('Invalid CLIP features')
    norms=np.linalg.norm(frames,axis=1)
    if np.any(norms==0) or np.linalg.norm(q)==0:raise ValueError('Zero CLIP feature')
    for c in choices:
        if not 0<=c['start']<c['end']<=duration:raise ValueError('Invalid choice bounds')
    width=choices[2]['end']-choices[2]['start'];original=choices[2]['start'];n=len(frames);bin_width=duration/n
    starts=sorted({original,duration-width}|{i*bin_width for i in range(n+1) if i*bin_width<=duration-width})
    similarity=(frames/norms[:,None])@(q/np.linalg.norm(q));left=np.arange(n)*bin_width;right=left+bin_width
    candidates=[]
    for start in starts:
        end=start+width
        if any(temporal_iou([start,end],[c['start'],c['end']])>=.7 for c in choices[:2]):continue
        overlap=np.maximum(0,np.minimum(right,end)-np.maximum(left,start));score=float(overlap@similarity/overlap.sum())
        candidates.append((score,start==original,start,end))
    if not candidates:return [dict(c) for c in choices]
    score,unchanged,start,end=min(candidates,key=lambda row:(-row[0],not row[1],row[2]))
    third=dict(choices[2]) if unchanged else {'id':choices[2]['id'],'start':start,'end':end,'origin':'CLIP_window'}
    third['clip_similarity']=score;third['selection_method']='fixed_duration_CLIP_mean_cosine'
    return [dict(c) for c in choices[:2]]+[third]


def collect_cases(planned,output,process,stop_at,stop_requested,config):
    """One fresh bounded session; interrupted cases remain marked and never retry."""
    output=Path(output);state_path=output/'collection-state.json'
    if state_path.exists():raise ValueError('Existing collection evidence; no automatic retry/resume')
    assert len({r['source_video_id'] for r in planned})==len(planned)
    state={'status':'running','rows':[],'failures':[],'in_flight':None,'network_bytes':0,'attempts':0,'reason':None}
    write_json(state_path,state);started=time.perf_counter();case_seconds=[]
    def persist():write_json(state_path,state)
    while state['attempts']<len(planned):
        if stop_requested() or time.time()>=stop_at:state['reason']='signal' if stop_requested() else 'session_window';break
        if state['network_bytes']>=config['network_payload_cap']:state['reason']='network_payload_cap';break
        if shutil.disk_usage(output).free<config['min_free_disk_bytes']:state['reason']='low_disk_space';break
        row=planned[state['attempts']];state['in_flight']=row['qid'];persist();begin=time.perf_counter()
        try:
            outcome=process(row,state,persist)
        except ExpectedCollectionFailure as error:
            state['failures'].append({'qid':row['qid'],'source_video_id':row['source_video_id'],'error':str(error)})
        except InterruptedError as error:
            if not stop_requested() and time.time()<stop_at:state['reason']='unexpected_interruption';persist();raise
            state['failures'].append({'qid':row['qid'],'source_video_id':row['source_video_id'],'error':'interrupted_without_retry: '+str(error)})
            state['attempts']+=1;state['in_flight']=None;state['reason']='signal' if stop_requested() else 'session_window';persist();break
        except BaseException:
            state['reason']='unexpected_or_interrupted_case';persist();raise
        else:
            assert outcome['qid']==row['qid'];state['rows'].append(outcome)
        case_seconds.append(time.perf_counter()-begin);state['attempts']+=1;state['in_flight']=None;persist()
        if state['attempts']==8 and len(planned)>8:
            projection=float(np.mean(case_seconds))*(len(planned)-8);remaining=stop_at-time.time()
            state['timing_gate']={'attempts':8,'mean_case_seconds':float(np.mean(case_seconds)),'projected_remaining_seconds':projection,'conservative_seconds':2*projection+60,'remaining_seconds':remaining,'passed':2*projection+60<=remaining};persist()
            if not state['timing_gate']['passed']:state['reason']='timing_gate';break
    state.update(status='complete' if state['attempts']==len(planned) else 'partial',collection_seconds=time.perf_counter()-started,unattempted_qids=[r['qid'] for r in planned[state['attempts']:]])
    persist();return state


class ExpectedCollectionFailure(Exception):
    """An expected unavailable/oversize/network-failed case, retained without replacement."""
