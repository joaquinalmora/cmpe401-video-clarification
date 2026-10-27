"""Pure studio routing; annotation simulation/scoring have separate interfaces.

This core cannot establish prediction locks, supervise workers or measure shared
execution. The batch controller owns those boundaries and supplies only a reply
and predictions to plan/complete. Nothing here opens experimental data.
"""
import argparse
import json
import math
from pathlib import Path

from . import studio_session as engine
from .feedback_protocol import relation,valid_window
from .metrics import temporal_iou

POLICIES=['original','filter','recover_if_empty','always_search']
IDENTITY_FIELDS={'source_video_id','vid','qid','query','duration'}


def _same(a,b):
    return json.dumps(a,sort_keys=True,separators=(',',':'),allow_nan=False)==json.dumps(b,sort_keys=True,separators=(',',':'),allow_nan=False)


def _identity(identity):
    if set(identity)!=IDENTITY_FIELDS or not isinstance(identity['source_video_id'],str) or identity['vid'].rsplit('_',2)[0]!=identity['source_video_id']:
        raise ValueError('Exact source/clip/query identity required')
    duration=identity['duration']
    if isinstance(duration,bool) or not isinstance(duration,(int,float)) or not math.isfinite(duration) or not 0<duration<=150 or not isinstance(identity['query'],str) or not identity['query'].strip():raise ValueError('Supported finite identity query/duration required')


def _label(identity,label):
    _identity(identity)
    if set(label)!={'source_video_id','split','target'} or label['source_video_id']!=identity['source_video_id'] or label['split']!='train':raise ValueError('Exact matching TRAIN target label required')
    window=label['target']
    if not isinstance(window,list) or len(window)!=2 or any(isinstance(v,bool) or not isinstance(v,(int,float)) for v in window):raise ValueError('Finite target interval required')
    valid_window(window,identity['duration'])


def _match_identity(identity,prediction):
    _identity(identity)
    if prediction['query']!=identity['query'] or prediction['duration']!=identity['duration']:raise ValueError('Prediction query/duration differs from identity')


def simulate_reply(identity,initial_prediction,target_label):
    """Privileged simulator only: derive one reply against the NEW shown result."""
    _label(identity,target_label);trace=engine.start(initial_prediction,'filter');_match_identity(identity,initial_prediction)
    return relation(target_label['target'],trace['state']['shown'])


def plan_episode(initial_prediction,reply):
    """Target-free four-control plan from one initial prediction and one reply."""
    if reply not in ['earlier','later','overlap']:raise ValueError('One categorical reply required; no new unsure simulation')
    traces={}
    for policy in POLICIES:
        trace=engine.start(initial_prediction,'filter' if policy=='original' else policy)
        traces[policy]=engine.finish(trace) if policy=='original' else engine.respond(trace,reply)
    pending=[trace['state']['region'] for trace in traces.values() if trace['state']['status']=='pending_recovery']
    if pending and any(region!=pending[0] for region in pending):raise ValueError('Policies requested unequal crop support')
    return dict(scope='studio-routing-plan-v1',reply=reply,policies=traces)


def _plan(plan):
    if set(plan)!={'scope','reply','policies'} or plan['scope']!='studio-routing-plan-v1' or set(plan['policies'])!=set(POLICIES):raise ValueError('Exact target-free four-policy plan required')
    for trace in plan['policies'].values():engine.replay(trace)
    initial=plan['policies']['original']['events'][0]['payload']['prediction']
    if not _same(plan,plan_episode(initial,plan['reply'])):raise ValueError('Policy plan changed shared prediction/reply or routing')
    return initial


def complete_episode(plan,crop_prediction=None,crop_error_reason=None):
    """Consume the one shared crop, or retain its explicit failed disposition."""
    _plan(plan);pending=[policy for policy,trace in plan['policies'].items() if trace['state']['status']=='pending_recovery']
    if crop_prediction is not None and crop_error_reason is not None:raise ValueError('A crop prediction and crop failure are mutually exclusive')
    if not pending and (crop_prediction is not None or crop_error_reason is not None):raise ValueError('Unrequested crop result or failure')
    if pending and crop_prediction is None and crop_error_reason is None:raise ValueError('Requested crop needs prediction or explicit failure')
    traces={}
    for policy,trace in plan['policies'].items():
        if policy in pending:trace=engine.recover(trace,crop_prediction) if crop_prediction is not None else engine.fail_recovery(trace,crop_error_reason)
        engine.replay(trace);traces[policy]=trace
    return dict(scope='studio-routing-result-v1',reply=plan['reply'],policies=traces)


