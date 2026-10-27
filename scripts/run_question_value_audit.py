"""Fixed70-source TRAIN-only descriptive question-value audit; no model execution."""
import argparse
from datetime import datetime,timedelta,timezone
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import sys
import time

ROOT=Path(__file__).resolve().parents[1];COURSE=ROOT.parent
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from preflight_intent_audit import digest,load_json,write_json
from clarify_video.question_value_audit import ASSUMED,validate_dataset,validate_plans,score_to_files
from clarify_video.intent_internal_analysis import validate_methods
from clarify_video.intent_candidate_audit import validate

SCOPE='question-value-train-audit-v1'
PROTOCOL=ROOT/'docs/question-value-train-audit-20261026.md'
REAL_PARENT=ROOT/'outputs/intent-newton-main-20261026'
REAL_SHA='16048df9992e2ced0b763aa6c4c97b8866b1636d6f25efe27ff500d02ae96e5e'
FIXED=dict(sources=70,episodes=140,plan_count=1890,grid_cells=243,aggregate_rows=972,episode_policy_rows=136080,
           seconds_cap=300,setup_QA_debit_seconds=120,execution_seconds_cap=120,report_reserve_seconds=60,
           planning_seconds_cap=60,scoring_seconds_cap=60,cpu_threads=2,sampled_memory_bytes=3000000000,min_free_disk_bytes=5000000000)
SCENARIOS=(None,'covered_pair','missing_episode','malformed_membership','target_injection','incomplete_plans')


def permitted(path):
    path=Path(path)
    if 'Confidential' in path.parts:raise ValueError('Confidential lexical path forbidden')
    result=path.resolve()
    if 'Confidential' in result.parts or not result.is_relative_to(ROOT/'outputs'):raise ValueError('Implementation outputs only')
    return result


def check_bindings(bindings):
    for path,expected in bindings.items():
        if digest(Path(path))!=expected:raise ValueError('Frozen binding changed: '+path)


def source_bindings():
    paths=[Path(__file__).resolve(),PROTOCOL,ROOT/'tests/e2e_question_value_audit.py',ROOT/'scripts/preflight_intent_audit.py',
           *[ROOT/'src/clarify_video'/(name+'.py') for name in ['__init__','question_value_audit','question_value','feedback_protocol','metrics',
             'intent_internal_analysis','intent_candidate_audit','intent_diagnostic_analysis','scoped_supervision']]]
    return {str(p):digest(p) for p in paths}


def normalize(methods,labels,sources):
    groups=validate_methods(methods,sources);validate(methods,labels,sources)
    if len(sources)!=70 or len(methods)!=140:raise ValueError('Exactly existing70 fit sources/140 intents required')
    bases=[];index=dict(source_order=sources,sources=[],episodes={})
    for number,source in enumerate(sources):
        episodes=groups[source];first=methods[episodes[0]]
        total=math.fsum(c['score'] for c in first['candidates'])
        if not math.isfinite(total) or total<=0:raise ValueError('Finite positive original score sum required')
        bases.append(dict(duration=first['duration'],shown=first['shown'],candidates=[dict(start=c['start'],end=c['end'],weight=c['score']) for c in first['candidates']]))
        index['sources'].append({**{k:first[k] for k in ['source_video_id','vid','qid','query']},'episode_ids':episodes})
        for intent,episode in enumerate(episodes):index['episodes'][episode]=dict(source_index=number,intent_index=intent)
    validate_dataset(bases,index,labels)
    return bases,index


