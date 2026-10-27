"""Prospective intended-occurrence metadata preparation; no model/collection entrypoint."""
import argparse,hashlib,json,math
from pathlib import Path

NAMESPACE='cmpe401-intent-v1'
SPLIT_COUNTS={'train':200,'development':80,'confirmation':120}

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def key(kind,*values):
    return hashlib.sha256(json.dumps([NAMESPACE,kind,*values],sort_keys=True,separators=(',',':')).encode()).hexdigest()

def save(path,value):
    with path.open('x') as out:json.dump(value,out,indent=2,allow_nan=False);out.write('\n')

def windows(values,duration):
    result=set()
    for value in values:
        if len(value)!=2 or not all(math.isfinite(x) for x in value) or not 0<=value[0]<value[1]<=duration:raise ValueError('Invalid annotation interval')
        result.add(tuple(float(x) for x in value))
    return sorted(result)

def plan(annotations,exclusions,output):
    if output.exists():raise ValueError('Preparation already exists; no replacement')
    if annotations.name!='highlight_train_release.jsonl':raise ValueError('Only named upstream TRAIN annotations permitted')
    excluded=json.loads(exclusions.read_text())
    if excluded['scope']!='all_prior_planned_source_groups':raise ValueError('Prior planned source exclusions required')
    for path,h in excluded['input_sha256'].items():
        if digest(path)!=h:raise ValueError('Exposure exclusion input changed')
    groups={};seen=set()
    for line in annotations.read_text().splitlines():
        row=json.loads(line);qid=row['qid']
        if qid in seen:raise ValueError('Duplicate annotation query')
        seen.add(qid);source=row['vid'].rsplit('_',2)[0]
        if source in excluded['source_ids']:continue
        if not math.isfinite(row['duration']) or not 0<row['duration']<=150:continue
        refs=windows(row['relevant_windows'],row['duration']);pairs=[(a,b) for i,a in enumerate(refs) for b in refs[i+1:] if b[0]-a[1]>=2.]
        groups.setdefault(source,[]).append(dict(row,canonical_references=refs,separated_pairs=pairs))
    if len(groups)<400:raise ValueError('Fewer than400 unexposed source groups; do not enlarge/replace pool')
    pool=sorted(groups,key=lambda source:(key('source-pool',source),source))[:400];rows=[]
    for i,source in enumerate(pool):
        split='train' if i<200 else 'development' if i<280 else 'confirmation'
        candidates=[r for r in groups[source] if r['separated_pairs']]
        record=dict(source_video_id=source,split=split,query_count=len(groups[source]),eligible_query_count=len(candidates))
        if not candidates:record['status']='no_separated_pair'
        else:
            chosen=min(candidates,key=lambda r:(key('query',source,r['vid'],r['qid']),r['vid'],r['qid']))
            pair=min(chosen['separated_pairs'],key=lambda pair:(key('pair',source,chosen['vid'],chosen['qid'],pair),pair))
            record.update(status='metadata_eligible',qid=chosen['qid'],vid=chosen['vid'],query=chosen['query'],duration=chosen['duration'],all_references=chosen['canonical_references'],intended_pair=pair)
        rows.append(record)
    value=dict(schema_version=1,scope='video-intent-metadata-only',status='prepared_not_collected',namespace=NAMESPACE,annotation_path=str(annotations.resolve()),annotation_sha256=digest(annotations),exclusions_path=str(exclusions.resolve()),exclusions_sha256=digest(exclusions),preparation_source_sha256=digest(Path(__file__)),candidate_source_count=400,split_counts=SPLIT_COUNTS,rows=rows,source_pool_precedes_eligibility=True,query_selection='fixed hash among annotation-eligible queries; pair fixed before predictions',predictions_read=False,scientific_fitting_started=False,activation_required=True,confirmation_outcomes_closed=True,no_replacement=True,claim='annotation-enriched conditional simulated-intent mechanism; not natural-query prevalence or human utility',exposure_exclusions_independently_verified=False)
    output.mkdir(parents=True);save(output/'manifest.json',value)

def relation(target,shown):
    return 'earlier' if target[1]<=shown[0] else 'later' if target[0]>=shown[1] else 'overlap'

