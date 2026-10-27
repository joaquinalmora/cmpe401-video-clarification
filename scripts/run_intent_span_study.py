"""Two separately bounded TRAIN-only stages: lattice feasibility and direct selector capacity."""
import argparse
from datetime import datetime,timedelta,timezone
import fcntl
import importlib.metadata
import json
import os
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1];COURSE=ROOT.parent
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from preflight_intent_audit import digest,load_json,write_json
from run_intent_candidate_audit import check_bindings,permitted_output,verify as verify_original
from clarify_video.intent_candidate_audit import validate
from clarify_video.intent_span_bank import coverage,verify_capacity

PROTOCOL=ROOT/'docs/intent-span-study-20261025.md'
ORIGINAL=ROOT/'outputs/intent-candidate-headroom-main-20261025'
DIAGNOSTIC=ROOT/'outputs/intent-diagnostic-main-20261023'
AUDIT=ROOT/'outputs/intent-audit-terminal-20261023T205108480574Z'
BUDGETS=dict(coverage=dict(seconds_cap=120,setup_QA_debit_seconds=60,report_reserve_seconds=30,worker_seconds_cap=30),
             capacity=dict(seconds_cap=600,setup_QA_debit_seconds=180,report_reserve_seconds=30,worker_seconds_cap=390))


def source_bindings():
    paths=[Path(__file__).resolve(),PROTOCOL,ROOT/'tests/e2e_intent_span_study.py',ROOT/'scripts/preflight_intent_audit.py',
           ROOT/'scripts/run_intent_candidate_audit.py',ROOT/'scripts/prepare_intent_study.py',ROOT/'requirements.lock.txt',
           *[ROOT/'src/clarify_video'/(name+'.py') for name in ['__init__','intent_span_bank','intent_span_model',
               'intent_candidate_audit','intent_diagnostic_analysis','feedback_protocol','metrics','scoped_supervision']]]
    return {str(p):digest(p) for p in paths}


def input_paths(prepared,m):
    allowed={prepared/'method-inputs.json',prepared/'training-supervision.json'}
    rows=m['cache_rows']
    if m['stage']=='coverage' and rows:
        raise ValueError('Metadata coverage cannot receive feature caches')
    if m['stage']=='capacity':
        if {r['source_video_id'] for r in rows}!=set(m['source_order']) or len(rows)!=4:
            raise ValueError('Exactly four selected TRAIN caches required')
        for row in rows:
            path=Path(row['cache_path'])
            if m['synthetic']:
                if path.parent!=prepared or not path.name.startswith('cache-') or path.suffix!='.npz':
                    raise ValueError('Synthetic cache path differs')
            elif (path.parent.parent!=AUDIT/'original' or path.name!='features.npz'
                    or not path.parent.name.startswith('case-') or not path.parent.name[5:].isdigit()):
                raise ValueError('Individual selected TRAIN cache path required')
            allowed.add(path)
    if set(m['input_sha256'])!={str(p) for p in allowed}:
        raise ValueError('Unexpected worker inputs; refuse before opening')
    return allowed


def manifest_at(prepared):
    permitted_output(prepared)
    if load_json(prepared/'source-freeze.json')['manifest_sha256']!=digest(prepared/'manifest.json'):
        raise ValueError('Frozen span manifest changed')
    m=load_json(prepared/'manifest.json')
    if (m['stage'] not in BUDGETS or m['scope']!='video-intent-span-'+m['stage']+'-v1' or m['project_root']!=str(ROOT)
            or any(m[k]!=v for k,v in BUDGETS[m['stage']].items()) or m['cpu_threads']!=2 or m['sampled_memory_bytes']!=3000000000
            or m['epochs']!=(200 if m['stage']=='capacity' else 0) or m['seed']!=701):
        raise ValueError('Fixed span stage/schedule/budget differs')
    input_paths(prepared,m)
    return m


def dataset(prepared,m):
    input_paths(prepared,m)
    check_bindings({**m['source_sha256'],**m['input_sha256']})
    inputs,labels=load_json(prepared/'method-inputs.json'),load_json(prepared/'training-supervision.json')
    validate(inputs,labels,m['source_order'])
    expected=4 if m['stage']=='capacity' or m['synthetic'] else 94
    if len(m['source_order'])!=expected:raise ValueError('Fixed TRAIN source count differs')
    return inputs,labels


