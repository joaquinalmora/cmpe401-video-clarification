"""Exact descriptive scoring of already locked question-value decisions.

No planning, fitted models, calibration or selection occurs in this module.
"""
import csv
import itertools
import math
from .feedback_protocol import relation, valid_window
from .metrics import temporal_iou

RHOS=(0.,.5,1.)
UNSURES=(0.,.25,1.)
COSTS=(0.,.05,.2)
POLICIES=('temporal','never','always','identity_diagnostic')
REPLIES=('earlier','later','overlap','unsure')
TOL=1e-12
ASSUMED=list(itertools.product(RHOS,UNSURES,COSTS))
ACTUAL=list(itertools.product(RHOS,UNSURES))
ROW_FIELDS=['cell','source_index','episode','policy','assumed_rho','assumed_unsure','cost','actual_rho','actual_unsure',
            'ask','covered','original_rank_one_hit','never_success','expected_success','expected_refusal',
            'expected_question_cost','expected_net_utility','actual_incremental_utility','predicted_incremental_utility',
            'asking_when_actual_increment_negative','unsupported_categorical_reply_probability','zero_evidence_refusal',
            'uncovered_compatible_reply_miss_probability']
AGG_FIELDS=['cell','policy','assumed_rho','assumed_unsure','cost','actual_rho','actual_unsure','sources','episodes',
            'source_ask_count','source_ask_rate','expected_success','expected_refusal','expected_question_cost','expected_net_utility',
            'actual_incremental_utility','predicted_incremental_utility','original_rank_one_success','never_success',
            'negative_mean_increment_asking_sources','negative_mean_increment_asking_source_rate','any_negative_intent_asking_sources','any_negative_intent_asking_source_rate','negative_increment_asking_episodes',
            'negative_increment_asking_episode_rate','covered_episodes','covered_expected_success','covered_expected_net_utility',
            'uncovered_episodes','uncovered_expected_success','uncovered_expected_net_utility','unsupported_categorical_reply_probability',
            'zero_evidence_refusal','uncovered_compatible_reply_miss_probability']


def validate_dataset(bases,index,labels=None):
    if set(index)!={'source_order','sources','episodes'} or len(index['source_order'])!=70 or len(set(index['source_order']))!=70:
        raise ValueError('Fixed70-source membership required')
    if len(bases)!=70 or len(index['sources'])!=70 or len(index['episodes'])!=140:
        raise ValueError('All70 sources and140 paired episodes required')
    seen=[]
    for number,(base,row) in enumerate(zip(bases,index['sources'])):
        if set(base)!={'duration','shown','candidates'} or set(row)!={'source_video_id','vid','qid','query','episode_ids'}:
            raise ValueError('Exact target-free base and separate coordinator fields required')
        if row['source_video_id']!=index['source_order'][number] or row['vid'].rsplit('_',2)[0]!=row['source_video_id'] or not row['query'].strip():
            raise ValueError('Source/clip/query identity differs')
        if len(row['episode_ids'])!=2:raise ValueError('Two fixed intents required')
        duration=base['duration']
        if isinstance(duration,bool) or not isinstance(duration,(int,float)) or not math.isfinite(duration) or not 0<duration<=150:
            raise ValueError('Supported finite duration required')
        valid_window(base['shown'],duration)
        if len(base['candidates'])!=10:raise ValueError('Exactly ten original actions required')
        for candidate in base['candidates']:
            if set(candidate)!={'start','end','weight'}:raise ValueError('No target/ID/unknown fields in planner candidates')
            valid_window([candidate['start'],candidate['end']],duration)
            if isinstance(candidate['weight'],bool) or not math.isfinite(candidate['weight']) or candidate['weight']<0:
                raise ValueError('Finite nonnegative fixed hypothesis weights required')
        total=math.fsum(c['weight'] for c in base['candidates'])
        if not math.isfinite(total) or total<=0 or base['shown']!=[base['candidates'][0]['start'],base['candidates'][0]['end']]:
            raise ValueError('Finite positive original-score sum and unchanged rank-one shown required')
        for episode in row['episode_ids']:
            if episode not in index['episodes'] or index['episodes'][episode]!=dict(source_index=number,intent_index=len(seen)%2):
                raise ValueError('Exact paired episode/source membership required')
            seen.append(episode)
            if labels is not None:
                label=labels[episode]
                if set(label)!={'source_video_id','split','target'} or label['source_video_id']!=row['source_video_id'] or label['split']!='train':
                    raise ValueError('Only exact fitting TRAIN targets permitted')
                valid_window(label['target'],duration)
    if len(set(seen))!=140 or set(seen)!=set(index['episodes']) or labels is not None and set(labels)!=set(seen):
        raise ValueError('All140 fixed intent identities required')