def _result(result):
    if set(result)!={'scope','reply','policies'} or result['scope']!='studio-routing-result-v1' or set(result['policies'])!=set(POLICIES):raise ValueError('Exact four-policy result required')
    for trace in result['policies'].values():
        if engine.replay(trace)['status'] not in ['complete','unresolved']:raise ValueError('Terminal policy disposition required')
    initial=result['policies']['original']['events'][0]['payload']['prediction'];plan=plan_episode(initial,result['reply'])
    pending=[policy for policy,trace in plan['policies'].items() if trace['state']['status']=='pending_recovery']
    crop=None;error=None
    if pending:
        last=result['policies'][pending[0]]['events'][-1]
        if last['type']=='recovery_prediction':crop=last['payload']['prediction']
        elif last['type']=='recovery_failed':error=last['payload']['reason']
        else:raise ValueError('Pending policy lacks crop outcome')
    if not _same(result,complete_episode(plan,crop,error)):raise ValueError('Policy results did not share the same prediction/reply/crop outcome')
    return initial,crop


def _coverage(candidates,target):
    return any(temporal_iou([c['start'],c['end']],target)>=.5 for c in candidates)


def score(records,labels,source_order,identities,expected_sources=70):
    """Privileged fixed-denominator analysis; no inference or measured latency.

    Every source has exactly two fixed intents. A failed initial produces two
    failed records, each retained at IoU0 with one logical initial request. A
    failed recovery can still fall back to an original; its failure stays marked.
    """
    if type(expected_sources) is not int or expected_sources<=0 or len(source_order)!=expected_sources or len(set(source_order))!=expected_sources:raise ValueError('Exact fixed source cohort required')
    if set(records)!=set(labels) or set(records)!=set(identities) or len(records)!=2*expected_sources:raise ValueError('All fixed two-intent episodes and labels required')
    groups={source:[] for source in source_order};per_episode={};source_initials={};source_dispositions={}
    for episode,identity in identities.items():
        _label(identity,labels[episode]);source=identity['source_video_id']
        if source not in groups:raise ValueError('Foreign source outside fixed cohort')
        groups[source].append(episode);record=records[episode]
        if set(record)!={'disposition','result'} or record['disposition'] not in ['completed','failed_initial']:raise ValueError('Exact completed/failed-initial disposition required')
        disposition=record['disposition']
        if source in source_dispositions and source_dispositions[source]!=disposition:raise ValueError('One shared initial cannot both fail and complete')
        source_dispositions[source]=disposition;target=labels[episode]['target']
        row=dict(source_video_id=source,reply=None,initial_candidate_coverage=False,compatible_original_candidate_coverage=False,crop_candidate_coverage=False,compatible_crop_candidate_coverage=False,compatible_originals_present=False,compatible_but_wrong_original=False,policies={})
        if disposition=='failed_initial':
            if record['result'] is not None:raise ValueError('Failed initial cannot supply policy traces')
            for policy in POLICIES:
                row['policies'][policy]=dict(status='failed_initial',reason='initial_prediction_failed',selected=None,iou=0.,hit=False,logical_retrieval_calls=1,initial_failed=True,recovery_failed=False,unresolved=False,fallback=False,compatible_but_wrong_selected=False)
        else:
            initial,crop=_result(record['result']);_match_identity(identity,initial)
            if source in source_initials and not _same(source_initials[source],initial):raise ValueError('Source intents did not share one initial prediction')
            source_initials[source]=initial;reply=record['result']['reply']
            if reply!=simulate_reply(identity,initial,labels[episode]):raise ValueError('Reply differs from privileged simulation of new shown interval')
            shown=[initial['candidates'][0]['start'],initial['candidates'][0]['end']]
            compatible=[candidate for candidate in initial['candidates'] if relation([candidate['start'],candidate['end']],shown)==reply]
            row.update(reply=reply,initial_candidate_coverage=_coverage(initial['candidates'],target),compatible_original_candidate_coverage=_coverage(compatible,target),crop_candidate_coverage=_coverage(crop['candidates'],target) if crop is not None else False,compatible_crop_candidate_coverage=_coverage([c for c in crop['candidates'] if relation([c['start'],c['end']],shown)==reply],target) if crop is not None else False,compatible_originals_present=bool(compatible))
            for policy,trace in record['result']['policies'].items():
                state=engine.replay(trace);selected=state['selected'];value=temporal_iou([selected['start'],selected['end']],target) if selected is not None else 0.
                failed=any(event['type']=='recovery_failed' for event in trace['events'])
                row['policies'][policy]=dict(status=state['status'],reason=state['reason'],selected=selected,iou=value,hit=value>=.5,logical_retrieval_calls=state['retrieval_calls'],initial_failed=False,recovery_failed=failed,unresolved=state['status']=='unresolved',fallback='fallback' in state['reason'],compatible_but_wrong_selected=policy!='original' and selected is not None and relation([selected['start'],selected['end']],shown)==reply and value<.5)
            row['compatible_but_wrong_original']=bool(compatible) and not row['policies']['filter']['hit']
        per_episode[episode]=row
    if any(len(episodes)!=2 for episodes in groups.values()):raise ValueError('Exactly two unchanged intents per source required')
    for episodes in groups.values():
        a,b=(identities[episode] for episode in episodes)
        if a!=b:raise ValueError('Paired intent identities must match')
    aggregate={};per_source={}
    for source,episodes in groups.items():
        per_source[source]={policy:dict(hits=sum(per_episode[i]['policies'][policy]['hit'] for i in episodes),mean_iou=sum(per_episode[i]['policies'][policy]['iou'] for i in episodes)/2) for policy in POLICIES}
    for policy in POLICIES:
        rows=[row['policies'][policy] for row in per_episode.values()];pairs=[row[policy] for row in per_source.values()]
        harmed=[i for i,row in per_episode.items() if row['policies']['filter']['hit'] and not row['policies'][policy]['hit']]
        rescued=[i for i,row in per_episode.items() if row['policies'][policy]['hit'] and not row['policies']['filter']['hit']]
        aggregate[policy]=dict(episodes=len(rows),sources=len(groups),hits=sum(row['hit'] for row in rows),success_rate=sum(row['hit'] for row in rows)/len(rows),mean_iou=sum(row['iou'] for row in rows)/len(rows),complete_pairs=sum(row['hits']==2 for row in pairs),complete_pair_rate=sum(row['hits']==2 for row in pairs)/len(pairs),logical_retrieval_calls=sum(row['logical_retrieval_calls'] for row in rows),failed_initial_episodes=sum(row['initial_failed'] for row in rows),recovery_failed_episodes=sum(row['recovery_failed'] for row in rows),failure_episodes=sum(row['initial_failed'] or row['recovery_failed'] for row in rows),unresolved_episodes=sum(row['unresolved'] for row in rows),fallback_episodes=sum(row['fallback'] for row in rows),compatible_but_wrong_selected_episodes=sum(row['compatible_but_wrong_selected'] for row in rows),harms_vs_filter=len(harmed),rescues_vs_filter=len(rescued),harmed_sources_vs_filter=len({per_episode[i]['source_video_id'] for i in harmed}),rescued_sources_vs_filter=len({per_episode[i]['source_video_id'] for i in rescued}),lower_pair_hits_sources_vs_filter=sum(row[policy]['hits']<row['filter']['hits'] for row in per_source.values()),higher_pair_hits_sources_vs_filter=sum(row[policy]['hits']>row['filter']['hits'] for row in per_source.values()))
    coverage={key:sum(row[key] for row in per_episode.values()) for key in ['initial_candidate_coverage','compatible_original_candidate_coverage','crop_candidate_coverage','compatible_crop_candidate_coverage','compatible_originals_present','compatible_but_wrong_original']}
    return dict(scope='studio-routing-score-v1',source_count=len(groups),episode_count=len(records),source_order=list(source_order),policies=aggregate,coverage=coverage,per_source=per_source,per_episode=per_episode,shared_execution_measured=False,independent_policy_latency_measured=False,logical_calls_unit='Per-episode requested retrievals, including one initial request for failed initial dispositions; shared execution is measured by the controller.',quality_scope='Reused-TRAIN engineering benchmark; no held-out or human-benefit claim')