def create(output,bases,index,labels,synthetic,provenance,scenario=None):
    import psutil
    output=permitted(output)
    if output.exists():raise ValueError('Fresh output required; preserve existing evidence')
    validate_dataset(bases,index,labels)
    bindings=source_bindings()
    output.mkdir(parents=True);folder=output/'inputs';folder.mkdir()
    for name,value in [('base-methods.json',bases),('coordinator-index.json',index),('fit-labels.json',labels)]:write_json(folder/name,value)
    if scenario=='missing_episode':
        broken=load_json(folder/'fit-labels.json');broken.pop(next(iter(broken)));(folder/'fit-labels.json').unlink();write_json(folder/'fit-labels.json',broken)
    elif scenario=='malformed_membership':
        broken=load_json(folder/'coordinator-index.json');broken['sources'][0]['episode_ids'][1]=broken['sources'][1]['episode_ids'][0]
        (folder/'coordinator-index.json').unlink();write_json(folder/'coordinator-index.json',broken)
    elif scenario=='target_injection':
        broken=load_json(folder/'base-methods.json');broken[0]['target']=[0,2];(folder/'base-methods.json').unlink();write_json(folder/'base-methods.json',broken)
    inputs={str(folder/name):digest(folder/name) for name in ['base-methods.json','coordinator-index.json','fit-labels.json']}
    m=dict(scope=SCOPE,project_root=str(ROOT),synthetic=synthetic,qa_scenario=scenario,**FIXED,source_order=index['source_order'],
           input_sha256=inputs,source_sha256=bindings,parent_provenance_sha256=provenance,
           supervisor_versions=dict(python=sys.version.split()[0],psutil=psutil.__version__),
           enrichment=dict(frozen_pool=400,train=200,informative=94,fitting=70),fitting_enabled=False)
    write_json(output/'manifest.json',m);write_json(output/'source-freeze.json',dict(manifest_sha256=digest(output/'manifest.json')))
    return dict(status='prepared',scope=SCOPE,synthetic=synthetic,**FIXED)


def fixture(output,scenario=None):
    output=permitted(output)
    if scenario not in SCENARIOS:raise ValueError('Unknown synthetic scenario')
    methods={};labels={};sources=[]
    for number in range(70):
        source=f'synthetic-{number:03}';sources.append(source)
        shown,other=([0.,2.],[8.,10.]) if number%2==0 else ([8.,10.],[0.,2.])
        candidates=[dict(start=w[0],end=w[1],score=.8 if rank<=2 else 0.,rank=rank) for rank,w in enumerate([shown,other]+[shown]*8,1)]
        from clarify_video.feedback_protocol import relation
        for intent,target in enumerate([shown,other if scenario=='covered_pair' else [4.,6.]]):
            episode=source+'-intent-'+str(intent)
            methods[episode]=dict(source_video_id=source,vid=source+'_0_12',qid=number,query='synthetic fixed query',duration=12.,shown=shown,candidates=candidates,response=relation(target,shown))
            labels[episode]=dict(source_video_id=source,split='train',target=target)
    bases,index=normalize(methods,labels,sources)
    return create(output,bases,index,labels,True,{},scenario)


def prepare(output):
    output=permitted(output);parent=permitted(REAL_PARENT)
    if output.exists():raise ValueError('Fresh output required')
    if digest(parent/'manifest.json')!=REAL_SHA or load_json(parent/'source-freeze.json')!={'manifest_sha256':REAL_SHA}:
        raise ValueError('Exact frozen normalized numerical parent required')
    m=load_json(parent/'manifest.json')
    if m['synthetic'] or m['scope']!='video-intent-internal-newton-v1' or len(m['source_order'])!=94 or len(set(m['source_order']))!=94 or m['fit_sources']!=m['split']['fit'] or len(m['fit_sources'])!=70 or m['fit_sources']!=[s for s in m['source_order'] if s in set(m['fit_sources'])]:
        raise ValueError('Exact existing94 cohort/ordered70 fitting subset required')
    paths=[parent/'inputs'/name for name in ['method-inputs.json','fit-supervision.json','split.json']]
    selected={str(path):m['input_sha256'][str(path)] for path in paths};check_bindings(selected)
    methods,labels,split=[load_json(path) for path in paths]
    if split!=m['split']:raise ValueError('Frozen split differs')
    bases,index=normalize(methods,labels,m['fit_sources'])
    provenance=selected|{str(parent/'manifest.json'):REAL_SHA,str(parent/'source-freeze.json'):digest(parent/'source-freeze.json')}
    return create(output,bases,index,labels,False,provenance)


