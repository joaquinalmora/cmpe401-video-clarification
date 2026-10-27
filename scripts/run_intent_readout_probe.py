"""One separately frozen TRAIN linear-readout optimization on a fixed hidden representation."""
import argparse
from datetime import datetime,timedelta,timezone
import fcntl
import json
import os
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1];COURSE=ROOT.parent
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from preflight_intent_audit import digest,load_json,write_json
from run_intent_candidate_audit import check_bindings,permitted_output
from run_intent_loss_diagnostic import prepare as normalize
from clarify_video.intent_candidate_audit import validate
from clarify_video.metrics import temporal_iou

SCOPE='video-intent-frozen-hidden-readout-probe-v1'
PROTOCOL=ROOT/'docs/intent-readout-probe-20261025.md'
PARENT=ROOT/'outputs/intent-span-capacity-main-20261025'
RESPONSES=['earlier','later','overlap']


def manifest_at(prepared):
    permitted_output(prepared)
    if load_json(prepared/'source-freeze.json')['manifest_sha256']!=digest(prepared/'manifest.json'):raise ValueError('Readout manifest changed')
    m=load_json(prepared/'manifest.json')
    if m['scope']!=SCOPE or m['seconds_cap']!=600 or m['project_root']!=str(ROOT):raise ValueError('Readout scope/budget differs')
    names=['method-inputs.json','training-supervision.json','feedback-final.pt','feedback-expected.json',*[f'cache-{i}.npz' for i in range(4)]]
    if set(m['input_sha256'])!={str(prepared/'normalization/inputs'/name) for name in names}:raise ValueError('Only four copied TRAIN sources and final feedback state allowed')
    return m


def dataset(prepared,m):
    check_bindings({**m['source_sha256'],**m['input_sha256']})
    folder=prepared/'normalization/inputs';inputs,labels=load_json(folder/'method-inputs.json'),load_json(folder/'training-supervision.json')
    validate(inputs,labels,m['source_order'])
    if len(m['source_order'])!=4:raise ValueError('Same four TRAIN sources required')
    return inputs,labels


def prepare(output,parent):
    import psutil
    import subprocess
    permitted_output(output)
    if output.exists():raise ValueError('Fresh readout output required')
    output.mkdir(parents=True)
    normalize(output/'normalization',parent)
    n=load_json(output/'normalization/manifest.json')
    # Bind the actual existing optional solver installation, without changing the main environment.
    code="import json,scipy,scipy.optimize._highspy._core as c,scipy.optimize._highspy._highs_wrapper as w;print(json.dumps(dict(version=scipy.__version__,native=c.__file__,wrapper=w.__file__)))"
    result=subprocess.run([str(ROOT/'.venv/bin/python'),'-B','-c',code],capture_output=True,text=True,check=True)
    solver=json.loads(result.stdout)
    if solver['version']!='1.18.1':raise ValueError('Frozen optional SciPy1.18.1 required')
    paths=[Path(__file__).resolve(),PROTOCOL,ROOT/'tests/e2e_intent_readout_probe.py',ROOT/'src/clarify_video/intent_readout.py',ROOT/'requirements-readout.lock.txt',Path(solver['native']),Path(solver['wrapper'])]
    selected={p:h for p,h in n['input_sha256'].items() if Path(p).name not in ['anchor-final.pt','anchor-expected.json']}
    m=dict(scope=SCOPE,project_root=str(ROOT),synthetic=n['synthetic'],source_order=n['source_order'],seconds_cap=600,
           source_sha256={**n['source_sha256'],**{str(p):digest(p) for p in paths}},input_sha256=selected,
           parent_provenance_sha256={**n['parent_provenance_sha256'],str(output/'normalization/manifest.json'):digest(output/'normalization/manifest.json')},
           worker_versions={**n['worker_versions'],'scipy':'1.18.1'},supervisor_versions=dict(python=sys.version.split()[0],psutil=psutil.__version__),
           hard_stop_at=(datetime.now(timezone.utc)+timedelta(minutes=15)).isoformat(),cpu_threads=2,sampled_memory_bytes=3000000000,min_free_disk_bytes=5000000000)
    write_json(output/'manifest.json',m);write_json(output/'source-freeze.json',dict(manifest_sha256=digest(output/'manifest.json')))
    dataset(output,m)
    return dict(status='prepared',synthetic=m['synthetic'],solver=solver,manifest_sha256=digest(output/'manifest.json'),hard_stop_at=m['hard_stop_at'])


