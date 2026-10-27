"""Bounded original-objective optimization on already retained TRAIN hidden features."""
import argparse
from datetime import datetime,timedelta,timezone
import fcntl
import json
import os
from pathlib import Path
import shutil
import sys
import time

ROOT=Path(__file__).resolve().parents[1];COURSE=ROOT.parent
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from preflight_intent_audit import digest,load_json,write_json
from run_intent_candidate_audit import check_bindings,permitted_output
from run_intent_readout_probe import verify as verify_parent
from clarify_video.intent_candidate_audit import validate
from clarify_video.metrics import temporal_iou

SCOPE='video-intent-convex-original-objective-v1'
PROTOCOL=ROOT/'docs/intent-convex-objective-execution-20261025.md'
PARENT=ROOT/'outputs/intent-readout-probe-main-20261025'
FIXED=dict(seconds_cap=600,box_radius=1000.,maximum_iterations=1000,optimizer_seconds=60.,certificate_tolerance=1e-3,
           cpu_threads=2,sampled_memory_bytes=3000000000,min_free_disk_bytes=5000000000)
NAMES=['method-inputs.json','training-supervision.json','hidden-features.json','existing-witness.json']
RESPONSES=['earlier','later','overlap']


def manifest_at(prepared):
    permitted_output(prepared)
    if load_json(prepared/'source-freeze.json')['manifest_sha256']!=digest(prepared/'manifest.json'):raise ValueError('Convex manifest changed')
    m=load_json(prepared/'manifest.json')
    if m['scope']!=SCOPE or m['project_root']!=str(ROOT) or any(m[k]!=v for k,v in FIXED.items()):raise ValueError('Fixed convex scope/config differs')
    if set(m['input_sha256'])!={str(prepared/'inputs'/name) for name in NAMES}:raise ValueError('Only retained TRAIN representation inputs allowed')
    return m


def dataset(prepared,m):
    check_bindings({**m['source_sha256'],**m['input_sha256']})
    folder=prepared/'inputs';inputs=load_json(folder/'method-inputs.json');labels=load_json(folder/'training-supervision.json');data=load_json(folder/'hidden-features.json')
    validate(inputs,labels,m['source_order'])
    if len(m['source_order'])!=4 or set(data)!=set(m['source_order']):raise ValueError('Same four fixed TRAIN sources required')
    return inputs,labels,data


def freeze(output,inputs,labels,data,existing,sources,provenance,synthetic):
    import psutil
    permitted_output(output)
    if output.exists():raise ValueError('Fresh convex output required')
    output.mkdir(parents=True);folder=output/'inputs';folder.mkdir()
    for name,value in zip(NAMES,[inputs,labels,data,existing]):write_json(folder/name,value)
    n=ROOT/'.venv/lib/python3.12/site-packages/scipy/optimize'
    libraries=list(n.glob('_lbfgsb*.so'))
    if len(libraries)!=1:raise ValueError('Exact installed L-BFGS-B native library required')
    paths=[Path(__file__).resolve(),PROTOCOL,ROOT/'tests/e2e_intent_convex_objective.py',ROOT/'tests/e2e_convex_objective_math.py',
           ROOT/'src/clarify_video/intent_convex_objective.py',ROOT/'scripts/preflight_intent_audit.py',ROOT/'scripts/run_intent_readout_probe.py',
           ROOT/'requirements.lock.txt',ROOT/'requirements-readout.lock.txt',*libraries,
           *[ROOT/'src/clarify_video'/(name+'.py') for name in ['__init__','intent_candidate_audit','intent_diagnostic_analysis','feedback_protocol','metrics','scoped_supervision']]]
    m=dict(scope=SCOPE,project_root=str(ROOT),synthetic=synthetic,**FIXED,source_order=sources,
           source_sha256={str(p):digest(p) for p in paths},input_sha256={str(folder/name):digest(folder/name) for name in NAMES},
           parent_provenance_sha256=provenance,worker_versions=dict(numpy='2.5.3',scipy='1.18.1'),
           supervisor_versions=dict(python=sys.version.split()[0],psutil=psutil.__version__),
           hard_stop_at=(datetime.now(timezone.utc)+timedelta(minutes=15)).isoformat())
    write_json(output/'manifest.json',m);write_json(output/'source-freeze.json',dict(manifest_sha256=digest(output/'manifest.json')))
    dataset(output,m)
    return dict(status='prepared',synthetic=synthetic,manifest_sha256=digest(output/'manifest.json'),hard_stop_at=m['hard_stop_at'])


