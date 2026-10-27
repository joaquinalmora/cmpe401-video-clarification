"""Aggregate validated v3 exports without saving individual responses."""
import hashlib
import json
from pathlib import Path
from .human_study import validate_export
from .metrics import temporal_iou

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def analyze(answers, payload, manifest, collection, provenance, synthetic=False):
    export_fields={'schema_version','run_id','revision','label_source','total_cases','completed_count','timing_definition','records'}
    record_fields={'case_id','role','action','started_at','completed_at','active_ms','resume_count','choice','clarity','status'}
    if set(answers)-export_fields or any(set(r)-record_fields for r in answers['records']):
        raise ValueError('Unsupported export fields; preserve original for review')
    validation=validate_export(answers,payload,allow_qa=synthetic)
    if synthetic and answers['label_source']!='qa_synthetic':
        raise ValueError('Fixture mode requires qa_synthetic export')
    if manifest['run_id']!=payload['run_id']:
        raise ValueError('Manifest run mismatch')
    rows={r['case_id']:r for r in collection['rows']}
    planned={r['case_id']:r for r in manifest['cases']}
    for case in payload['cases']:
        row=rows[case['case_id']]
        if any(row[k]!=case[k] for k in ['role','action']):
            raise ValueError('Collection assignment mismatch')
        if any(row[k]!=planned[case['case_id']][k] for k in ['role','condition']):
            raise ValueError('Manifest assignment mismatch')
        source=planned[case['case_id']]
        if any(row[k]!=source[k] for k in ['qid','vid','source_video_id','query','duration']):
            raise ValueError('Collection source identity mismatch')
        if row['references']!=source['relevant_windows']:
            raise ValueError('Original annotations changed')
        if any(row[k]!=case[k] for k in ['query','duration']):
            raise ValueError('Payload query identity mismatch')
        offered=row['choices'] if row['action']=='ask' else row['choices'][:1]
        if [[c[k] for k in ['id','start','end']] for c in offered]!=[[c[k] for k in ['id','start','end']] for c in case['choices']]:
            raise ValueError('Offered choices mismatch')
    conditions={}
    for case in payload['cases']:
        if case['role']!='study':continue
        arm=rows[case['case_id']]['condition']
        if arm not in conditions:
            conditions[arm]=dict(planned_available=0,completed=0,accepted=0,none=0,unsure=0,clarity=dict(clear=0,unclear=0,unsure=0),questions_shown_completed=0,active_ms_total=0,active_ms_min=None,active_ms_max=None,partial_records=0,partial_questions_shown=0,partial_active_ms=0,missing_records=0)
        conditions[arm]['planned_available']+=1
    accepted={arm:[] for arm in conditions};tops={arm:[] for arm in conditions}
    recorded={r['case_id'] for r in answers['records']}
    for case in payload['cases']:
        if case['role']=='study' and case['case_id'] not in recorded:conditions[rows[case['case_id']]['condition']]['missing_records']+=1
    for record in answers['records']:
        if record['role']!='study':continue
        row=rows[record['case_id']];arm=row['condition'];stats=conditions[arm]
        if record['status']!='completed':
            stats['partial_records']+=1;stats['partial_questions_shown']+=record['action']=='ask';stats['partial_active_ms']+=record['active_ms'];continue
        stats['completed']+=1;stats['clarity'][record['clarity']]+=1
        stats['questions_shown_completed']+=record['action']=='ask'
        elapsed=record['active_ms'];stats['active_ms_total']+=elapsed
        stats['active_ms_min']=elapsed if stats['active_ms_min'] is None else min(stats['active_ms_min'],elapsed)
        stats['active_ms_max']=elapsed if stats['active_ms_max'] is None else max(stats['active_ms_max'],elapsed)
        top=row['candidates'][0];tops[arm].append(max(temporal_iou([top['start'],top['end']],ref) for ref in row['references']))
        choice=record['choice']
        if choice in ['neither','unsure']:stats['none' if choice=='neither' else 'unsure']+=1
        else:
            stats['accepted']+=1;c=next(c for c in row['choices'] if c['id']==choice)
            accepted[arm].append(max(temporal_iou([c['start'],c['end']],ref) for ref in row['references']))
    for arm,stats in conditions.items():
        stats['accepted_candidate_iou_mean']=sum(accepted[arm])/len(accepted[arm]) if accepted[arm] else None
        stats['accepted_candidate_iou_ge_0_5']=sum(x>=.5 for x in accepted[arm])
        stats['original_top_iou_mean']=sum(tops[arm])/len(tops[arm]) if tops[arm] else None
    return dict(schema_version=1,mode='qa_synthetic' if synthetic else 'human_manual_review',provenance=provenance,counts=dict(completed_practice=validation['completed_practice'],completed_study=validation['completed_study'],qa_records=len(answers['records']) if synthetic else 0,partial_records=validation['partial_records'],missing_records=len(payload['cases'])-len(answers['records']),collection_failures=len(collection['failures']),collection_unattempted=len(collection['unattempted'])),conditions=conditions,human_benefit_claim=False,interpretation='Descriptive between-query feasibility only; accepted IoU is secondary. None/unsure have no substituted IoU. Active-page time includes buffering, measures visible elapsed time rather than attention, and may include the reported historical media interruption. No participant population inference.')
