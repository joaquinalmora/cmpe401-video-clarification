"""Target-free fixed hidden/geometry features and projected-EOT CLIP control."""
import math

import numpy as np
import torch
from torch.nn import functional as F

from .feedback_protocol import relation,valid_window
from .intent_diagnostic_analysis import METHOD_FIELDS
from .intent_span_model import candidate_features

RESPONSES=['earlier','later','overlap']
BANK_FIELDS={'start','end','original_rank','original_score'}


def _validate_item(item):
    if set(item)!=METHOD_FIELDS:
        raise ValueError('Only target-free method fields may enter internal features')
    if item['vid'].rsplit('_',2)[0]!=item['source_video_id']:
        raise ValueError('Source/clip identity differs')
    if item['response'] not in RESPONSES:
        raise ValueError('Categorical earlier/later/overlap response required')
    valid_window(item['shown'],item['duration'])
    candidates=item['candidates']
    if not 1<=len(candidates)<=10:
        raise ValueError('One to ten original candidates required')
    for rank,candidate in enumerate(candidates,1):
        if set(candidate)!={'start','end','score','rank'}:
            raise ValueError('Privileged or unknown candidate method field')
        valid_window([candidate['start'],candidate['end']],item['duration'])
        if candidate['rank']!=rank or not math.isfinite(candidate['score']):
            raise ValueError('Original ranks and finite scores required')
        if rank>1 and candidate['score']>candidates[rank-2]['score']:
            raise ValueError('Original scores must remain descending')
    if item['shown']!=[candidates[0]['start'],candidates[0]['end']]:
        raise ValueError('Shown window must retain original rank one')


def _validate_bank(bank,duration):
    if not bank:
        raise ValueError('Nonempty fixed span bank required')
    for candidate in bank:
        if set(candidate)!=BANK_FIELDS:
            raise ValueError('Privileged or unknown bank field')
        valid_window([candidate['start'],candidate['end']],duration)
        rank=candidate['original_rank'];score=candidate['original_score']
        if rank is None:
            if score is not None:raise ValueError('Grid intervals have no original score')
        elif not 1<=rank<=10 or not math.isfinite(score):
            raise ValueError('Original bank rank/score differs')


def geometry_features(bank,shown,duration):
    """Columns: four endpoints; ten upper-triangle products; three relation bits;
    original score, presence and inverse rank. No constant or fitted scaler.
    """
    if not math.isfinite(duration) or duration<=0:
        raise ValueError('Finite positive clip duration required')
    valid_window(shown,duration);_validate_bank(bank,duration)
    rows=[]
    for candidate in bank:
        x=[candidate['start']/duration,candidate['end']/duration,shown[0]/duration,shown[1]/duration]
        products=[x[i]*x[j] for i in range(4) for j in range(i,4)]
        response=relation([candidate['start'],candidate['end']],shown)
        rank=candidate['original_rank']
        rows.append([*x,*products,*[float(response==r) for r in RESPONSES],
                     candidate['original_score'] if rank is not None else 0.,
                     float(rank is not None),1/rank if rank is not None else 0.])
    return np.asarray(rows,dtype=np.float64)


def select_clip(bank,scores,shown,response):
    """Highest projected-EOT cosine among compatible intervals; lowest bank index
    breaks ties. Empty support returns original rank one with its CLIP score.
    """
    if response not in RESPONSES:
        raise ValueError('Categorical earlier/later/overlap response required')
    if not bank:raise ValueError('Nonempty fixed span bank required')
    duration=max(shown[1],max(c['end'] for c in bank))
    valid_window(shown,duration);_validate_bank(bank,duration)
    scores=np.asarray(scores)
    if scores.shape!=(len(bank),) or not np.isfinite(scores).all():
        raise ValueError('Complete finite CLIP score vector required')
    compatible=[i for i,c in enumerate(bank) if relation([c['start'],c['end']],shown)==response]
    if compatible:
        index=max(compatible,key=lambda i:(float(scores[i]),-i))
    else:
        original=[i for i,c in enumerate(bank) if c['original_rank']==1]
        if len(original)!=1:raise ValueError('Unique original rank one required for empty support')
        index=original[0]
    candidate=bank[index]
    return dict(start=candidate['start'],end=candidate['end'],score=float(scores[index]))


def build_features(item,video,text,projection,hidden_model):
    """Return the fixed bank, C×32 hidden array, C×20 geometry and C cosines.

    The caller supplies frozen raw CLIP tensors, its matching text projection,
    and a fully frozen eval-mode hidden module. No target/split/intent fields
    or source identifiers enter any numeric feature matrix.
    """
    _validate_item(item)
    if video.ndim!=2 or text.ndim!=2 or len(video)==0 or len(text)==0 or video.shape[1]!=text.shape[1]:
        raise ValueError('Nonempty paired video/query feature sequences required')
    projection=torch.as_tensor(projection,dtype=video.dtype,device=video.device)
    dimension=video.shape[1]
    if projection.shape!=(dimension,dimension) or not torch.isfinite(projection).all():
        raise ValueError('Finite matching CLIP text projection required')
    if hidden_model.training or any(p.requires_grad for p in hidden_model.parameters()):
        raise ValueError('Supplied hidden representation must be fully frozen and eval-mode')
    with torch.no_grad():
        bank,matrix=candidate_features(item,video,text)
        hidden=hidden_model(matrix)
        if hidden.shape!=(len(bank),32) or not torch.isfinite(hidden).all():
            raise ValueError('Finite fixed32-dimensional hidden representation required')
        # candidate_features already uses the declared overlap-weighted uniform
        # bins and normalizes this first block; reuse it exactly for the control.
        pooled=matrix[:,:dimension]
        query=F.normalize(text[-1]@projection,dim=0)
        clip_scores=pooled@query
    return dict(bank=bank,hidden=hidden.detach().cpu().numpy().copy(),
                geometry=geometry_features(bank,item['shown'],item['duration']),
                clip_scores=clip_scores.detach().cpu().numpy().copy())