def prepare(output):
    verify_parent(PARENT);parent=load_json(PARENT/'manifest.json')
    paths={name:PARENT/('normalization/inputs/'+name if name in NAMES[:2] else 'experiment/'+('result.json' if name=='existing-witness.json' else name)) for name in NAMES}
    inputs,labels,data,existing=[load_json(paths[name]) for name in NAMES]
    provenance={str(p):digest(p) for p in paths.values()}
    provenance.update({str(PARENT/name):digest(PARENT/name) for name in ['manifest.json','source-freeze.json','ending.json']})
    return freeze(output,inputs,labels,data,existing,parent['source_order'],provenance,False)


def features_cases(inputs,labels,data):
    import numpy as np
    features={s:np.asarray(row['hidden'],dtype='float64') for s,row in data.items()}
    cases=[]
    for episode,item in inputs.items():
        row=data[item['source_video_id']];bank=row['bank'];hidden=features[item['source_video_id']]
        if hidden.shape!=(len(bank),32):raise ValueError('Unchanged32unit representation required')
        positives=[i for i,c in enumerate(bank) if temporal_iou([c['start'],c['end']],labels[episode]['target'])>=.5]
        if not positives:raise ValueError('No fixed-bank TRAIN positives')
        cases.append(dict(source=item['source_video_id'],response=item['response'],positive_indices=positives))
    return features,cases


def score(weights,inputs,labels,data,dtype):
    import numpy as np
    w=np.asarray(weights,dtype=dtype);rows={}
    for episode,item in inputs.items():
        source=item['source_video_id'];features=np.asarray(data[source]['hidden'],dtype=dtype);bank=data[source]['bank']
        logits=features@w[RESPONSES.index(item['response'])];selected=int(logits.argmax());c=bank[selected]
        positive=[i for i,candidate in enumerate(bank) if temporal_iou([candidate['start'],candidate['end']],labels[episode]['target'])>=.5]
        positive_set=set(positive)
        negative=[i for i in range(len(bank)) if i not in positive_set]
        exponent=np.exp(logits-logits.max());probabilities=exponent/exponent.sum()
        overlap=temporal_iou([c['start'],c['end']],labels[episode]['target'])
        rows[episode]=dict(interval=[c['start'],c['end']],iou=overlap,hit=overlap>=.5,
                           positive_probability=float(probabilities[positive].sum()),
                           logit_margin=float(logits[positive].max()-logits[negative].max()),
                           probability_margin=float(probabilities[positive].max()-probabilities[negative].max()))
    return rows


def classify(certificate,a,b,inputs):
    adequate=certificate['numerical_allowance_justified'] and certificate['certified_gap_upper_bound']<=1e-3
    stable=all(a[i]['hit']==b[i]['hit'] for i in inputs)
    pairs=sum(all(a[i]['hit'] for i,v in inputs.items() if v['source_video_id']==source) for source in {v['source_video_id'] for v in inputs.values()})
    if not adequate:return 'inconclusive_optimization_gap',pairs
    if not stable:return 'adequately_optimized_prediction_precision_unstable',pairs
    return ('adequately_optimized_endpoint_with_complete_train_pairs' if pairs==4 else 'adequately_optimized_endpoint_with_remaining_errors'),pairs


def verify_result(prepared,m):
    from clarify_video.intent_convex_objective import certificate
    inputs,labels,data=dataset(prepared,m);features,cases=features_cases(inputs,labels,data);r=load_json(prepared/'experiment/result.json')
    if r['source_count']!=4 or r['episode_count']!=8 or r['hidden_forwards']!=0 or r['solver_calls']!=1 or r['sgd_updates']!=0:raise ValueError('Complete fixed convex endpoint required')
    cert=certificate(r['weights'],features,cases,bound=1000.)
    if cert!=r['certificate']:raise ValueError('Independent numerical certificate reconstruction differs')
    a,b=score(r['weights'],inputs,labels,data,'float64'),score(r['weights'],inputs,labels,data,'float32')
    classification,pairs=classify(cert,a,b,inputs)
    if r['predictions_float64']!=a or r['predictions_float32']!=b or classification!=r['classification'] or pairs!=r['source_pairs']:raise ValueError('Convex endpoint/precision interpretation differs')
    return dict(status='verified',classification=classification,certificate_gap_upper_bound=cert['certified_gap_upper_bound'],source_pairs=pairs)


def verify(prepared):
    m=manifest_at(prepared);value=verify_result(prepared,m);e=load_json(prepared/'ending.json');s=load_json(prepared/'ledger/state.json')
    if (e['status']!='complete' or e['result_sha256']!=digest(prepared/'experiment/result.json') or e['ledger_sha256']!=digest(prepared/'ledger/state.json')
            or s['status']!='idle' or s['active_stage'] is not None or s['heavy_process_wall_seconds_used']!=e['charged_seconds']
            or abs(sum(x['wall_seconds'] for x in s['stage_receipts'])-e['charged_seconds'])>1e-6 or e['charged_seconds']>600):raise ValueError('Convex ending/ledger differs')
    check_bindings(m['parent_provenance_sha256']);return value


