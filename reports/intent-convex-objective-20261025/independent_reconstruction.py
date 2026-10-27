"""Independent endpoint, gradient and reported interval-gap reconstruction; no optimization."""
from decimal import Context,Decimal,ROUND_CEILING,ROUND_FLOOR
import hashlib
import json
from pathlib import Path
import time
import numpy as np

ROOT=Path(__file__).resolve().parents[2];RUN=ROOT/'outputs/intent-convex-objective-main-20261025'
RESPONSES=['earlier','later','overlap']
def read(path):return json.loads(path.read_text())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def overlap(a,b):
    shared=max(0.,min(a[1],b[1])-max(a[0],b[0]))
    return shared/(a[1]-a[0]+b[1]-b[0]-shared)


def main():
    began=time.monotonic();m=read(RUN/'manifest.json');e=read(RUN/'ending.json')
    assert sha(RUN/'manifest.json')==read(RUN/'source-freeze.json')['manifest_sha256']
    for kind in ['source_sha256','input_sha256','parent_provenance_sha256']:
        for name,expected in m[kind].items():
            assert 'Confidential' not in Path(name).parts
            assert sha(Path(name))==expected
    folder=RUN/'inputs';inputs=read(folder/'method-inputs.json');labels=read(folder/'training-supervision.json');data=read(folder/'hidden-features.json')
    result=read(RUN/'experiment/result.json');certificate=result['certificate'];weights=np.asarray(result['weights'],dtype='float64')
    assert weights.shape==(3,32) and np.max(np.abs(weights))<=1000 and len(inputs)==8 and len(data)==4
    assert {v['split'] for v in labels.values()}=={'train'}
    gradient=np.zeros((3,32));objective=0.;hits={};margins=[]
    for episode,item in inputs.items():
        h=np.asarray(data[item['source_video_id']]['hidden'],dtype='float64');bank=data[item['source_video_id']]['bank'];channel=RESPONSES.index(item['response'])
        positive=np.array([overlap([c['start'],c['end']],labels[episode]['target'])>=.5 for c in bank]);negative=~positive
        logits=h@weights[channel];exp=np.exp(logits-logits.max());probability=exp/exp.sum()
        objective+=(float(logits.max())+float(np.log(exp.sum()))-float(logits[positive].mean()))/8
        gradient[channel]+=(np.sum(h*probability[:,None],axis=0)-np.mean(h[positive],axis=0))/8
        margin=float(logits[positive].max()-logits[negative].max());margins.append(margin)
        for dtype,key in [('float64','predictions_float64'),('float32','predictions_float32')]:
            scores=h.astype(dtype)@weights[channel].astype(dtype);chosen=bank[int(scores.argmax())]
            window=[chosen['start'],chosen['end']];value=overlap(window,labels[episode]['target'])
            row=result[key][episode]
            assert row['interval']==window and row['hit']==(value>=.5) and abs(row['iou']-value)<1e-12
            if dtype=='float64':hits[episode]=value>=.5
    assert abs(objective-certificate['decimal_objective'])<1e-10
    point=np.asarray(certificate['float64_gradient']);assert np.max(np.abs(point-gradient))<1e-12
    lo=Context(prec=80,rounding=ROUND_FLOOR);hi=Context(prec=80,rounding=ROUND_CEILING)
    total=Decimal(0)
    for r in range(3):
        for j in range(32):
            a,b=map(Decimal,certificate['gradient_intervals'][r][j]);w=Decimal.from_float(float(weights[r,j]))
            terms=[hi.add(hi.multiply(g,w),hi.multiply(Decimal(1000),g.copy_abs())) for g in [a,b]]
            total=hi.add(total,max(terms))
    upper=hi.add(max(Decimal(0),total),Decimal.from_float(1e-7))
    assert float(upper)<=certificate['certified_gap_upper_bound']<=1e-3
    assert certificate['numerical_allowance_justified'] and certificate['arithmetic_uncertainty_upper_bound']<=1e-7
    lower=lo.subtract(Decimal(certificate['objective_interval'][0]),upper)
    assert certificate['lower_bound']<=float(lower)
    pairs=sum(all(hits[i] for i,v in inputs.items() if v['source_video_id']==s) for s in m['source_order'])
    assert pairs==result['source_pairs']==4 and sum(hits.values())==result['hits_float64']==result['hits_float32']==8
    assert result['classification']=='adequately_optimized_endpoint_with_complete_train_pairs'
    state=read(RUN/'ledger/state.json');assert state['status']=='idle' and state['active_stage'] is None
    assert e['status']=='complete' and e['result_sha256']==sha(RUN/'experiment/result.json') and e['ledger_sha256']==sha(RUN/'ledger/state.json')
    assert state['heavy_process_wall_seconds_used']==e['charged_seconds']<=600
    assert sum(x['wall_seconds'] for x in state['stage_receipts'])==e['charged_seconds']
    import psutil
    launch=read(RUN/'experiment/launch.json');owned=read(RUN/'experiment/owned-processes.json')+[dict(pid=launch['supervisor_pid'],created=launch['supervisor_create_time'])]
    for item in owned:
        try:
            p=psutil.Process(item['pid'])
            assert abs(p.create_time()-item['created'])>=.01 or not p.is_running() or p.status()==psutil.STATUS_ZOMBIE
        except psutil.NoSuchProcess:pass
    receipt=dict(status='independently_reconstructed',objective=objective,gap_upper_bound=certificate['certified_gap_upper_bound'],
                 source_pairs=pairs,hits=8,episodes=8,minimum_positive_negative_logit_margin=min(margins),
                 coefficient_maximum=float(np.abs(weights).max()),source_bindings=len(m['source_sha256']),input_bindings=len(m['input_sha256']),parent_bindings=len(m['parent_provenance_sha256']),
                 identities_checked=len(owned),all_owned_ended=True,manifest_sha256=sha(RUN/'manifest.json'),result_sha256=sha(RUN/'experiment/result.json'),
                 reconstruction_sha256=sha(Path(__file__)),elapsed_seconds=time.monotonic()-began,solver_calls=0,hidden_forwards=0,
                 limits=['Independent float64 objective/gradient, interval-gap combination and all predictions checked; outward Decimal objective/gradient enclosure generation is separately covered by its analytical process tests and source review.',
                         'A small objective gap does not prove uniqueness of the optimal argmax or held-out benefit.'])
    with (Path(__file__).parent/'independent-verification.json').open('x') as stream:json.dump(receipt,stream,indent=2);stream.write('\n')
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':main()