def validate_plans(payload,bases):
    if set(payload)!={'plans','source_count','plan_count'} or payload['source_count']!=70 or payload['plan_count']!=1890 or len(payload['plans'])!=1890:
        raise ValueError('Complete1890 target-free plans required')
    for number,record in enumerate(payload['plans']):
        source_index,grid_index=divmod(number,27)
        if set(record)!={'source_index','assumed_index','decision'} or record['source_index']!=source_index or record['assumed_index']!=grid_index:
            raise ValueError('Original source/grid order changed')
        dec=record['decision']
        if set(dec['reply_decisions'])!=set(REPLIES) or not 0<=dec['no_question_action']<10 or not isinstance(dec['ask'],bool):
            raise ValueError('Invalid locked decision/action coverage')
        for key in ['prior_value','expected_after_question','information_value','net_value','identity_information_value']:
            if not math.isfinite(dec[key]):raise ValueError('Finite locked values required')
        if abs(sum(r['probability'] for r in dec['reply_decisions'].values())-1)>TOL:raise ValueError('Reply probability coverage')
        for reply in dec['reply_decisions'].values():
            if not math.isfinite(reply['probability']) or not 0<=reply['probability']<=1:raise ValueError('Finite reply evidence required')
            if reply['status']=='model_mismatch':
                if reply['probability']!=0 or reply['action'] is not None or reply['posterior'] is not None:raise ValueError('Zero evidence must refuse')
            elif reply['status']=='defined':
                if reply['probability']<=0 or not 0<=reply['action']<10 or len(reply['posterior'])!=10 or any(not math.isfinite(p) or p<0 for p in reply['posterior']) or abs(sum(reply['posterior'])-1)>TOL:
                    raise ValueError('Complete defined posterior/action required')
            else:raise ValueError('Unknown reply status')


def iter_rows(payload,bases,index,labels,check=lambda:None):
    """Enumerate all243x140x4; consume locked actions, never call plan()."""
    validate_dataset(bases,index,labels);validate_plans(payload,bases)
    for assumed_index,(rho,unsure,cost) in enumerate(ASSUMED):
        for actual_index,(actual_rho,actual_unsure) in enumerate(ACTUAL):
            cell=assumed_index*9+actual_index
            for source_index,(base,source) in enumerate(zip(bases,index['sources'])):
                check()
                dec=payload['plans'][source_index*27+assumed_index]['decision']
                windows=[[c['start'],c['end']] for c in base['candidates']]
                geometry_categories={relation(window,base['shown']) for window in windows}
                triggers=dict(temporal=dec['ask'],never=False,always=True,identity_diagnostic=dec['identity_information_value']-cost>TOL)
                for episode in source['episode_ids']:
                    target=labels[episode]['target'];truth=relation(target,base['shown'])
                    hits=[float(temporal_iou(window,target)>=.5) for window in windows]
                    covered=bool(max(hits));never=hits[dec['no_question_action']]
                    after=refusal=unsupported=silent=0.
                    for reply in REPLIES:
                        p=actual_unsure if reply=='unsure' else (1-actual_unsure)*(actual_rho*(truth==reply)+(1-actual_rho)/3)
                        answer=dec['reply_decisions'][reply]
                        unsupported+=p*(reply!='unsure' and reply not in geometry_categories)
                        if answer['status']=='model_mismatch':refusal+=p
                        else:
                            after+=p*hits[answer['action']]
                            silent+=p*(not covered and reply!='unsure' and reply in geometry_categories)
                    increment=after-never-cost
                    for policy,ask in triggers.items():
                        success=after if ask else never
                        yield dict(cell=cell,source_index=source_index,episode=episode,policy=policy,assumed_rho=rho,assumed_unsure=unsure,cost=cost,
                            actual_rho=actual_rho,actual_unsure=actual_unsure,ask=int(ask),covered=int(covered),original_rank_one_hit=hits[0],never_success=never,
                            expected_success=success,expected_refusal=refusal if ask else 0.,expected_question_cost=cost if ask else 0.,
                            expected_net_utility=success-(cost if ask else 0.),actual_incremental_utility=increment if ask else 0.,
                            predicted_incremental_utility=dec['information_value']-cost if ask else 0.,
                            asking_when_actual_increment_negative=int(ask and increment < -TOL),unsupported_categorical_reply_probability=unsupported if ask else 0.,
                            zero_evidence_refusal=refusal if ask else 0.,uncovered_compatible_reply_miss_probability=silent if ask else 0.)