def worker(output,stop_at):
    permitted_output(output);cfg=load_json(output/'config.json');prepared=Path(cfg['prepared']);permitted_output(prepared)
    check_bindings({str(prepared/'manifest.json'):cfg['manifest_sha256'],str(prepared/'activation-consumed.json'):cfg['activation_sha256']});m=manifest_at(prepared)
    allowed={Path(p) for p in m['input_sha256']}|{prepared/name for name in ['manifest.json','source-freeze.json','activation-consumed.json']}
    def boundary(event,args):
        if event in ['socket.connect','socket.bind']:raise PermissionError('Convex TRAIN stage forbids network')
        if event=='import' and args[0].split('.')[0] in ['torch','clip','ultralytics']:raise PermissionError('No hidden/encoder/model imports in retained-feature optimization')
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if 'Confidential' in path.parts:raise PermissionError('Restricted path')
            if path.is_relative_to(ROOT/'outputs') and path not in allowed and not path.is_relative_to(output):raise PermissionError('Only copied retained TRAIN features allowed')
            if any(path.is_relative_to(ROOT/name) for name in ['data','.cache','vendor']):raise PermissionError('No raw data/model/encoder access')
    sys.addaudithook(boundary)
    inputs,labels,data=dataset(prepared,m)
    import importlib.metadata
    for name,value in m['worker_versions'].items():
        if importlib.metadata.version(name)!=value:raise ValueError('Worker version differs')
    from clarify_video.intent_convex_objective import optimize,objective_gradient
    features,cases=features_cases(inputs,labels,data)
    if time.time()>=stop_at:raise InterruptedError('Convex cutoff')
    optimized=optimize(features,cases,bound=1000.,max_seconds=60.,maxiter=1000)
    if time.time()>=stop_at:raise InterruptedError('Convex cutoff')
    weights=optimized['weights'];cert=optimized['certificate']
    a,b=score(weights,inputs,labels,data,'float64'),score(weights,inputs,labels,data,'float32')
    classification,pairs=classify(cert,a,b,inputs)
    existing=load_json(prepared/'inputs/existing-witness.json')
    comparison=None
    if existing:
        import numpy as np
        comparison=objective_gradient(np.asarray(existing['optimization']['weights']),features,cases)[0]
    result=dict(status='complete',source_count=4,episode_count=8,weights=weights,certificate=cert,optimization=optimized,
                classification=classification,source_pairs=pairs,hits_float64=sum(r['hit'] for r in a.values()),hits_float32=sum(r['hit'] for r in b.values()),
                predictions_float64=a,predictions_float32=b,retained_lp_witness_uniform_objective=comparison,
                solver_calls=1,sgd_updates=0,hidden_forwards=0,encoder_localizer_calls=0,development_scored=False,confirmation_scored=False)
    write_json(output/'result.json',result)