def freeze(output,stage,inputs,labels,sources,rows,provenance,hard_stop,synthetic):
    import psutil
    permitted_output(output)
    if output.exists():raise ValueError('Fresh evidence output required')
    validate(inputs,labels,sources)
    output.mkdir(parents=True)
    write_json(output/'method-inputs.json',inputs);write_json(output/'training-supervision.json',labels)
    pins=dict(line.split('==') for line in (ROOT/'requirements.lock.txt').read_text().splitlines() if line and not line.startswith('#'))
    m=dict(scope='video-intent-span-'+stage+'-v1',stage=stage,project_root=str(ROOT),synthetic=synthetic,
           **BUDGETS[stage],cpu_threads=2,sampled_memory_bytes=3000000000,min_free_disk_bytes=5000000000,
           epochs=200 if stage=='capacity' else 0,seed=701,source_order=sources,cache_rows=rows,
           source_sha256=source_bindings(),parent_provenance_sha256=provenance,
           input_sha256={**{str(output/name):digest(output/name) for name in ['method-inputs.json','training-supervision.json']},
                         **{r['cache_path']:r['cache_sha256'] for r in rows}},
           worker_versions={name:pins[name] for name in ['torch','numpy']} if stage=='capacity' else {},
           supervisor_versions=dict(python=sys.version.split()[0],psutil=psutil.__version__),
           hard_stop_at=hard_stop,confirmation_outcomes_closed=True,automatic_retry=False)
    input_paths(output,m)
    write_json(output/'manifest.json',m);write_json(output/'source-freeze.json',dict(manifest_sha256=digest(output/'manifest.json')))
    return dict(status='prepared',stage=stage,sources=len(sources),hard_stop_at=hard_stop,manifest_sha256=digest(output/'manifest.json'))


def prepare(output,stage,parent_coverage,hard_stop):
    verify_original(ORIGINAL)
    old=load_json(ORIGINAL/'manifest.json')
    inputs=load_json(ORIGINAL/'method-inputs.json');labels=load_json(ORIGINAL/'training-supervision.json')
    sources=old['source_order'];rows=[]
    provenance={str(ORIGINAL/name):digest(ORIGINAL/name) for name in
                ['manifest.json','source-freeze.json','ending.json','method-inputs.json','training-supervision.json']}
    if stage=='capacity':
        if parent_coverage is None:raise ValueError('Completed passing coverage stage required')
        verify(parent_coverage)
        result=load_json(parent_coverage/'experiment/result.json')
        parent=manifest_at(parent_coverage)
        if parent['stage']!='coverage' or parent['synthetic'] or not result['feasibility']['passed']:
            raise ValueError('Real frozen TRAIN lattice feasibility must pass before fitting')
        sources=sources[:4]
        diag=load_json(DIAGNOSTIC/'manifest.json')
        if sources!=diag['selected_sources']:raise ValueError('Original four diagnostic source identities differ')
        inputs={i:v for i,v in inputs.items() if v['source_video_id'] in sources}
        labels={i:labels[i] for i in inputs}
        for row in diag['cache_rows']:
            selected={k:row[k] for k in ['source_video_id','vid','qid','cache_path','cache_sha256','frames','tokens']}
            if any(v['vid']!=row['vid'] or v['qid']!=row['qid'] for v in inputs.values() if v['source_video_id']==row['source_video_id']):
                raise ValueError('Selected cache/clip/query identity differs')
            check_bindings({row['cache_path']:row['cache_sha256']});rows.append(selected)
        provenance.update({str(parent_coverage/name):digest(parent_coverage/name) for name in ['manifest.json','source-freeze.json','ending.json','experiment/result.json']})
        provenance[str(DIAGNOSTIC/'manifest.json')]=digest(DIAGNOSTIC/'manifest.json')
    return freeze(output,stage,inputs,labels,sources,rows,provenance,hard_stop,False)


