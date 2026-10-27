"""Aggregate-only cached report; never reads annotation inputs or runs inference.

This checks recorded artifact seals and closed ledger arithmetic, not scientific
recomputation or an independent live-process audit. Use the batch verifier for
that separate proof. No per-episode or source-identifying data is exported.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
POLICIES=['original','filter','recover_if_empty','always_search']


def permitted(path):
    path=Path(path)
    if 'Confidential' in path.parts:raise ValueError('Confidential paths forbidden')
    resolved=path.resolve()
    if 'Confidential' in resolved.parts or not resolved.is_relative_to(ROOT/'outputs'):raise ValueError('Paths must remain under implementation outputs')
    return resolved


def digest(path):
    return hashlib.sha256(permitted(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(permitted(path).read_text())


def report(prepared,output):
    prepared=permitted(prepared);output=permitted(output)
    if output.exists():raise FileExistsError('Fresh report directory required')
    ending=read(prepared/'ending.json');state=read(prepared/'ledger/state.json')
    if state['active_stage'] is not None or state['status'] not in ['idle','failed']:raise ValueError('Only closed family endings can be reported')
    if ending['ledger_sha256']!=digest(prepared/'ledger/state.json') or state['plan_sha256']!=digest(prepared/'ledger/plan.json') or ending['charged_seconds']!=state['heavy_process_wall_seconds_used'] or abs(sum(r['wall_seconds'] for r in state['stage_receipts'])-ending['charged_seconds'])>1e-6:raise ValueError('Recorded closed resource arithmetic/hash differs')
    complete=ending['status']=='complete' and ending['quality_scored'] and state['status']=='idle'
    summary=dict(scope='studio-routing-cached-report-v1',run_outcome=ending['status'],quality_published=complete,sources=ending['source_count'],episodes=ending['episode_count'],
        resources={key:ending[key] for key in ['actual_initial_calls','actual_crop_calls','real_model_calls','recorded_real_model_calls','failed_prediction_attempts_unknown_head_calls','charged_seconds','execution_controller_seconds']},
        closure=dict(recorded_ledger_status=state['status'],recorded_active_stage=state['active_stage'],independent_process_audit=False),
        limitations=['Reused-TRAIN engineering benchmark; no held-out, human-benefit or SOTA claim.',
            'Logical per-episode requests differ from actual shared calls; independent policy latency was not measured.',
            'Affected live clips use changed CFR30 trim/last-frame padding preprocessing; original media is preserved. Synthetic fixtures do not establish live preprocessing results.',
            'Tail intersections are descriptive only, retain all140 episodes, and do not imply new visual evidence.',
            'This report checks cached seals and ledger arithmetic; it does not reopen labels, recompute quality, inspect live processes or replace closed-batch verification.'])
    evidence={'ending.json':digest(prepared/'ending.json'),'ledger/state.json':digest(prepared/'ledger/state.json'),'ledger/plan.json':digest(prepared/'ledger/plan.json')}
    if complete:
        if summary['sources']!=70 or summary['episodes']!=140 or ending['charged_seconds']>7200:raise ValueError('Fixed70/140 and7200 cap required for completed publication')
        if digest(prepared/'scoring/result.json')!=ending['score_sha256']:raise ValueError('Sealed score differs')
        final=read(prepared/'scoring/result.json');score=final['score']
        for filename,key in [('records.json','records_sha256'),('episode-policy.csv','csv_sha256'),('prediction-lock.json','prediction_lock_sha256'),('tail-diagnostics.json','tail_diagnostics_sha256')]:
            if digest(prepared/'scoring'/filename)!=final[key]:raise ValueError('Sealed scoring artifact differs: '+filename)
        if final['status']!='complete' or score['source_count']!=70 or score['episode_count']!=140 or set(score['policies'])!=set(POLICIES):raise ValueError('Complete four-policy70/140 scoring required')
        summary.update(policies=score['policies'],candidate_coverage=score['coverage'],tail_diagnostics=read(prepared/'scoring/tail-diagnostics.json'))
        resources=[];controls=[]
        for directory,lockname in [('initials','initial-lock.json'),('crops','crop-lock.json')]:
            lock=read(prepared/lockname);sealed=lock['artifacts_sha256']
            for folder in sorted((prepared/directory).iterdir()):
                if not folder.is_dir():continue
                for filename in ['result.json','control.json']:
                    path=permitted(folder/filename)
                    if str(path) not in sealed or digest(path)!=sealed[str(path)]:raise ValueError('Sealed prediction/resource artifact differs')
                result=read(folder/'result.json');control=read(folder/'control.json')
                if result['status']!='complete' or control['status']!='complete' or not control['cleanup']['clean'] or control['cleanup']['remaining_pids']:raise ValueError('Prediction stage did not close cleanly')
                resources.append(result['resources']);controls.append(control)
        if len(resources)!=ending['actual_initial_calls']+ending['actual_crop_calls']:raise ValueError('Actual shared-call count differs')
        summary['resources'].update(synthetic_prediction_requests=sum(r['synthetic_fixture'] for r in resources),cache_hits=sum(r['cache_hit'] for r in resources if not r['synthetic_fixture']),cache_misses=sum(not r['cache_hit'] for r in resources if not r['synthetic_fixture']),
            peak_prediction_tree_rss_bytes=max(c['peak_tree_rss_bytes'] for c in controls),prediction_stage_wall_seconds=sum(c['wall_seconds'] for c in controls),
            prediction_cleanup_clean=True,cache_count_scope='Recorded prediction requests; synthetic fixtures have no feature cache',
            video_encoding_requests=sum(r['video_encoding_requests'] for r in resources),text_encoding_requests=sum(r['text_encoding_requests'] for r in resources),localizer_calls=sum(r['localizer_calls'] for r in resources))
        evidence['scoring/result.json']=ending['score_sha256'];evidence['scoring/tail-diagnostics.json']=final['tail_diagnostics_sha256']
    else:
        summary['quality_nonpublication']='Incomplete family: provisional scoring artifacts are deliberately unopened and no quality metrics are published.'
    summary['artifact_sha256']=evidence
    output.mkdir(parents=True,exist_ok=False)
    (output/'summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
    lines=['# Studio routing cached report','',f"Run outcome: {summary['run_outcome']}. Sources: {summary['sources']}; intents: {summary['episodes']}.",'']
    if complete:
        fields=['policy',*score['policies']['original'].keys()]
        with (output/'policies.csv').open('x',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
            for policy in POLICIES:writer.writerow(dict(policy=policy,**score['policies'][policy]))
        lines+=['| Policy | Hits /140 | Mean IoU | Both-intent pairs /70 | Harms vs filter | Rescues vs filter | Logical calls |','|---|---:|---:|---:|---:|---:|---:|']
        for policy in POLICIES:
            p=score['policies'][policy];lines.append(f"| {policy} | {p['hits']} | {p['mean_iou']:.6f} | {p['complete_pairs']} | {p['harms_vs_filter']} | {p['rescues_vs_filter']} | {p['logical_retrieval_calls']} |")
        lines+=['','Failure, unresolved, fallback, compatible-but-wrong and candidate-coverage counts are retained in summary.json and policies.csv.','']
    else:lines += [summary['quality_nonpublication'],'']
    r=summary['resources'];lines += [f"Actual shared requests: {r['actual_initial_calls']} initial + {r['actual_crop_calls']} crop. Charged seconds: {r['charged_seconds']:.6f} /7200.",'']
    lines += ['- '+note for note in summary['limitations']]
    (output/'report.md').write_text('\n'.join(lines)+'\n')
    return dict(status='reported',quality_published=complete,output=str(output))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--prepared',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();print(json.dumps(report(args.prepared,args.output)))