def manifest_at(prepared):
    prepared=permitted(prepared)
    if load_json(prepared/'source-freeze.json')!={'manifest_sha256':digest(prepared/'manifest.json')}:raise ValueError('Manifest freeze changed')
    m=load_json(prepared/'manifest.json')
    if m['scope']!=SCOPE or m['project_root']!=str(ROOT) or any(m[k]!=v for k,v in FIXED.items()) or len(m['source_order'])!=70 or len(set(m['source_order']))!=70:
        raise ValueError('Fixed audit scope/denominators/resource family required')
    if m['qa_scenario'] not in SCENARIOS or m['qa_scenario'] is not None and not m['synthetic']:raise ValueError('Synthetic-only fault scenario')
    if set(m['input_sha256'])!={str(prepared/'inputs'/name) for name in ['base-methods.json','coordinator-index.json','fit-labels.json']}:
        raise ValueError('Exact normalized inputs required')
    check_bindings({**m['source_sha256'],**m['input_sha256'],**m['parent_provenance_sha256']})
    return m


def dataset(prepared,m,labels=False):
    bases=load_json(prepared/'inputs/base-methods.json');index=load_json(prepared/'inputs/coordinator-index.json')
    supervision=load_json(prepared/'inputs/fit-labels.json') if labels else None
    validate_dataset(bases,index,supervision)
    if index['source_order']!=m['source_order']:raise ValueError('Exact original fitting source order differs')
    return bases,index,supervision


def lock_fields(prepared,m):
    payload=load_json(prepared/'planning/plans.json');bases,index,_=dataset(prepared,m)
    validate_plans(payload,bases)
    proof=load_json(prepared/'planning/result.json')
    if proof!=dict(status='complete',labels_refused=True,plans=1890,model_calls=0,fits=0):raise ValueError('Complete target-free planner proof required')
    return dict(scope=SCOPE,plans=1890,sources=70,episodes=140,labels_read_by_planner=False,manifest_sha256=digest(prepared/'manifest.json'),
                plans_sha256=digest(prepared/'planning/plans.json'),planner_result_sha256=digest(prepared/'planning/result.json'),
                source_sha256=m['source_sha256'],input_sha256=m['input_sha256'],source_order=m['source_order'])


def validate_lock(prepared,m):
    locked=load_json(prepared/'plan-lock.json')
    if locked!=lock_fields(prepared,m):raise ValueError('Immutable complete plan lock differs')
    return locked


def worker(output,stop_at):
    output=permitted(output);cfg=load_json(output/'config.json');prepared=permitted(cfg['prepared'])
    check_bindings({str(prepared/'manifest.json'):cfg['manifest_sha256'],str(prepared/'activation-consumed.json'):cfg['activation_sha256']})
    m=load_json(prepared/'manifest.json')
    phase=cfg['phase']
    if phase not in ['planning','scoring']:raise ValueError('Unknown phase')
    labels=prepared/'inputs/fit-labels.json'
    allowed={prepared/'inputs/base-methods.json',prepared/'inputs/coordinator-index.json',prepared/'manifest.json',prepared/'source-freeze.json',prepared/'activation-consumed.json'}
    if phase=='scoring':allowed|={labels,prepared/'plan-lock.json',prepared/'planning/plans.json',prepared/'planning/result.json'}
    denied=('numpy','scipy','torch','sklearn','clip','transformers','tensorflow','jax','ultralytics')
    if any(name in sys.modules for name in denied):raise RuntimeError('No fitting/encoder/numerical libraries in audit worker')
    def boundary(event,args):
        if event in ['socket.connect','socket.bind']:raise PermissionError('No network in audit')
        if event=='import' and args[0].split('.')[0] in denied:raise PermissionError('No fitting/model libraries')
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0]))
            if 'Confidential' in path.parts:raise PermissionError('Confidential forbidden')
            path=path.resolve()
            if 'Confidential' in path.parts:raise PermissionError('Confidential forbidden')
            if path==labels and not labels_available:raise PermissionError('Labels unavailable until immutable plan lock')
            if path.is_relative_to(ROOT/'outputs') and path not in allowed and not path.is_relative_to(output):raise PermissionError('Only locked phase inputs allowed')
            if any(path.is_relative_to(ROOT/name) for name in ['data','.cache','vendor']):raise PermissionError('No media/model/cache')
    labels_available=False
    sys.addaudithook(boundary)
    check_bindings(m['source_sha256'])
    check_bindings({path:sha for path,sha in m['input_sha256'].items() if Path(path)!=labels})
    def check():
        if time.time()>=stop_at:raise TimeoutError('Worker phase cutoff')
    bases,index,_=dataset(prepared,m);check()
    if phase=='planning':
        refused=False
        try:labels.read_bytes()
        except PermissionError:refused=True
        if not refused:raise RuntimeError('Planner unexpectedly opened labels')
        from clarify_video.question_value import plan
        records=[]
        for source_index,base in enumerate(bases):
            for assumed_index,(rho,unsure,cost) in enumerate(ASSUMED):
                check();method=base|dict(informative_weight=rho,unsure_probability=unsure,question_cost=cost)
                records.append(dict(source_index=source_index,assumed_index=assumed_index,decision=plan(method)))
        if m['qa_scenario']=='incomplete_plans':records.pop()
        write_json(output/'plans.json',dict(plans=records,source_count=70,plan_count=len(records)))
        write_json(output/'result.json',dict(status='complete',labels_refused=refused,plans=len(records),model_calls=0,fits=0))
    else:
        before_lock_refused=False
        try:labels.read_bytes()
        except PermissionError:before_lock_refused=True
        if not before_lock_refused:raise RuntimeError('Scorer opened labels before validating plan lock')
        check_bindings({str(prepared/'plan-lock.json'):cfg['plan_lock_sha256']})
        validate_lock(prepared,m)
        labels_available=True
        check_bindings({str(labels):m['input_sha256'][str(labels)]})
        bases,index,supervision=dataset(prepared,m,labels=True)
        payload=load_json(prepared/'planning/plans.json')
        # This worker never imports/calls the planner. It consumes only locked actions.
        result=score_to_files(payload,bases,index,supervision,output/'episode-policy.csv',output/'aggregate-grid.csv',check)
        result['labels_before_lock_refused']=before_lock_refused
        result['episode_policy_sha256']=digest(output/'episode-policy.csv');result['aggregate_grid_sha256']=digest(output/'aggregate-grid.csv')
        write_json(output/'result.json',result)