def cases_from(inputs,labels,sources,data):
    cases=[]
    for episode,item in inputs.items():
        bank=data[item['source_video_id']]['bank'];target=labels[episode]['target']
        exact=[i for i,c in enumerate(bank) if [c['start'],c['end']]==target]
        if len(exact)!=1:raise ValueError('Unique exact-grid TRAIN target required')
        cases.append(dict(episode=episode,source=item['source_video_id'],response=item['response'],target_index=exact[0],
                          negative_indices=[i for i,c in enumerate(bank) if temporal_iou([c['start'],c['end']],target)<.5]))
    if len(cases)!=8:raise ValueError('Eight fixed TRAIN episodes required')
    return cases


def verify_result(prepared,m):
    inputs,labels=dataset(prepared,m);out=prepared/'experiment';result=load_json(out/'result.json');data=load_json(out/'hidden-features.json')
    cases=cases_from(inputs,labels,m['source_order'],data)
    if (result['source_count']!=4 or result['episode_count']!=8 or result['answer_vectors']!=3 or result['hidden_forwards']!=4
            or result['solver_calls']!=1 or result['sgd_updates']!=0 or not result['representation_unchanged'] or not result['old_predictions_exact']):raise ValueError('Fixed frozen-representation probe differs')
    if result['hidden_sha256']!=digest(out/'hidden-features.json') or result['cases_sha256']!=digest(out/'cases.json') or load_json(out/'cases.json')!=cases:raise ValueError('Complete constraint/feature artifacts differ')
    solver=result['optimization']
    if solver['solver_options']!=dict(threads=2,parallel='off',time_limit=60.):raise ValueError('Frozen solver limits differ')
    if solver['classification']=='verified_witness':
        import numpy as np
        weights=np.asarray(solver['weights']);weights32=weights.astype('float32')
        if weights.shape!=(3,32) or not np.isfinite(weights).all() or np.abs(weights).max()>1000:raise ValueError('Practical finite witness weights required')
        recorded=result['witness_intervals']
        if set(recorded)!=set(inputs) or result['minimum_margin_torch_float32']<.99:
            raise ValueError('All actual Torch witness intervals/margins required')
        for case in cases:
            features=np.asarray(data[case['source']]['hidden']);channel=RESPONSES.index(case['response'])
            scores=features@weights[channel];score32=features.astype('float32')@weights32[channel]
            if min(scores[case['target_index']]-scores[case['negative_indices']])<1-1e-6 or min(score32[case['target_index']]-score32[case['negative_indices']])<.99:raise ValueError('Witness inequality failed')
            bank=data[case['source']]['bank'];window=recorded[case['episode']]
            # Different BLAS reductions may break ties among acceptable maxima differently.
            # Independently verify the inequality witness and every actual recorded interval.
            if window not in [[c['start'],c['end']] for c in bank] or temporal_iou(window,labels[case['episode']]['target'])<.5:
                raise ValueError('Witness does not retrieve every TRAIN target')
        if result['witness_hits']!=8 or result['witness_pairs']!=4:raise ValueError('Witness selections differ')
    elif solver['classification'] not in ['condition_infeasible','solver_limit_no_certificate','numerical_or_coefficient_verification_failed']:
        raise ValueError('Unrecognized solver/witness status')
    return dict(status='verified',classification=solver['classification'],source_count=4,episode_count=8)


def verify(prepared):
    m=manifest_at(prepared);verified=verify_result(prepared,m);e=load_json(prepared/'ending.json');s=load_json(prepared/'ledger/state.json')
    if (e['status']!='complete' or e['result_sha256']!=digest(prepared/'experiment/result.json') or e['ledger_sha256']!=digest(prepared/'ledger/state.json')
            or s['status']!='idle' or s['active_stage'] is not None or s['heavy_process_wall_seconds_used']!=e['charged_seconds']
            or abs(sum(r['wall_seconds'] for r in s['stage_receipts'])-e['charged_seconds'])>1e-6 or e['charged_seconds']>600):raise ValueError('Readout ending/ledger differs')
    check_bindings(m['parent_provenance_sha256']);return verified


