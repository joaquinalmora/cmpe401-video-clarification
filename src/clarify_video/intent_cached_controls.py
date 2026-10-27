"""Pure cached-control extraction; AST-equivalent to the frozen feature module.

Only cached scores are selected here. No feature pooling, projection, encoder or
fitting framework is imported. The original source remains unchanged.
"""
import math
import numpy as np
from .feedback_protocol import relation,valid_window

RESPONSES=['earlier','later','overlap']

BANK_FIELDS={'start','end','original_rank','original_score'}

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