def durable_json(path,value):
    with path.open('x') as stream:
        json.dump(value,stream,indent=2,allow_nan=False);stream.write('\n');stream.flush();os.fsync(stream.fileno())


def execute(prepared,instruction,hard_stop):
    began=time.monotonic()
    import psutil
    from clarify_video import scoped_supervision as supervisor
    prepared=permitted(prepared);m=manifest_at(prepared)
    if (prepared/'activation-consumed.json').exists():raise ValueError('Consumed activation; no replay')
    now=datetime.now(timezone.utc);cutoff=datetime.fromisoformat(hard_stop)
    if cutoff.tzinfo is None or not now+timedelta(seconds=120)<cutoff<=now+timedelta(minutes=10) or not instruction.strip():raise ValueError('Fresh bounded cutoff and instruction required')
    if shutil.disk_usage(prepared).free<FIXED['min_free_disk_bytes']:raise ValueError('Disk reserve')
    dataset(prepared,m,labels=True)
    if m['supervisor_versions']!=dict(python=sys.version.split()[0],psutil=psutil.__version__):raise ValueError('Supervisor runtime changed')
    supervisor.child_identities(supervisor.identity(psutil.Process()))
    lockpath=COURSE/'outputs/phase2-pilots-20261015/compute.lock';lockpath.parent.mkdir(parents=True,exist_ok=True)
    with lockpath.open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (prepared/'activation-consumed.json').exists():raise ValueError('Consumed activation')
        durable_json(prepared/'activation-consumed.json',dict(scope=SCOPE,manifest_sha256=digest(prepared/'manifest.json'),authorized_at=now.isoformat(),expires_at=cutoff.isoformat(),instruction=instruction))
        ledger=prepared/'ledger';ledger.mkdir()
        write_json(ledger/'plan.json',dict(research_memo=str(PROTOCOL.relative_to(COURSE)),research_memo_sha256=digest(PROTOCOL),session_max_seconds=300,
                   aggregate_heavy_process_wall_seconds=300,sampled_process_tree_memory_bytes=3000000000,cpu_threads=2))
        supervisor.save(ledger/'state.json',dict(status='idle',active_stage=None,plan_sha256=digest(ledger/'plan.json'),heavy_process_wall_seconds_used=120.,stage_receipts=[dict(kind='conservative_setup_QA',wall_seconds=120.)]))
        os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2',PYTHONDONTWRITEBYTECODE='1')
        ending=dict(status='execution_incomplete',synthetic=m['synthetic'],labels_released=False,model_calls=0,fits=0)
        recipe=dict(worker_script=str(Path(__file__).resolve()),qa=m['synthetic'],source_sha256=m['source_sha256'],prepared=str(prepared),manifest_sha256=digest(prepared/'manifest.json'),activation_sha256=digest(prepared/'activation-consumed.json'))
        try:
            for phase in ['planning','scoring']:
                window=min(60.,120-(time.monotonic()-began),cutoff.timestamp()-time.time()-60)
                if phase=='scoring':
                    fields=lock_fields(prepared,m);durable_json(prepared/'plan-lock.json',fields);validate_lock(prepared,m)
                    recipe['plan_lock_sha256']=digest(prepared/'plan-lock.json');ending['labels_released']=True
                receipt=supervisor.run_stage(prepared/phase,dict(recipe,phase=phase),window,ROOT/'.venv/bin/python',COURSE,ledger)
                ending[phase+'_control']=receipt
                if receipt['status']!='complete' or not receipt['cleanup']['clean'] or receipt['cleanup']['forced']:raise RuntimeError(phase+' stage incomplete or forced cleanup')
            validate_lock(prepared,m)
            result=load_json(prepared/'scoring/result.json')
            if result['episode_policy_rows']!=136080 or result['aggregate_rows']!=972:raise ValueError('Complete descriptive grid required')
            check_bindings({**m['source_sha256'],**m['input_sha256'],**m['parent_provenance_sha256']})
            ending.update(status='complete',plan_lock_sha256=digest(prepared/'plan-lock.json'),scoring_sha256=digest(prepared/'scoring/result.json'))
        except Exception as error:ending['error']=dict(type=type(error).__name__,reason=str(error))
        finally:
            state=load_json(ledger/'state.json');worker_charge=state['heavy_process_wall_seconds_used']-120.;elapsed=time.monotonic()-began
            reserve=max(60.,elapsed-worker_charge);state['stage_receipts'].append(dict(kind='controller_verification_reporting',wall_seconds=reserve));state['heavy_process_wall_seconds_used']+=reserve;supervisor.save(ledger/'state.json',state)
        artifacts=[prepared/'activation-consumed.json',ledger/'plan.json']
        artifacts += [prepared/phase/name for phase in ['planning','scoring'] for name in ['config.json','launch.json','owned-processes.json','control.json','result.json','worker.log'] if (prepared/phase/name).exists()]
        ending['phase_artifact_sha256']={str(path):digest(path) for path in artifacts}
        ending.update(charged_seconds=state['heavy_process_wall_seconds_used'],ledger_sha256=digest(ledger/'state.json'),execution_controller_seconds=elapsed)
        if ending['charged_seconds']>300 or elapsed>120 or time.time()>=cutoff.timestamp():ending['status']='execution_incomplete'
        write_json(prepared/'ending.json',ending);return ending