def worker(output,stop_at):
    permitted_output(output);cfg=load_json(output/'config.json');prepared=Path(cfg['prepared']);permitted_output(prepared)
    check_bindings({str(prepared/'manifest.json'):cfg['manifest_sha256'],str(prepared/'activation-consumed.json'):cfg['activation_sha256']});m=manifest_at(prepared)
    allowed={Path(p) for p in m['input_sha256']}|{prepared/name for name in ['manifest.json','source-freeze.json','activation-consumed.json']}
    def boundary(event,args):
        if event in ['socket.connect','socket.bind']:raise PermissionError('TRAIN readout probe forbids network')
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if 'Confidential' in path.parts:raise PermissionError('Restricted path')
            if path.is_relative_to(ROOT/'outputs') and path not in allowed and not path.is_relative_to(output):raise PermissionError('Only normalized selected TRAIN inputs allowed')
            if any(path.is_relative_to(ROOT/name) for name in ['data','.cache','vendor']):raise PermissionError('No raw media/encoder/pretrained access')
    sys.addaudithook(boundary)
    inputs,labels=dataset(prepared,m)
    import importlib.metadata
    for name,value in m['worker_versions'].items():
        if importlib.metadata.version(name)!=value:raise ValueError('Frozen worker version differs')
    import numpy as np
    import torch
    from clarify_video.intent_span_model import SpanSelector,candidate_features,state_digest
    from clarify_video.intent_readout import solve
    torch.set_num_threads(2);torch.set_num_interop_threads(2)
    folder=prepared/'normalization/inputs';checkpoint=torch.load(folder/'feedback-final.pt',map_location='cpu',weights_only=True)
    model=SpanSelector(checkpoint['dimension']);model.load_state_dict(checkpoint['state']);model.requires_grad_(False);model.eval();before=state_digest(model.state_dict())
    expected=load_json(folder/'feedback-expected.json')['clean'];data={};hidden={};old_exact=True
    with torch.no_grad():
        for i,source in enumerate(m['source_order']):
            if time.time()>=stop_at:raise InterruptedError('Readout cutoff')
            item=next(v for v in inputs.values() if v['source_video_id']==source)
            with np.load(folder/f'cache-{i}.npz',allow_pickle=False) as a:bank,features=candidate_features(item,torch.from_numpy(a['video'].copy()),torch.from_numpy(a['text'].copy()))
            h=model.hidden(features);hidden[source]=h.numpy().copy();data[source]=dict(hidden=hidden[source].tolist(),bank=bank)
            for episode,item in inputs.items():
                if item['source_video_id']!=source:continue
                logits=(model.shared(h).squeeze(-1)+model.response_head(h)[:,RESPONSES.index(item['response'])]).tolist()
                index=max(range(len(logits)),key=lambda j:(logits[j],-j));c=bank[index]
                if dict(start=c['start'],end=c['end'],score=logits[index])!=expected[episode]:raise ValueError('Frozen original prediction differs')
    cases=cases_from(inputs,labels,m['source_order'],data);write_json(output/'hidden-features.json',data);write_json(output/'cases.json',cases)
    if time.time()>=stop_at:raise InterruptedError('Readout cutoff')
    optimization=solve(hidden,cases,time_limit=60.)
    result=dict(status='complete',source_count=4,episode_count=8,answer_vectors=3,hidden_forwards=4,old_readout_scores=8,
                optimized_readout_scores=0,solver_calls=1,sgd_updates=0,encoder_localizer_calls=0,
                old_predictions_exact=old_exact,representation_unchanged=before==state_digest(model.state_dict()),optimization=optimization,
                witness_intervals={},witness_hits=0,witness_pairs=0,hidden_sha256=digest(output/'hidden-features.json'),cases_sha256=digest(output/'cases.json'),
                development_scored=False,confirmation_scored=False)
    if optimization['weights'] is not None:
        weights=torch.tensor(optimization['weights'],dtype=torch.float32);minimum=float('inf');hits={}
        for case in cases:
            with torch.no_grad():scores=torch.nn.functional.linear(torch.from_numpy(hidden[case['source']]),weights[RESPONSES.index(case['response'])]).tolist()
            minimum=min(minimum,min(scores[case['target_index']]-scores[j] for j in case['negative_indices']))
            index=max(range(len(scores)),key=lambda j:(scores[j],-j));c=data[case['source']]['bank'][index];window=[c['start'],c['end']]
            result['witness_intervals'][case['episode']]=window;hits[case['episode']]=temporal_iou(window,labels[case['episode']]['target'])>=.5
        result.update(optimized_readout_scores=8,witness_hits=sum(hits.values()),witness_pairs=sum(all(hits[i] for i,v in inputs.items() if v['source_video_id']==s) for s in m['source_order']),minimum_margin_torch_float32=minimum)
        if minimum<.99 or sum(hits.values())!=8:
            optimization['classification']='numerical_or_coefficient_verification_failed'
    if not result['representation_unchanged']:raise ValueError('Frozen hidden representation changed')
    write_json(output/'result.json',result)


