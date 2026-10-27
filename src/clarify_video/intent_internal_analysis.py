"""Source-group split and one locked internal-TRAIN comparison; no model imports."""
from collections import Counter
import hashlib
import math

from .feedback_protocol import valid_window
from .intent_diagnostic_analysis import METHOD_FIELDS
from .metrics import temporal_iou

SALT='cmpe401-intent-internal-20261025-v1|'
COMPARATORS=['original','filter','crop','clip','answer_blind','geometry']
METHODS=['primary',*COMPARATORS]


def split_sources(sources,forced):
    if len(sources)!=94 or len(set(sources))!=94 or len(set(forced))!=4 or not set(forced)<=set(sources):
        raise ValueError('Fixed94-source cohort and four representation sources required')
    remaining=[s for s in sources if s not in forced]
    ranked=sorted(remaining,key=lambda s:(hashlib.sha256((SALT+s).encode()).hexdigest(),s))
    hold=set(ranked[:24])
    return dict(salt=SALT,fit=[s for s in sources if s not in hold],holdout=[s for s in sources if s in hold],representation_sources=forced)


def validate_methods(inputs,sources):
    groups={}
    for episode,item in inputs.items():
        if set(item)!=METHOD_FIELDS or item['source_video_id']!=item['vid'].rsplit('_',2)[0]:raise ValueError('Target-free exact source/clip fields required')
        if not item['query'].strip() or not math.isfinite(item['duration']) or not 0<item['duration']<=150:raise ValueError('Supported query/duration required')
        valid_window(item['shown'],item['duration'])
        if item['response'] not in ['earlier','later','overlap'] or len(item['candidates'])!=10:raise ValueError('Frozen ten candidates and categorical answer required')
        for rank,c in enumerate(item['candidates'],1):
            if set(c)!={'start','end','score','rank'} or c['rank']!=rank or not math.isfinite(c['score']) or not 0<=c['score']<=1:raise ValueError('Original finite ranked posterior candidates required')
            valid_window([c['start'],c['end']],item['duration'])
            if rank>1 and c['score']>item['candidates'][rank-2]['score']:raise ValueError('Original ranking changed')
        if item['shown']!=[item['candidates'][0]['start'],item['candidates'][0]['end']]:raise ValueError('Shown interval differs from frozen rank one')
        groups.setdefault(item['source_video_id'],[]).append(episode)
    if set(groups)!=set(sources) or any(len(ids)!=2 for ids in groups.values()):raise ValueError('Complete source-paired membership required')
    for ids in groups.values():
        a,b=(inputs[i] for i in ids)
        if a['response']==b['response'] or any(a[k]!=b[k] for k in METHOD_FIELDS-{'response'}):raise ValueError('Pairs must differ only in response')
    return groups


def evaluate(selected,inputs,labels,groups):
    if set(selected)!=set(inputs) or set(inputs)!=set(labels):raise ValueError('All48 locked predictions and labels required')
    rows={}
    for episode,c in selected.items():
        if set(c)!={'start','end','score'} or not math.isfinite(c['score']):raise ValueError('Finite target-free interval prediction required')
        valid_window([c['start'],c['end']],inputs[episode]['duration'])
        value=temporal_iou([c['start'],c['end']],labels[episode]['target']);rows[episode]=dict(iou=value,hit=value>=.5)
    sources={s:dict(hits=sum(rows[i]['hit'] for i in ids),mean_iou=sum(rows[i]['iou'] for i in ids)/2) for s,ids in groups.items()}
    return dict(hits=sum(r['hit'] for r in rows.values()),mean_iou=sum(r['iou'] for r in rows.values())/len(rows),
                complete_pairs=sum(r['hits']==2 for r in sources.values()),source_results=sources,per_episode=rows)


def score_locked(payload,inputs,labels,fit_categories):
    groups=validate_methods(inputs,payload['holdout_sources'])
    if len(groups)!=24 or len(inputs)!=48:raise ValueError('Fixed24-source48-episode assessment required')
    categories=dict(Counter(v['response'] for v in inputs.values()));results={};signatures={}
    import numpy as np
    draws=np.random.default_rng(811).integers(0,24,size=(10000,24))
    source_order=payload['holdout_sources']
    for precision in ['float64','float32']:
        pred=payload['predictions'][precision]
        if set(pred)!=set(METHODS):raise ValueError('All fixed learned and cheap controls required')
        metrics={method:evaluate(pred[method],inputs,labels,groups) for method in METHODS}
        swapped=evaluate(payload['swapped'][precision],inputs,labels,groups)
        best=max(COMPARATORS,key=lambda name:(metrics[name]['hits'],metrics[name]['mean_iou'],-COMPARATORS.index(name)))
        b=metrics[best];p=metrics['primary'];required=b['hits']+(48-b['hits']+4)//5
        error_sources=sum(r['hits']<2 for r in b['source_results'].values())
        conditions=dict(all_categories=set(categories)==set(fit_categories)=={'earlier','later','overlap'} and all(v>0 for v in [*categories.values(),*fit_categories.values()]),
                        remaining_headroom=error_sources>=10,remaining_error_reduction=p['hits']>=required,
                        no_mean_iou_decline=p['mean_iou']>=b['mean_iou'],answer_swap_advantage=p['hits']-swapped['hits']>=3)
        differences=np.array([p['source_results'][s]['hits']/2-b['source_results'][s]['hits']/2 for s in source_order])
        iou_difference=np.array([p['source_results'][s]['mean_iou']-b['source_results'][s]['mean_iou'] for s in source_order])
        bootstrap=dict(seed=811,resamples=10000,scope='descriptive source-paired bootstrap; selected comparator fixed',
                       success_difference_interval=np.quantile(differences[draws].mean(1),[.025,.975]).tolist(),
                       mean_iou_difference_interval=np.quantile(iou_difference[draws].mean(1),[.025,.975]).tolist())
        category_results={r:dict(episodes=sum(v['response']==r for v in inputs.values()),
                                hits=sum(p['per_episode'][i]['hit'] for i,v in inputs.items() if v['response']==r)) for r in categories}
        harm=dict(original_correct_harmed=sum(metrics['original']['per_episode'][i]['hit'] and not p['per_episode'][i]['hit'] for i in inputs),
                  comparator_correct_harmed=sum(b['per_episode'][i]['hit'] and not p['per_episode'][i]['hit'] for i in inputs))
        results[precision]=dict(strongest_comparator=best,required_hits=required,error_sources=error_sources,
                                conditions=conditions,passed=all(conditions.values()),metrics=metrics,
                                swapped=swapped,bootstrap=bootstrap,category_results=category_results,harm=harm)
        signatures[precision]=(best,p['hits'],b['hits'],swapped['hits'],conditions)
    agrees=signatures['float64']==signatures['float32']
    progression='inconclusive_precision_disagreement' if not agrees else 'passed_pending_review' if results['float64']['passed'] else 'stopped'
    return dict(status='complete',sources=24,episodes=48,progression=progression,precision_agreement=agrees,
                precisions=results,fit_response_counts=fit_categories,holdout_response_counts=categories,
                development_scored=False,confirmation_scored=False,
                scope='internal TRAIN holdout; prior aggregate coverage audits used its annotations, not pristine confirmation')
