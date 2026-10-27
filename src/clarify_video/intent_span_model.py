"""Direct response-dependent listwise span choice on frozen cached CLIP features."""
import hashlib
import json
from pathlib import Path

import torch
from torch import nn
from torch.nn import functional as F

from .feedback_protocol import relation
from .intent_candidate_audit import validate
from .intent_diagnostic_analysis import METHOD_FIELDS, score_predictions
from .intent_span_bank import make_bank, pair_order, coverage
from .metrics import temporal_iou

RESPONSES=['earlier','later','overlap']


def save(path,value):
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')


def state_digest(state):
    h=hashlib.sha256()
    for name,value in sorted(state.items()):
        h.update(name.encode());h.update(value.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()


def candidate_features(item,video,text):
    if set(item)!=METHOD_FIELDS:
        raise ValueError('Only target-free method fields enter span features')
    if video.ndim!=2 or text.ndim!=2 or video.shape[1]!=text.shape[1] or not torch.isfinite(video).all() or not torch.isfinite(text).all():
        raise ValueError('Finite paired frozen video/query feature sequences required')
    bank=make_bank(item['duration'],item['candidates'])
    duration=item['duration'];n=len(video)
    windows=torch.tensor([[c['start'],c['end']] for c in bank],dtype=torch.float64)
    bins=torch.arange(n+1,dtype=torch.float64)*duration/n
    weights=(torch.minimum(windows[:,1,None],bins[None,1:])-torch.maximum(windows[:,0,None],bins[None,:-1])).clamp_min(0)
    weights=(weights/weights.sum(1,keepdim=True)).to(video.dtype)
    pooled=F.normalize(weights@video,dim=-1)
    query=F.normalize(text.mean(0),dim=0).expand(len(bank),-1)
    shown=[v/duration for v in item['shown']]
    geometry=[]
    for c in bank:
        a,b=c['start']/duration,c['end']/duration
        response=relation([c['start'],c['end']],item['shown'])
        geometry.append([a,b,b-a,(a+b)/2,*shown,a-shown[0],b-shown[1],
                         *[float(response==r) for r in RESPONSES],
                         c['original_score'] if c['original_rank'] is not None else 0.,
                         float(c['original_rank'] is not None),1/c['original_rank'] if c['original_rank'] else 0.])
    matrix=torch.cat([pooled,query,pooled*query,video.new_tensor(geometry)],dim=1).detach()
    return bank,matrix


class SpanSelector(nn.Module):
    def __init__(self,dimension,answer_zeroed=False):
        super().__init__()
        self.hidden=nn.Sequential(nn.Linear(dimension,32),nn.ReLU())
        self.shared=nn.Linear(32,1)
        self.response_head=nn.Linear(32,3)
        self.answer_zeroed=answer_zeroed

    def forward(self,features,response):
        hidden=self.hidden(features)
        answer=self.response_head(hidden)
        return self.shared(hidden).squeeze(-1)+(answer.sum(-1)*0 if self.answer_zeroed else answer[:,RESPONSES.index(response)])


def infer(model,inputs,groups,features,banks,swapped=False):
    result={}
    model.eval()
    with torch.no_grad():
        for source,ids in groups.items():
            for i,episode in enumerate(ids):
                item=inputs[ids[1-i]] if swapped else inputs[episode]
                logits=model(features[source],item['response'])
                if not torch.isfinite(logits).all():
                    raise ValueError('Nonfinite direct selector logits')
                index=int(logits.argmax());chosen=banks[source][index]
                result[episode]=dict(start=chosen['start'],end=chosen['end'],score=float(logits[index]))
    return result


def run_capacity(inputs,labels,sources,caches,output,check,epochs=200,synthetic=False):
    groups=validate(inputs,labels,sources)
    if len(sources)!=4 or (epochs not in [2,200]) or (epochs==2 and not synthetic):
        raise ValueError('Four TRAIN sources, fixed seed701 and200epochs required')
    if not coverage(inputs,labels,sources,check,synthetic=True)['feasibility']['passed']:
        raise ValueError('All eight fixed diagnostic episodes must be coverable before fitting')
    banks,features,supervision={},{},{}
    for source,ids in groups.items():
        bank,matrix=candidate_features(inputs[ids[0]],*caches[source])
        banks[source],features[source]=bank,matrix
        for episode in ids:
            acceptable=torch.tensor([temporal_iou([c['start'],c['end']],labels[episode]['target'])>=.5 for c in bank],dtype=matrix.dtype)
            if not bool(acceptable.any()):raise ValueError('TRAIN target has no fixed-bank positive')
            supervision[episode]=acceptable/acceptable.sum()
    output=Path(output);arms={};snapshots=[0,1,2] if epochs==2 else [0,1,10,25,50,100,200]
    initializations=[];orders_by_arm=[];counts=[];updates=0;reloads=[];swap_checks=[];anchor_checks=[]
    feature_before={s:state_digest({'features':f}) for s,f in features.items()}
    for arm in ['anchor','feedback']:
        check();torch.manual_seed(701)
        model=SpanSelector(features[sources[0]].shape[1],answer_zeroed=arm=='anchor')
        initialization=state_digest(model.state_dict());initializations.append(initialization)
        parameters=sum(p.numel() for p in model.parameters());counts.append(parameters)
        optimizer=torch.optim.AdamW(model.parameters(),lr=1e-3,weight_decay=1e-4)
        history,orders=[],[];response_gradient=0.
        for epoch in range(epochs+1):
            check()
            if epoch:
                model.train();order=pair_order(sources,epoch);orders.append(order);losses=[]
                for source in order:
                    check();optimizer.zero_grad(set_to_none=True)
                    terms=[]
                    for episode in groups[source]:
                        logits=model(features[source],inputs[episode]['response'])
                        terms.append(-(supervision[episode]*F.log_softmax(logits,dim=0)).sum())
                    loss=torch.stack(terms).mean()
                    if not torch.isfinite(loss):raise ValueError('Nonfinite paired listwise loss')
                    loss.backward()
                    response_gradient=max(response_gradient,float(model.response_head.weight.grad.norm()))
                    torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
                    optimizer.step();updates+=1;losses.append(float(loss.detach()))
                history.append(dict(epoch=epoch,updates=len(order),loss=sum(losses)/len(losses)))
                save(output/'training-progress.json',dict(arm=arm,epoch=epoch,updates=updates))
            if epoch in snapshots:
                clean=infer(model,inputs,groups,features,banks)
                wrong=infer(model,inputs,groups,features,banks,True)
                metrics=score_predictions(clean,inputs,labels,groups)
                for a,b in groups.values():
                    swap_checks.append(wrong[a]==clean[b] and wrong[b]==clean[a])
                    if arm=='anchor':anchor_checks.append(clean[a]==clean[b])
                save(output/f'{arm}-epoch-{epoch:03}.json',dict(epoch=epoch,clean=clean,swapped=wrong,metrics=metrics))
        final={k:v.detach().clone() for k,v in model.state_dict().items()}
        torch.save(dict(state=final,dimension=features[sources[0]].shape[1],epoch=epochs,seed=701,answer_zeroed=arm=='anchor'),output/(arm+'-final.pt'))
        reloaded=SpanSelector(features[sources[0]].shape[1],answer_zeroed=arm=='anchor')
        reloaded.load_state_dict(torch.load(output/(arm+'-final.pt'),map_location='cpu',weights_only=True)['state'])
        reloads.append(infer(reloaded,inputs,groups,features,banks)==clean)
        refused=False
        try:model(features[sources[0]],'earlier',target=labels[next(iter(labels))]['target'])
        except TypeError:refused=True
        arms[arm]=dict(initial_sha256=initialization,final_sha256=state_digest(final),parameters=parameters,
                       metrics=metrics,response_head_gradient=response_gradient,target_kwargs_refused=refused)
        save(output/(arm+'-history.json'),history);save(output/(arm+'-orders.json'),orders);orders_by_arm.append(orders)
    integrity=dict(matched_initialization=len(set(initializations))==1,matched_order=orders_by_arm[0]==orders_by_arm[1],
                   matched_parameters=len(set(counts))==1,anchor_invariant=all(anchor_checks),swaps_exact=all(swap_checks),
                   reload_exact=all(reloads),target_kwargs_refused=all(r['target_kwargs_refused'] for r in arms.values()),
                   frozen_features_unchanged=feature_before=={s:state_digest({'features':f}) for s,f in features.items()},
                   response_gradient_nonzero=arms['feedback']['response_head_gradient']>0,
                   anchor_response_gradient_zero=arms['anchor']['response_head_gradient']==0)
    if not all(integrity.values()):raise ValueError('Capacity integrity failed')
    resolved=arms['feedback']['metrics']['fully_resolved_pairs']
    result=dict(status='complete',epochs=epochs,seed=701,source_count=4,updates=updates,arms=arms,integrity=integrity,
                capacity=dict(fully_resolved_pairs=resolved,required_pairs=4,passed=resolved==4),
                encoder_localizer_calls=0,development_scored=False,confirmation_scored=False,
                scope='fixed TRAIN-only final-epoch memorization; no generalization/advancement')
    artifacts=['training-progress.json']
    for arm in ['anchor','feedback']:
        artifacts.extend([arm+'-final.pt',arm+'-history.json',arm+'-orders.json'])
        artifacts.extend(f'{arm}-epoch-{epoch:03}.json' for epoch in snapshots)
    result['artifact_sha256']={name:hashlib.sha256((output/name).read_bytes()).hexdigest() for name in artifacts}
    save(output/'result.json',result)
    return result