def execute(prepared,instruction):
    import psutil
    import shutil
    from clarify_video import scoped_supervision as supervisor
    m=manifest_at(prepared)
    if (prepared/'activation-consumed.json').exists():raise ValueError('Readout activation consumed; no replay')
    now=datetime.now(timezone.utc);cutoff=datetime.fromisoformat(m['hard_stop_at'])
    if cutoff.tzinfo is None or not now+timedelta(seconds=60)<cutoff<=now+timedelta(minutes=20) or not instruction.strip():raise ValueError('Current finite readout window/instruction required')
    if shutil.disk_usage(prepared).free<5000000000:raise ValueError('Disk reserve')
    dataset(prepared,m);check_bindings(m['parent_provenance_sha256'])
    if m['supervisor_versions']!=dict(python=sys.version.split()[0],psutil=psutil.__version__):raise ValueError('Supervisor version differs')
    supervisor.child_identities(supervisor.identity(psutil.Process()))
    with (COURSE/'outputs/phase2-pilots-20261015/compute.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        write_json(prepared/'activation-consumed.json',dict(scope=SCOPE,manifest_sha256=digest(prepared/'manifest.json'),authorized_at=now.isoformat(),expires_at=cutoff.isoformat(),instruction=instruction))
        ledger=prepared/'ledger';ledger.mkdir();write_json(ledger/'plan.json',dict(research_memo='video-clarification/'+str(PROTOCOL.relative_to(ROOT)),research_memo_sha256=digest(PROTOCOL),
                   session_max_seconds=600,aggregate_heavy_process_wall_seconds=600,sampled_process_tree_memory_bytes=3000000000,cpu_threads=2))
        supervisor.save(ledger/'state.json',dict(status='idle',active_stage=None,plan_sha256=digest(ledger/'plan.json'),heavy_process_wall_seconds_used=180.,stage_receipts=[dict(kind='conservative_setup_QA',wall_seconds=180.)]))
        os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2',PYTHONDONTWRITEBYTECODE='1')
        began=time.monotonic();ending=dict(status='execution_incomplete',synthetic=m['synthetic'],sgd_updates=0,encoder_localizer_calls=0,development_scored=False,confirmation_scored=False)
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
    from clarify_video.intent_readout import solve
    import numpy as np
    permitted_output(output);output.mkdir(parents=True,exist_ok=False)
    features={'synthetic':np.array([[1.,0.],[0.,1.]]) if scenario!='identical' else np.ones((2,2))}
    cases=[dict(source='synthetic',response='earlier',target_index=0,negative_indices=[1]),dict(source='synthetic',response='later',target_index=1,negative_indices=[0])]
    value=solve(features,cases,answer_zeroed=scenario=='anchor',time_limit=0. if scenario=='timeout' else 60.)
    write_json(output/'result.json',value);return value


def main():
    p=argparse.ArgumentParser(description=__doc__)
    if '--worker' in sys.argv:
        p.add_argument('--worker',action='store_true');p.add_argument('--output',required=True,type=Path);p.add_argument('--stop-at',required=True,type=float)
        a=p.parse_args();worker(a.output.resolve(),a.stop_at);return
    sub=p.add_subparsers(dest='command',required=True)
    q=sub.add_parser('prepare');q.add_argument('--output',required=True,type=Path);q.add_argument('--parent',type=Path,default=PARENT)
    q=sub.add_parser('fixture');q.add_argument('--output',required=True,type=Path);q.add_argument('--scenario',choices=['feasible','anchor','identical','timeout'],required=True)
    for command in ['execute','verify']:
        q=sub.add_parser(command);q.add_argument('--prepared',required=True,type=Path)
        if command=='execute':q.add_argument('--instruction',required=True)
    a=p.parse_args()
    if a.command=='prepare':value=prepare(a.output.resolve(),a.parent.resolve())
    elif a.command=='fixture':value=fixture(a.output.resolve(),a.scenario)
    elif a.command=='execute':value=execute(a.prepared.resolve(),a.instruction)
    else:value=verify(a.prepared.resolve())
    print(json.dumps(value,indent=2))
    if a.command=='execute' and value['status']!='complete':raise SystemExit(1)


if __name__=='__main__':main()