def verify(prepared):
    import csv
    import itertools
    from clarify_video.question_value_audit import iter_rows,summarize,POLICIES,ROW_FIELDS,AGG_FIELDS
    from clarify_video import scoped_supervision as supervisor
    prepared=permitted(prepared);m=manifest_at(prepared);ending=load_json(prepared/'ending.json');state=load_json(prepared/'ledger/state.json')
    check_bindings(ending['phase_artifact_sha256'])
    identities={}
    for phase in ['planning','scoring']:
        control=prepared/phase/'control.json'
        if not control.exists():continue
        receipt=load_json(control)
        if receipt!=ending[phase+'_control']:raise ValueError('Supervision receipt changed')
        if ending['status']=='complete' and (receipt['status']!='complete' or not receipt['cleanup']['clean'] or receipt['cleanup']['forced'] or receipt['peak_tree_rss_bytes']>3000000000 or receipt['limits']['window_seconds']>60):raise ValueError('Complete clean bounded supervision required')
        for item in load_json(prepared/phase/'owned-processes.json'):identities[(item['pid'],item['created'])]=item
        launch=load_json(prepared/phase/'launch.json');item=dict(pid=launch['supervisor_pid'],created=launch['supervisor_create_time'])
        identities[(item['pid'],item['created'])]=item
    if any(supervisor.alive(item) for item in identities.values()):raise ValueError('Owned process has not ended')
    if state['status'] not in (['idle'] if ending['status']=='complete' else ['idle','failed']) or state['active_stage'] is not None or ending['ledger_sha256']!=digest(prepared/'ledger/state.json') or state['heavy_process_wall_seconds_used']!=ending['charged_seconds'] or abs(sum(r['wall_seconds'] for r in state['stage_receipts'])-ending['charged_seconds'])>1e-6 or ending['charged_seconds']>300:
        raise ValueError('Immutable resource ledger differs')
    if ending['status']!='complete':
        if ending['labels_released']:validate_lock(prepared,m)
        return dict(status='execution_incomplete',labels_released=ending['labels_released'])
    validate_lock(prepared,m)
    if ending['plan_lock_sha256']!=digest(prepared/'plan-lock.json') or ending['scoring_sha256']!=digest(prepared/'scoring/result.json'):raise ValueError('Immutable result bindings changed')
    result=load_json(prepared/'scoring/result.json')
    check_bindings({str(prepared/'scoring/episode-policy.csv'):result['episode_policy_sha256'],str(prepared/'scoring/aggregate-grid.csv'):result['aggregate_grid_sha256']})
    bases,index,labels=dataset(prepared,m,labels=True);payload=load_json(prepared/'planning/plans.json');count=0;aggregates=[];bucket={p:[] for p in POLICIES};last=0
    with (prepared/'scoring/episode-policy.csv').open(newline='') as stream:
        reader=csv.DictReader(stream)
        if reader.fieldnames!=ROW_FIELDS:raise ValueError('Exact episode-policy schema required')
        for expected,actual in itertools.zip_longest(iter_rows(payload,bases,index,labels),reader):
            if expected is None or actual is None or actual!={k:str(expected[k]) for k in ROW_FIELDS}:raise ValueError('Exact locked episode-policy reconstruction differs')
            if expected['cell']!=last:
                aggregates.extend(summarize(bucket[p]) for p in POLICIES);bucket={p:[] for p in POLICIES};last=expected['cell']
            bucket[expected['policy']].append(expected);count+=1
        aggregates.extend(summarize(bucket[p]) for p in POLICIES)
    with (prepared/'scoring/aggregate-grid.csv').open(newline='') as stream:
        reader=csv.DictReader(stream)
        if reader.fieldnames!=AGG_FIELDS:raise ValueError('Exact aggregate schema required')
        actual=list(reader)
    if actual!=[{k:'' if row[k] is None else str(row[k]) for k in AGG_FIELDS} for row in aggregates] or count!=136080 or len(actual)!=972:
        raise ValueError('All243cell/972aggregate/136080episode-policy coverage required')
    return dict(status='verified',sources=70,episodes=140,plans=1890,grid_cells=243,episode_policy_rows=count,aggregate_rows=len(actual),no_favorable_outcome_gate=True,owned_processes_ended=len(identities))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    if '--worker' in sys.argv:
        parser.add_argument('--worker',action='store_true');parser.add_argument('--output',type=Path,required=True);parser.add_argument('--stop-at',type=float,required=True)
        a=parser.parse_args();worker(a.output,a.stop_at);return
    sub=parser.add_subparsers(dest='command',required=True)
    for cmd in ['fixture','prepare']:
        p=sub.add_parser(cmd);p.add_argument('--output',type=Path,required=True)
        if cmd=='fixture':p.add_argument('--scenario',choices=[s for s in SCENARIOS if s])
    for cmd in ['execute','verify']:
        p=sub.add_parser(cmd);p.add_argument('--prepared',type=Path,required=True)
        if cmd=='execute':p.add_argument('--instruction',required=True);p.add_argument('--hard-stop-at',required=True)
    a=parser.parse_args()
    if a.command=='fixture':result=fixture(a.output,a.scenario)
    elif a.command=='prepare':result=prepare(a.output)
    elif a.command=='execute':result=execute(a.prepared,a.instruction,a.hard_stop_at)
    else:result=verify(a.prepared)
    print(json.dumps(result,indent=2,allow_nan=False))
    if a.command=='execute' and result['status']!='complete':raise SystemExit(1)


if __name__=='__main__':main()