def verify_result(prepared,m):
    inputs,labels=dataset(prepared,m)
    output=prepared/'experiment'
    if m['stage']=='coverage':
        expected=coverage(inputs,labels,m['source_order'],synthetic=m['synthetic'])
        if load_json(output/'result.json')!=expected:raise ValueError('Independent cached lattice reconstruction differs')
        return dict(status='verified',feasibility=expected['feasibility'])
    return verify_capacity(inputs,labels,m['source_order'],output,200)


def verify(prepared):
    m=manifest_at(prepared);verified=verify_result(prepared,m)
    ending=load_json(prepared/'ending.json');state=load_json(prepared/'ledger/state.json')
    if (ending['status']!='complete' or ending['result_sha256']!=digest(prepared/'experiment/result.json')
            or ending['ledger_sha256']!=digest(prepared/'ledger/state.json') or state['status']!='idle'
            or state['active_stage'] is not None or abs(sum(r['wall_seconds'] for r in state['stage_receipts'])-ending['charged_seconds'])>1e-6
            or state['heavy_process_wall_seconds_used']!=ending['charged_seconds'] or ending['charged_seconds']>m['seconds_cap']):
        raise ValueError('Completed immutable span-stage evidence/ledger differs')
    check_bindings(m['parent_provenance_sha256'])
    return verified


def worker(output,stop_at):
    permitted_output(output);cfg=load_json(output/'config.json');prepared=Path(cfg['prepared']);permitted_output(prepared)
    check_bindings({str(prepared/'manifest.json'):cfg['manifest_sha256'],str(prepared/'activation-consumed.json'):cfg['activation_sha256']})
    m=manifest_at(prepared)
    allowed=input_paths(prepared,m)|{prepared/name for name in ['manifest.json','source-freeze.json','activation-consumed.json']}
    def boundary(event,args):
        if event in ['socket.connect','socket.bind']:raise PermissionError('TRAIN span stages forbid network')
        if event=='import' and (args[0].split('.')[0] in ['clip','ultralytics'] or m['stage']=='coverage' and args[0].split('.')[0] in ['torch','numpy']):
            raise PermissionError('Stage forbids model/feature framework imports')
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if 'Confidential' in path.parts:raise PermissionError('Restricted path')
            if path.is_relative_to(ROOT/'outputs') and path not in allowed and not path.is_relative_to(output):
                raise PermissionError('Worker refuses unselected/mixed outcomes')
            if any(path.is_relative_to(ROOT/name) for name in ['data','.cache','vendor']):
                raise PermissionError('No raw media/encoder/pretrained model access')
    sys.addaudithook(boundary)
    inputs,labels=dataset(prepared,m)
    for name,version in m['worker_versions'].items():
        if importlib.metadata.version(name)!=version:raise ValueError('Frozen worker version differs: '+name)
    def check():
        import shutil
        if time.time()>=stop_at:raise InterruptedError('Span stage cutoff')
        if shutil.disk_usage(output).free<m['min_free_disk_bytes']:raise RuntimeError('Disk reserve')
    check()
    if m['stage']=='coverage':
        write_json(output/'result.json',coverage(inputs,labels,m['source_order'],check,m['synthetic']))
    else:
        import numpy as np
        import torch
        from clarify_video.intent_span_model import run_capacity
        torch.set_num_threads(2);torch.set_num_interop_threads(2)
        caches={}
        for row in m['cache_rows']:
            with np.load(row['cache_path'],allow_pickle=False) as data:
                video,text=(torch.from_numpy(data[name].copy()) for name in ['video','text'])
            if (video.ndim!=2 or text.ndim!=2 or len(video)!=row['frames'] or len(text)!=row['tokens']
                    or video.shape[1]!=(4 if m['synthetic'] else 512) or text.shape[1]!=video.shape[1]):
                raise ValueError('Bound cache feature shape differs')
            caches[row['source_video_id']]=(video,text)
        run_capacity(inputs,labels,m['source_order'],caches,output,check,200,m['synthetic'])


