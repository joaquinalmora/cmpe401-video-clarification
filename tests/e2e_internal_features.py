"""Synthetic subprocess verification of target-free internal-study features and CLIP control."""
import argparse
import copy
import json
import math
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def example():
    import torch
    item=dict(source_video_id='synthetic',vid='synthetic_0_4',qid=1,query='synthetic query',duration=4.,
              shown=[0.,4.],response='overlap',candidates=[dict(start=a,end=b,score=.9-i*.1,rank=i+1)
              for i,(a,b) in enumerate([(0.,4.),(0.,2.),(2.,4.)])])
    video=torch.tensor([[-1.,0.,0.,0.],[0.,1.,0.,0.]])
    text=torch.tensor([[1.,0.,0.,0.],[1.,0.,0.,0.],[0.,1.,0.,0.]])
    projection=torch.tensor([[0.,1.,0.,0.],[-1.,0.,0.,0.],[0.,0.,1.,0.],[0.,0.,0.,1.]])
    torch.manual_seed(701)
    hidden=torch.nn.Sequential(torch.nn.Linear(26,32),torch.nn.ReLU()).requires_grad_(False).eval()
    return item,video,text,projection,hidden


def child(scenario):
    import numpy as np
    import torch
    sys.path.insert(0,str(ROOT/'src'))
    from clarify_video.intent_internal_features import build_features,geometry_features,select_clip
    torch.set_num_threads(2);torch.set_num_interop_threads(2)
    item,video,text,projection,model=example()
    if scenario=='target_input':item['target']=[0.,2.]
    elif scenario=='candidate_target':item['candidates'][0]['target']=[0.,2.]
    elif scenario=='unsafe_model':model.requires_grad_(True)
    elif scenario=='training_model':model.train()
    elif scenario=='projection_shape':projection=projection[:2]
    elif scenario=='empty_text':text=text[:0]
    if scenario in ['target_input','candidate_target','unsafe_model','training_model','projection_shape','empty_text']:
        build_features(item,video,text,projection,model)
        raise AssertionError('Unsafe input was accepted')
    if scenario=='projection':
        result=build_features(item,video,text,projection,model)
        chosen=select_clip(result['bank'],result['clip_scores'],item['shown'],item['response'])
        pooled=np.array([[-1.,1.,0.,0.],[-1.,0.,0.,0.],[0.,1.,0.,0.]])
        pooled/=np.linalg.norm(pooled,axis=1,keepdims=True)
        unprojected=text[-1].numpy();mean=(text.mean(0)@projection).numpy();mean/=np.linalg.norm(mean)
        return dict(chosen=chosen,unprojected_index=int(np.argmax(pooled@unprojected)),
                    projected_mean_index=int(np.argmax(pooled@mean)),clip_scores=result['clip_scores'].tolist(),
                    hidden_shape=list(result['hidden'].shape),geometry_shape=list(result['geometry'].shape))
    if scenario=='geometry':
        bank=[dict(start=0.,end=2.,original_rank=2,original_score=.8)]
        return dict(values=geometry_features(bank,[4.,6.],8.).tolist())
    if scenario=='fractional':
        item.update(duration=3.,shown=[1.,2.],candidates=[dict(start=1.,end=2.,score=.9,rank=1)])
        video=torch.tensor([[1.,0.,0.,0.],[0.,1.,0.,0.]])
        text=torch.tensor([[0.,1.,0.,0.],[1.,0.,0.,0.]])
        result=build_features(item,video,text,torch.eye(4),model)
        return dict(interval=[result['bank'][0]['start'],result['bank'][0]['end']],score=float(result['clip_scores'][0]))
    if scenario=='independence':
        before={name:p.detach().clone() for name,p in model.state_dict().items()}
        video_before=video.clone();text_before=text.clone();projection_before=projection.clone()
        video.requires_grad_(True);text.requires_grad_(True)
        first=build_features(item,video,text,projection,model)
        other=copy.deepcopy(item);other.update(response='earlier',source_video_id='other',vid='other_0_4',qid=99)
        second=build_features(other,video,text,projection,model)
        return dict(bank_equal=first['bank']==second['bank'],arrays_equal=all(np.array_equal(first[key],second[key]) for key in ['hidden','geometry','clip_scores']),
                    no_grad=video.grad is None and text.grad is None and all(p.grad is None for p in model.parameters()),
                    model_unchanged=all(torch.equal(before[k],v) for k,v in model.state_dict().items()),
                    inputs_unchanged=torch.equal(video_before,video) and torch.equal(text_before,text) and torch.equal(projection_before,projection))
    if scenario=='selection':
        bank=[dict(start=a,end=b,original_rank=i+1,original_score=.9-i*.1)
              for i,(a,b) in enumerate([(4.,6.),(0.,1.),(1.,2.)])]
        scores=np.array([.1,.5,.5])
        return dict(tie=select_clip(bank,scores,[4.,6.],'earlier'),empty=select_clip(bank,scores,[4.,6.],'later'))
    raise ValueError('Unknown synthetic case')


def run(output):
    output.mkdir(parents=True,exist_ok=False)
    env=os.environ|dict(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2')
    checks=[]
    def invoke(scenario):
        r=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'--case',scenario],env=env,capture_output=True,text=True,timeout=30)
        (output/(scenario+'.log')).write_text(r.stdout+r.stderr)
        return r
    for scenario in ['projection','geometry','fractional','independence','selection']:
        r=invoke(scenario);assert r.returncode==0,r.stderr
        result=json.loads(r.stdout)
        if scenario=='projection':
            assert result['chosen']['start']==0. and result['chosen']['end']==2.
            assert result['unprojected_index']==2 and result['projected_mean_index']==0
            assert abs(result['clip_scores'][1]-1.)<1e-7
            assert result['hidden_shape']==[3,32] and result['geometry_shape']==[3,20]
        elif scenario=='geometry':
            expected=[0.,.25,.5,.75,0.,0.,0.,0.,.0625,.125,.1875,.25,.375,.5625,1.,0.,0.,.8,1.,.5]
            assert result['values']==[expected],result
        elif scenario=='fractional':
            assert result['interval']==[1.,2.] and abs(result['score']-1/math.sqrt(2))<1e-6
        elif scenario=='independence':assert all(result.values()),result
        elif scenario=='selection':
            assert result['tie']==dict(start=0.,end=1.,score=.5)
            assert result['empty']==dict(start=4.,end=6.,score=.1)
        checks.append(scenario+' public feature/control behavior verified')
    for scenario in ['target_input','candidate_target','unsafe_model','training_model','projection_shape','empty_text']:
        r=invoke(scenario);assert r.returncode!=0 and 'AssertionError' not in r.stderr,r.stderr
        checks.append(scenario+' refused')
    receipt=dict(status='passed',check_count=len(checks),checks=checks,synthetic_only=True,
                 real_data_access=False,pretrained_models_loaded=False,development_scored=False,confirmation_scored=False)
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path);p.add_argument('--case')
    args=p.parse_args()
    print(json.dumps(child(args.case) if args.case else run(args.output.resolve()),indent=2))