def _read(path):
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise ValueError('Duplicate JSON field')
            result[key]=value
        return result
    def nonfinite(value):raise ValueError('Nonfinite JSON value')
    return json.loads(path.read_text(),object_pairs_hook=unique,parse_constant=nonfinite)


def _path(value):
    path=Path(value)
    if 'Confidential' in path.parts:raise ValueError('Confidential lexical path forbidden')
    path=path.resolve();root=Path(__file__).resolve().parents[2]
    if 'Confidential' in path.parts or not path.is_relative_to(root/'outputs'):raise ValueError('CLI artifacts must stay under implementation outputs')
    return path


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=['plan','complete','simulate','score']);parser.add_argument('--input',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();source=_path(args.input);output=_path(args.output)
    if output.exists():raise ValueError('Fresh output required')
    payload=_read(source)
    fields={'plan':{'initial_prediction','reply'},'complete':{'plan','crop_prediction','crop_error_reason'},'simulate':{'identity','initial_prediction','target_label'},'score':{'records','labels','source_order','identities'}}[args.command]
    if set(payload)!=fields:raise ValueError('Exact command input fields required')
    if args.command=='plan':result=plan_episode(**payload)
    elif args.command=='complete':result=complete_episode(**payload)
    elif args.command=='simulate':result=dict(reply=simulate_reply(**payload))
    else:result=score(**payload)
    with output.open('x') as stream:json.dump(result,stream,indent=2,allow_nan=False);stream.write('\n')
    print(json.dumps(dict(status='complete',command=args.command,output=str(output))))


if __name__=='__main__':main()