def execute(prepared,instruction):
    import psutil
    import shutil
    from clarify_video import scoped_supervision as supervisor
    m=manifest_at(prepared)
    if (prepared/'activation-consumed.json').exists():raise ValueError('Span activation consumed; no replay')
    now=datetime.now(timezone.utc);cutoff=datetime.fromisoformat(m['hard_stop_at'])
    if cutoff.tzinfo is None or not now+timedelta(seconds=60)<cutoff<=now+timedelta(minutes=20) or not instruction.strip():
        raise ValueError('Current bounded stage cutoff/instruction required')
    if shutil.disk_usage(prepared).free<m['min_free_disk_bytes']:raise ValueError('Disk reserve')
    dataset(prepared,m);check_bindings(m['parent_provenance_sha256'])
    if m['supervisor_versions']!=dict(python=sys.version.split()[0],psutil=psutil.__version__):raise ValueError('Supervisor runtime differs')
    supervisor.child_identities(supervisor.identity(psutil.Process()))
    with (COURSE/'outputs/phase2-pilots-20261015/compute.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        write_json(prepared/'activation-consumed.json',dict(scope=m['scope'],authorized_at=now.isoformat(),expires_at=cutoff.isoformat(),
                   manifest_sha256=digest(prepared/'manifest.json'),instruction=instruction,seconds_cap=m['seconds_cap']))
        ledger=prepared/'ledger';ledger.mkdir()
        write_json(ledger/'plan.json',dict(research_memo='video-clarification/'+str(PROTOCOL.relative_to(ROOT)),research_memo_sha256=digest(PROTOCOL),
                   session_max_seconds=m['seconds_cap'],aggregate_heavy_process_wall_seconds=m['seconds_cap'],sampled_process_tree_memory_bytes=3000000000,cpu_threads=2))
        supervisor.save(ledger/'state.json',dict(status='idle',active_stage=None,plan_sha256=digest(ledger/'plan.json'),
                        heavy_process_wall_seconds_used=float(m['setup_QA_debit_seconds']),
                        stage_receipts=[dict(kind='conservative_setup_QA',wall_seconds=float(m['setup_QA_debit_seconds']))]))
        os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2',PYTHONDONTWRITEBYTECODE='1')
        started=time.monotonic();ending=dict(status='execution_incomplete',stage=m['stage'],synthetic=m['synthetic'],
                                           encoder_localizer_calls=0,development_scored=False,confirmation_scored=False,automatic_retry=False)
        try:
            receipt=supervisor.run_stage(prepared/'experiment',dict(worker_script=str(Path(__file__).resolve()),qa=m['synthetic'],
                        source_sha256=m['source_sha256'],prepared=str(prepared),manifest_sha256=digest(prepared/'manifest.json'),
                        activation_sha256=digest(prepared/'activation-consumed.json')),
                        min(m['worker_seconds_cap'],cutoff.timestamp()-time.time()-m['report_reserve_seconds']),ROOT/'.venv/bin/python',COURSE,ledger)
            ending['control']=receipt
            check_bindings({**m['source_sha256'],**m['input_sha256'],**m['parent_provenance_sha256']})
            if receipt['status']=='complete':
                ending['verification']=verify_result(prepared,m)
                ending.update(status='complete',result_sha256=digest(prepared/'experiment/result.json'))
        except Exception as error:
            ending.update(status='execution_incomplete',error=dict(type=type(error).__name__,reason=str(error)))
        finally:
            state=load_json(ledger/'state.json');charged=state['heavy_process_wall_seconds_used']-m['setup_QA_debit_seconds']
            overhead=max(float(m['report_reserve_seconds']),time.monotonic()-started-charged)
            state['stage_receipts'].append(dict(kind='controller_and_reporting',wall_seconds=overhead));state['heavy_process_wall_seconds_used']+=overhead
            supervisor.save(ledger/'state.json',state)
        ending.update(charged_seconds=state['heavy_process_wall_seconds_used'],ledger_sha256=digest(ledger/'state.json'))
        if ending['charged_seconds']>m['seconds_cap'] or time.time()>=cutoff.timestamp():ending['status']='execution_incomplete'
        write_json(prepared/'ending.json',ending)
        return ending