def execute(prepared,instruction):
    import psutil
    from clarify_video import scoped_supervision as supervisor
    m=manifest_at(prepared)
    if (prepared/'activation-consumed.json').exists():raise ValueError('Convex activation consumed; no replay')
    now=datetime.now(timezone.utc);cutoff=datetime.fromisoformat(m['hard_stop_at'])
    if cutoff.tzinfo is None or not now+timedelta(seconds=60)<cutoff<=now+timedelta(minutes=20) or not instruction.strip():raise ValueError('Current finite convex window/instruction required')
    if shutil.disk_usage(prepared).free<5000000000:raise ValueError('Disk reserve')
    dataset(prepared,m);check_bindings(m['parent_provenance_sha256'])
    if m['supervisor_versions']!=dict(python=sys.version.split()[0],psutil=psutil.__version__):raise ValueError('Supervisor version differs')
    supervisor.child_identities(supervisor.identity(psutil.Process()))
    with (COURSE/'outputs/phase2-pilots-20261015/compute.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        write_json(prepared/'activation-consumed.json',dict(scope=SCOPE,manifest_sha256=digest(prepared/'manifest.json'),authorized_at=now.isoformat(),expires_at=cutoff.isoformat(),instruction=instruction))
        ledger=prepared/'ledger';ledger.mkdir();write_json(ledger/'plan.json',dict(research_memo='video-clarification/'+str(PROTOCOL.relative_to(ROOT)),research_memo_sha256=digest(PROTOCOL),session_max_seconds=600,
                   aggregate_heavy_process_wall_seconds=600,sampled_process_tree_memory_bytes=3000000000,cpu_threads=2))
        supervisor.save(ledger/'state.json',dict(status='idle',active_stage=None,plan_sha256=digest(ledger/'plan.json'),heavy_process_wall_seconds_used=180.,stage_receipts=[dict(kind='conservative_setup_QA',wall_seconds=180.)]))
        os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2',PYTHONDONTWRITEBYTECODE='1')
        began=time.monotonic();ending=dict(status='execution_incomplete',synthetic=m['synthetic'],hidden_forwards=0,sgd_updates=0,development_scored=False,confirmation_scored=False)
        try:
            receipt=supervisor.run_stage(prepared/'experiment',dict(worker_script=str(Path(__file__).resolve()),qa=m['synthetic'],source_sha256=m['source_sha256'],prepared=str(prepared),
                       manifest_sha256=digest(prepared/'manifest.json'),activation_sha256=digest(prepared/'activation-consumed.json')),min(360.,cutoff.timestamp()-time.time()-60.),ROOT/'.venv/bin/python',COURSE,ledger)
            ending['control']=receipt;check_bindings({**m['source_sha256'],**m['input_sha256'],**m['parent_provenance_sha256']})
            if receipt['status']=='complete':ending.update(status='complete',verification=verify_result(prepared,m),result_sha256=digest(prepared/'experiment/result.json'))
        except Exception as error:ending.update(status='execution_incomplete',error=dict(type=type(error).__name__,reason=str(error)))
        finally:
            state=load_json(ledger/'state.json');worker_charge=state['heavy_process_wall_seconds_used']-180.;overhead=max(60.,time.monotonic()-began-worker_charge)
            state['stage_receipts'].append(dict(kind='controller_and_reporting',wall_seconds=overhead));state['heavy_process_wall_seconds_used']+=overhead;supervisor.save(ledger/'state.json',state)
        ending.update(charged_seconds=state['heavy_process_wall_seconds_used'],ledger_sha256=digest(ledger/'state.json'))
        if ending['charged_seconds']>600 or time.time()>=cutoff.timestamp():ending['status']='execution_incomplete'
        write_json(prepared/'ending.json',ending);return ending


def fixture(output,scenario):
    if scenario!='integration':
        import numpy as np
        from clarify_video.intent_convex_objective import optimize
        permitted_output(output);output.mkdir(parents=True,exist_ok=False)
        features={'synthetic':np.eye(2)}
        if scenario=='uniform':cases=[dict(source='synthetic',response='earlier',positive_indices=[0,1])]
        elif scenario=='bounded':cases=[dict(source='synthetic',response='earlier',positive_indices=[0])]
        else:cases=[dict(source='synthetic',response='earlier',positive_indices=[0]),dict(source='synthetic',response='earlier',positive_indices=[1])]
        result=optimize(features,cases,bound=1.,max_seconds=60.,maxiter=1000)['certificate'];write_json(output/'result.json',result);return result
    inputs={};labels={};data={};sources=['synthetic-'+str(i) for i in range(4)]
    for source in sources:
        candidates=[dict(start=4.,end=6.,score=.9-i*.01,rank=i+1) for i in range(10)]
        hidden=[[float(j==i) for j in range(32)] for i in range(2)]
        data[source]=dict(hidden=hidden,bank=[dict(start=0.,end=2.),dict(start=8.,end=10.)])
        for i,(target,response) in enumerate([([0.,2.],'earlier'),([8.,10.],'later')]):
            episode=source+':'+str(i);inputs[episode]=dict(source_video_id=source,vid=source+'_0_12',qid=1,query='synthetic',duration=12.,shown=[4.,6.],candidates=candidates,response=response)
            labels[episode]=dict(source_video_id=source,split='train',target=target)
    return freeze(output,inputs,labels,data,{},sources,{},True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    if '--worker' in sys.argv:
        p.add_argument('--worker',action='store_true');p.add_argument('--output',required=True,type=Path);p.add_argument('--stop-at',required=True,type=float)
        a=p.parse_args();worker(a.output.resolve(),a.stop_at);return
    sub=p.add_subparsers(dest='command',required=True);q=sub.add_parser('prepare');q.add_argument('--output',required=True,type=Path)
    q=sub.add_parser('fixture');q.add_argument('--output',required=True,type=Path);q.add_argument('--scenario',choices=['uniform','bounded','conflict','integration'],required=True)
    for command in ['execute','verify']:
        q=sub.add_parser(command);q.add_argument('--prepared',required=True,type=Path)
        if command=='execute':q.add_argument('--instruction',required=True)
    a=p.parse_args()
    if a.command=='prepare':value=prepare(a.output.resolve())
    elif a.command=='fixture':value=fixture(a.output.resolve(),a.scenario)
    elif a.command=='execute':value=execute(a.prepared.resolve(),a.instruction)
    else:value=verify(a.prepared.resolve())
    print(json.dumps(value,indent=2))
    if a.command=='execute' and value['status']!='complete':raise SystemExit(1)


if __name__=='__main__':main()