def episodes(prepared,predictions,output):
    if output.exists():raise ValueError('Episode preparation exists')
    m=json.loads((prepared/'manifest.json').read_text())
    if m['scope']!='video-intent-metadata-only' or m['preparation_source_sha256']!=digest(Path(__file__)):raise ValueError('Wrong or changed metadata preparation')
    if digest(m['annotation_path'])!=m['annotation_sha256'] or digest(m['exclusions_path'])!=m['exclusions_sha256']:raise ValueError('Frozen annotation/exposure inputs changed')
    planned={r['source_video_id']:r for r in m['rows']};observed={}
    for prediction in json.loads(predictions.read_text()):
        if set(prediction)!={'source_video_id','vid','qid','candidates'}:raise ValueError('Prediction input must not carry target, pair, index or other privileged fields')
        source=prediction['source_video_id']
        if source in observed or source not in planned:raise ValueError('Duplicate or unplanned prediction source')
        row=planned[source]
        if row['split']=='confirmation':raise ValueError('Confirmation outcomes remain closed')
        if row['status']!='metadata_eligible':raise ValueError('No precommitted target pair for prediction source')
        if prediction['vid']!=row['vid'] or prediction['qid']!=row['qid']:raise ValueError('Prediction clip/query differs from frozen selected row')
        candidates=prediction['candidates']
        if len(candidates)!=10 or [c['rank'] for c in candidates]!=list(range(1,11)):raise ValueError('Expected original ten ranked proposals')
        for candidate in candidates:
            if set(candidate)!={'start','end','score','rank'} or not math.isfinite(candidate['score']):raise ValueError('Invalid or target-bearing candidate')
            windows([[candidate['start'],candidate['end']]],row['duration'])
        observed[source]=prediction
    method_inputs={};labels={};screen_rows=[];counts=dict(candidate_sources=400,eligible_sources=0,answers_coincide=0,missing_predictions=0,no_separated_pair=0,confirmation_not_inspected=0)
    for source,row in planned.items():
        screening=dict(source_video_id=source,split=row['split'])
        if row['split']=='confirmation':reason='confirmation_not_inspected'
        elif row['status']!='metadata_eligible':reason='no_separated_pair'
        elif source not in observed:reason='missing_predictions'
        else:
            candidates=observed[source]['candidates'];shown=[candidates[0]['start'],candidates[0]['end']];answers=[relation(target,shown) for target in row['intended_pair']]
            if answers[0]==answers[1]:reason='answers_coincide'
            else:
                reason='eligible_sources'
                for target,answer in zip(row['intended_pair'],answers,strict=True):
                    episode=key('episode',source,row['vid'],row['qid'],target)
                    method_inputs[episode]=dict(source_video_id=source,vid=row['vid'],qid=row['qid'],query=row['query'],duration=row['duration'],shown=shown,candidates=candidates,response=answer)
                    labels[episode]=dict(source_video_id=source,split=row['split'],target=target)
        counts[reason]+=1;screening['reason']=reason;screen_rows.append(screening)
    value=dict(schema_version=1,scope='video-intent-episodes-only',status='prepared_not_fitted',manifest_sha256=digest(prepared/'manifest.json'),predictions_sha256=digest(predictions),method_inputs=method_inputs,labels=labels,screening=counts,screening_rows=screen_rows,confirmation_outcomes_closed=True,activation_required=True,no_replacement=True,scientific_fitting_started=False,warning='Labels and manifest are privileged supervision; method callers may consume only method_inputs values. Episode IDs are bookkeeping, not model features.')
    output.mkdir(parents=True);save(output/'episodes.json',value)

def iou(prediction,target):
    overlap=max(0.,min(prediction[1],target[1])-max(prediction[0],target[0]))
    return overlap/(prediction[1]-prediction[0]+target[1]-target[0]-overlap)