def fixture(output,stage,scenario,hard_stop):
    from clarify_video.feedback_protocol import relation
    sources=['synthetic-'+str(i) for i in range(4)];inputs={};labels={};rows=[]
    for s in sources:
        candidates=[dict(start=4.,end=6.,score=.9-i*.01,rank=i+1) for i in range(10)]
        for i,target in enumerate([[0.,2.],[8.,10.]]):
            episode=s+':'+str(i)
            if scenario=='fractional' and i==1:target=[9.5,11.5]
            if scenario=='uncoverable' and s==sources[0] and i==0:target=[.1,.2]
            inputs[episode]=dict(source_video_id=s,vid=s+'_0_12',qid=1,query='synthetic',duration=11.5 if scenario=='fractional' else 12.,shown=[4.,6.],candidates=candidates,response=relation(target,[4.,6.]))
            labels[episode]=dict(source_video_id=s,split='train',target=target)
    ids=list(inputs)
    if scenario=='target_input':inputs[ids[0]]['target']=[0.,2.]
    elif scenario in ['development','confirmation']:labels[ids[0]]['split']=scenario
    elif scenario=='wrong_query':inputs[ids[0]]['query']='changed'
    elif scenario=='missing_pair':inputs.pop(ids[0]);labels.pop(ids[0])
    validate(inputs,labels,sources)
    # Cache creation precedes freeze without mutating the fresh prepared directory.
    cache_dir=output.parent/(output.name+'-fixture-caches')
    if stage=='capacity':
        import numpy as np
        cache_dir.mkdir()
        random=np.random.default_rng(701)
        for i,s in enumerate(sources):
            p=cache_dir/f'cache-{i}.npz'
            np.savez(p,video=random.normal(size=(6,4)).astype('float32'),text=random.normal(size=(3,4)).astype('float32'))
            rows.append(dict(source_video_id=s,vid=inputs[s+':0']['vid'],qid=1,cache_path=str(output/f'cache-{i}.npz'),cache_sha256=digest(p),frames=6,tokens=3))
    result=freeze(output,stage,inputs,labels,sources,rows,{},hard_stop,True)
    if stage=='capacity':
        for p in cache_dir.iterdir():p.rename(output/p.name)
        cache_dir.rmdir()
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    if '--worker' in sys.argv:
        p.add_argument('--worker',action='store_true');p.add_argument('--output',required=True,type=Path);p.add_argument('--stop-at',required=True,type=float)
        args=p.parse_args();worker(args.output.resolve(),args.stop_at);return
    sub=p.add_subparsers(dest='command',required=True)
    for command in ['prepare','fixture']:
        q=sub.add_parser(command);q.add_argument('--output',required=True,type=Path);q.add_argument('--stage',choices=BUDGETS,required=True)
        q.add_argument('--hard-stop');q.add_argument('--coverage',type=Path)
        if command=='fixture':q.add_argument('--scenario',choices=['valid','target_input','development','confirmation','wrong_query','missing_pair','uncoverable','fractional'],default='valid')
    for command in ['execute','verify']:
        q=sub.add_parser(command);q.add_argument('--prepared',required=True,type=Path)
        if command=='execute':q.add_argument('--instruction',required=True)
    args=p.parse_args()
    if args.command in ['prepare','fixture']:
        deadline=args.hard_stop or (datetime.now(timezone.utc)+timedelta(minutes=5 if args.stage=='coverage' else 15)).isoformat()
        now=datetime.now(timezone.utc);cutoff=datetime.fromisoformat(deadline)
        if cutoff.tzinfo is None or not now<cutoff<=now+timedelta(minutes=10 if args.stage=='coverage' else 20):raise ValueError('Current stage-specific cutoff required')
        result=fixture(args.output.resolve(),args.stage,args.scenario,deadline) if args.command=='fixture' else prepare(args.output.resolve(),args.stage,args.coverage.resolve() if args.coverage else None,deadline)
    elif args.command=='execute':result=execute(args.prepared.resolve(),args.instruction)
    else:result=verify(args.prepared.resolve())
    print(json.dumps(result,indent=2))
    if args.command=='execute' and result['status']!='complete':raise SystemExit(1)


if __name__=='__main__':main()