def summarize(rows):
    """Accumulate one fixed cell/policy with source and intent denominators explicit."""
    first=rows[0];asks={r['source_index'] for r in rows if r['ask']};negative={r['source_index'] for r in rows if r['asking_when_actual_increment_negative']}
    negative_mean={source for source in asks if math.fsum(r['actual_incremental_utility'] for r in rows if r['source_index']==source)/2 < -TOL}
    out={k:first[k] for k in ['cell','policy','assumed_rho','assumed_unsure','cost','actual_rho','actual_unsure']}
    out.update(sources=70,episodes=140,source_ask_count=len(asks),source_ask_rate=len(asks)/70,
               negative_mean_increment_asking_sources=len(negative_mean),negative_mean_increment_asking_source_rate=len(negative_mean)/70,
               any_negative_intent_asking_sources=len(negative),any_negative_intent_asking_source_rate=len(negative)/70,
               negative_increment_asking_episodes=sum(r['asking_when_actual_increment_negative'] for r in rows),
               negative_increment_asking_episode_rate=sum(r['asking_when_actual_increment_negative'] for r in rows)/140)
    for key in ['expected_success','expected_refusal','expected_question_cost','expected_net_utility','actual_incremental_utility','predicted_incremental_utility',
                'never_success','unsupported_categorical_reply_probability','zero_evidence_refusal','uncovered_compatible_reply_miss_probability']:
        out[key]=math.fsum(r[key] for r in rows)/140
    out['original_rank_one_success']=math.fsum(r['original_rank_one_hit'] for r in rows)/140
    for name,covered in [('covered',1),('uncovered',0)]:
        group=[r for r in rows if r['covered']==covered];out[name+'_episodes']=len(group)
        out[name+'_expected_success']=math.fsum(r['expected_success'] for r in group)/len(group) if group else None
        out[name+'_expected_net_utility']=math.fsum(r['expected_net_utility'] for r in group)/len(group) if group else None
    return out


def score_to_files(payload,bases,index,labels,row_path,aggregate_path,check=lambda:None):
    aggregates=[];bucket={p:[] for p in POLICIES};last=0;count=0
    with row_path.open('x',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=ROW_FIELDS);writer.writeheader()
        for row in iter_rows(payload,bases,index,labels,check):
            if row['cell']!=last:
                aggregates.extend(summarize(bucket[p]) for p in POLICIES);bucket={p:[] for p in POLICIES};last=row['cell']
            writer.writerow(row);bucket[row['policy']].append(row);count+=1
        aggregates.extend(summarize(bucket[p]) for p in POLICIES)
    if count!=136080 or len(aggregates)!=972:raise ValueError('Full fixed grid coverage required')
    with aggregate_path.open('x',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=AGG_FIELDS);writer.writeheader();writer.writerows(aggregates)
    return dict(status='complete',sources=70,episodes=140,plans=1890,grid_cells=243,episode_policy_rows=count,aggregate_rows=len(aggregates),
                model_calls=0,fits=0,no_favorable_outcome_gate=True,source_ask_denominator=70,intent_utility_denominator=140,
                no_setting_selected=True,development_scored=False,confirmation_scored=False,
                interpretation='Fixed fitting-cohort descriptive assumed-channel audit; not calibrated probabilities, held-out performance or user behavior.')