def audit_eligibility(episodes_path,controls_path,output):
    if output.exists():raise ValueError('Feasibility audit exists')
    e=json.loads(episodes_path.read_text());controls=json.loads(controls_path.read_text());names=['original','same_feedback_filter','frozen_crop']
    if e['scope']!='video-intent-episodes-only' or not e['confirmation_outcomes_closed']:raise ValueError('Wrong or open episode scope')
    if set(controls)!=set(names):raise ValueError('All three cheap controls required')
    labels=e['labels'];inputs=e['method_inputs'];sources={};counts={'train':0,'development':0};directions={name:0 for name in ['earlier','later','overlap']}
    if set(labels)!=set(inputs):raise ValueError('Episode/target membership differs')
    for episode,label in labels.items():
        if label['split'] not in counts:raise ValueError('Confirmation labels/outcomes remain closed')
        source=label['source_video_id'];sources.setdefault(source,[]).append(episode)
        if label['split']=='development':directions[inputs[episode]['response']]+=1
    for source,ids in sources.items():
        if len(ids)!=2 or len({labels[i]['split'] for i in ids})!=1:raise ValueError('Both intent episodes must stay source-paired')
        counts[labels[ids[0]]['split']]+=1
    per_method={};per_episode={}
    for name in names:
        if set(controls[name])!=set(labels):raise ValueError('Control must preserve every eligible episode')
        metrics={}
        for episode,label in labels.items():
            prediction=controls[name][episode]
            if set(prediction)!={'start','end','score'} or not math.isfinite(prediction['score']):raise ValueError('Control interval/score evidence required')
            window=[prediction['start'],prediction['end']];windows([window],inputs[episode]['duration']);score=iou(window,label['target']);metrics[episode]=dict(iou=score,hit=score>=.5)
        per_episode[name]=metrics;per_source={}
        for source,ids in sources.items():
            if labels[ids[0]]['split']=='development':per_source[source]=dict(success=sum(metrics[i]['hit'] for i in ids)/2,mean_iou=sum(metrics[i]['iou'] for i in ids)/2)
        per_method[name]=dict(source_results=per_source,success=sum(v['success'] for v in per_source.values())/len(per_source) if per_source else None,mean_iou=sum(v['mean_iou'] for v in per_source.values())/len(per_source) if per_source else None)
    strongest=max(names,key=lambda name:(per_method[name]['success'],per_method[name]['mean_iou'],-names.index(name))) if counts['development'] else None
    rate=per_method[strongest]['success'] if strongest else None;errors=sum(v['success']<1 for v in per_method[strongest]['source_results'].values()) if strongest else 0
    floors=counts['train']>=80 and counts['development']>=30 and all(directions.values()) and errors>=10
    ceiling=rate==1.;status='cheap_control_ceiling' if ceiling else 'support_passed_pending_resource_and_protocol_review' if floors else 'insufficient_support'
    value=dict(schema_version=1,status=status,ready_for_fitting_protocol=bool(floors and not ceiling),fitting_activated=False,counts=counts,development_response_counts=directions,development_sources_with_strongest_control_error=errors,strongest_control=strongest,strongest_control_rate=rate,relative_error_target=rate+.2*(1-rate) if rate is not None and not ceiling else None,control_results=per_method,controls=controls,per_episode_metrics=per_episode,screening=e['screening'],episodes_sha256=digest(episodes_path),controls_sha256=digest(controls_path),source_sha256=digest(Path(__file__)),confirmation_outcomes_closed=True,limits=['Conditional annotation-enriched cohort; not natural-query prevalence','Support floors do not establish statistical power','Control execution/information parity and exclusion completeness need independent verification','No model/cache/resource timing or training activated by this audit'])
    output.mkdir(parents=True);save(output/'feasibility.json',value)

def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('plan');p.add_argument('--annotations',type=Path,required=True);p.add_argument('--exclusions',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p=sub.add_parser('episodes');p.add_argument('--prepared',type=Path,required=True);p.add_argument('--predictions',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p=sub.add_parser('audit');p.add_argument('--episodes',type=Path,required=True);p.add_argument('--controls',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.command=='plan':plan(args.annotations,args.exclusions,args.output)
    elif args.command=='episodes':episodes(args.prepared,args.predictions,args.output)
    else:audit_eligibility(args.episodes,args.controls,args.output)

if __name__=='__main__':main()
