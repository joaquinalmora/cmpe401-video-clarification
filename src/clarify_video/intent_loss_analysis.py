"""Post-hoc TRAIN score-distribution diagnostics; no learning or model imports."""
import math
from .metrics import temporal_iou


def analyze(logits,bank,target):
    if len(logits)!=len(bank) or not logits or not all(math.isfinite(x) for x in logits):
        raise ValueError('Complete finite candidate score vector required')
    positive=[i for i,c in enumerate(bank) if temporal_iou([c['start'],c['end']],target)>=.5]
    if not positive:raise ValueError('Fixed TRAIN diagnostic requires bank positives')
    positive_set=set(positive)
    negative=[i for i in range(len(bank)) if i not in positive_set]
    maximum=max(logits);weights=[math.exp(x-maximum) for x in logits];total=math.fsum(weights)
    log_z=maximum+math.log(total)
    ce=math.fsum(log_z-logits[i] for i in positive)/len(positive)
    selected=max(range(len(logits)),key=lambda i:(logits[i],-i))
    best_positive=max(logits[i] for i in positive)
    best_negative=max(logits[i] for i in negative) if negative else None
    exact=[i for i,c in enumerate(bank) if [c['start'],c['end']]==target]
    ranking=sorted(range(len(logits)),key=lambda i:(-logits[i],i))
    return dict(candidate_count=len(bank),positive_count=len(positive),target_entropy=math.log(len(positive)),
                cross_entropy=ce,cross_entropy_excess=ce-math.log(len(positive)),
                positive_probability=math.fsum(weights[i] for i in positive)/total,
                best_positive_minus_negative_margin=best_positive-best_negative if negative else None,
                exact_target_rank=ranking.index(exact[0])+1 if exact else None,
                selected_index=selected,selected_hit=selected in positive,
                selected_interval=[bank[selected]['start'],bank[selected]['end']],
                selected_duration=bank[selected]['end']-bank[selected]['start'])
