"""No-update TRAIN checkpoint/logit diagnosis after a failed fixed capacity gate."""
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
from run_intent_span_study import verify as verify_parent
from clarify_video.intent_candidate_audit import validate
from clarify_video.intent_span_bank import make_bank,bank_digest
from clarify_video.intent_loss_analysis import analyze

SCOPE='video-intent-train-no-update-loss-v1'
PROTOCOL=ROOT/'docs/intent-loss-diagnostic-20261025.md'
PARENT=ROOT/'outputs/intent-span-capacity-main-20261025'
INPUTS=['method-inputs.json','training-supervision.json',*[f'cache-{i}.npz' for i in range(4)],
        *[arm+suffix for arm in ['anchor','feedback'] for suffix in ['-final.pt','-expected.json']]]


def manifest_at(prepared):
    permitted_output(prepared)
    if load_json(prepared/'source-freeze.json')['manifest_sha256']!=digest(prepared/'manifest.json'):raise ValueError('Frozen loss manifest changed')
    m=load_json(prepared/'manifest.json')
    if m['scope']!=SCOPE or m['seconds_cap']!=120 or m['project_root']!=str(ROOT):raise ValueError('Loss scope/cap differs')
    if set(m['input_sha256'])!={str(prepared/'inputs'/name) for name in INPUTS}:raise ValueError('Only copied selected TRAIN inputs allowed')
    return m


def dataset(prepared,m):
    check_bindings({**m['source_sha256'],**m['input_sha256']})
    inputs,labels=load_json(prepared/'inputs/method-inputs.json'),load_json(prepared/'inputs/training-supervision.json')
    validate(inputs,labels,m['source_order'])
    if len(m['source_order'])!=4:raise ValueError('Same four TRAIN sources required')
    return inputs,labels


def prepare(output,parent):
    import psutil
    permitted_output(output);permitted_output(parent)
    if output.exists():raise ValueError('Fresh loss diagnostic output required')
    verify_parent(parent)
    pm=load_json(parent/'manifest.json')
    if pm['stage']!='capacity':raise ValueError('Complete fixed selector-capacity parent required')
    output.mkdir(parents=True);copied=output/'inputs';copied.mkdir()
    origins={str(parent/'method-inputs.json'):'method-inputs.json',str(parent/'training-supervision.json'):'training-supervision.json'}
    for i,source in enumerate(pm['source_order']):
        row=next(r for r in pm['cache_rows'] if r['source_video_id']==source)
        origins[row['cache_path']]=f'cache-{i}.npz'
    for arm in ['anchor','feedback']:
        origins[str(parent/'experiment'/f'{arm}-final.pt')]=arm+'-final.pt'
        origins[str(parent/'experiment'/f'{arm}-epoch-200.json')]=arm+'-expected.json'
    for old,name in origins.items():shutil.copyfile(old,copied/name)
    source_files=[Path(__file__).resolve(),PROTOCOL,ROOT/'tests/e2e_intent_loss_diagnostic.py',
                  ROOT/'scripts/run_intent_candidate_audit.py',ROOT/'scripts/run_intent_span_study.py',ROOT/'scripts/preflight_intent_audit.py',
                  ROOT/'requirements.lock.txt',*[ROOT/'src/clarify_video'/(name+'.py') for name in ['__init__','intent_loss_analysis',
                    'intent_span_bank','intent_span_model','intent_candidate_audit','intent_diagnostic_analysis','feedback_protocol','metrics','scoped_supervision']]]
    provenance={old:digest(old) for old in origins}
    provenance.update({str(parent/name):digest(parent/name) for name in ['manifest.json','source-freeze.json','ending.json','experiment/result.json']})
    m=dict(scope=SCOPE,project_root=str(ROOT),synthetic=pm['synthetic'],source_order=pm['source_order'],seconds_cap=120,
           source_sha256={str(p):digest(p) for p in source_files},input_sha256={str(copied/name):digest(copied/name) for name in INPUTS},
           parent_provenance_sha256=provenance,worker_versions=pm['worker_versions'],supervisor_versions=dict(python=sys.version.split()[0],psutil=psutil.__version__),
           hard_stop_at=(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat(),selector_forwards=16,optimizer_updates=0,
           cpu_threads=2,sampled_memory_bytes=3000000000,min_free_disk_bytes=5000000000)
    write_json(output/'manifest.json',m);write_json(output/'source-freeze.json',dict(manifest_sha256=digest(output/'manifest.json')))
    dataset(output,m)
    return dict(status='prepared',synthetic=m['synthetic'],manifest_sha256=digest(output/'manifest.json'),hard_stop_at=m['hard_stop_at'])


def reconstruct(prepared,m):
    inputs,labels=dataset(prepared,m);result=load_json(prepared/'experiment/result.json')
    if (result['selector_forwards']!=16 or result['optimizer_updates']!=0 or result['encoder_localizer_calls']!=0
            or not result['predictions_exact'] or not result['checkpoint_states_unchanged']):raise ValueError('Complete no-update reproduction required')
    if set(result['logits'])!={'anchor','feedback'} or set(result['episodes'])!={'anchor','feedback'}:raise ValueError('Both frozen arms required')
    for arm in ['anchor','feedback']:
        if set(result['logits'][arm])!=set(inputs) or set(result['episodes'][arm])!=set(inputs):raise ValueError('All eight episodes retained')
        expected=load_json(prepared/'inputs'/(arm+'-expected.json'))['clean']
        for episode,item in inputs.items():
            bank=make_bank(item['duration'],item['candidates'])
            row=analyze(result['logits'][arm][episode],bank,labels[episode]['target'])
            row['bank_sha256']=bank_digest(bank)
            if row!=result['episodes'][arm][episode]:raise ValueError('Cached full-logit loss reconstruction differs')
            selected=row['selected_index'];c=bank[selected]
            if dict(start=c['start'],end=c['end'],score=result['logits'][arm][episode][selected])!=expected[episode]:raise ValueError('Frozen selected prediction differs')
    return dict(status='verified',selector_forwards=16,optimizer_updates=0,episodes_per_arm=8)


def verify(prepared):
    m=manifest_at(prepared);verified=reconstruct(prepared,m)
    ending=load_json(prepared/'ending.json');state=load_json(prepared/'ledger/state.json')
    if (ending['status']!='complete' or ending['result_sha256']!=digest(prepared/'experiment/result.json')
            or ending['ledger_sha256']!=digest(prepared/'ledger/state.json') or state['status']!='idle' or state['active_stage'] is not None
            or abs(sum(r['wall_seconds'] for r in state['stage_receipts'])-ending['charged_seconds'])>1e-6
            or state['heavy_process_wall_seconds_used']!=ending['charged_seconds'] or ending['charged_seconds']>120):raise ValueError('Loss stage ending/ledger differs')
    check_bindings(m['parent_provenance_sha256']);return verified


def worker(output,stop_at):
    permitted_output(output);cfg=load_json(output/'config.json');prepared=Path(cfg['prepared']);permitted_output(prepared)
    check_bindings({str(prepared/'manifest.json'):cfg['manifest_sha256'],str(prepared/'activation-consumed.json'):cfg['activation_sha256']})
    m=manifest_at(prepared);allowed={Path(p) for p in m['input_sha256']}|{prepared/name for name in ['manifest.json','source-freeze.json','activation-consumed.json']}
    def boundary(event,args):
        if event in ['socket.connect','socket.bind']:raise PermissionError('Loss diagnosis forbids network')
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if 'Confidential' in path.parts:raise PermissionError('Restricted path')
            if path.is_relative_to(ROOT/'outputs') and path not in allowed and not path.is_relative_to(output):raise PermissionError('Only copied TRAIN diagnostic inputs allowed')
            if any(path.is_relative_to(ROOT/name) for name in ['data','.cache','vendor']):raise PermissionError('No raw media/encoder/pretrained access')
    sys.addaudithook(boundary)
    inputs,labels=dataset(prepared,m)
    import importlib.metadata
    for name,value in m['worker_versions'].items():
        if importlib.metadata.version(name)!=value:raise ValueError('Worker version differs: '+name)
    import numpy as np
    import torch
    from clarify_video.intent_span_model import SpanSelector,candidate_features,state_digest
    torch.set_num_threads(2);torch.set_num_interop_threads(2)
    features={};banks={}
    for i,source in enumerate(m['source_order']):
        item=next(v for v in inputs.values() if v['source_video_id']==source)
        with np.load(prepared/'inputs'/f'cache-{i}.npz',allow_pickle=False) as data:
            banks[source],features[source]=candidate_features(item,torch.from_numpy(data['video'].copy()),torch.from_numpy(data['text'].copy()))
    result=dict(status='complete',selector_forwards=0,optimizer_updates=0,encoder_localizer_calls=0,predictions_exact=True,
                checkpoint_states_unchanged=True,episodes={},logits={},development_scored=False,confirmation_scored=False)
    with torch.no_grad():
        for arm in ['anchor','feedback']:
            checkpoint=torch.load(prepared/'inputs'/(arm+'-final.pt'),map_location='cpu',weights_only=True)
            model=SpanSelector(checkpoint['dimension'],answer_zeroed=arm=='anchor');model.load_state_dict(checkpoint['state']);model.requires_grad_(False);model.eval()
            before=state_digest(model.state_dict());expected=load_json(prepared/'inputs'/(arm+'-expected.json'))['clean']
            result['episodes'][arm]={};result['logits'][arm]={}
            for episode,item in inputs.items():
                if time.time()>=stop_at:raise InterruptedError('Loss diagnosis cutoff')
                logits=model(features[item['source_video_id']],item['response']).tolist();result['selector_forwards']+=1
                bank=banks[item['source_video_id']];row=analyze(logits,bank,labels[episode]['target']);row['bank_sha256']=bank_digest(bank)
                chosen=bank[row['selected_index']]
                if dict(start=chosen['start'],end=chosen['end'],score=logits[row['selected_index']])!=expected[episode]:raise ValueError('Final checkpoint prediction reproduction differs')
                result['episodes'][arm][episode]=row;result['logits'][arm][episode]=logits
            if before!=state_digest(model.state_dict()):raise ValueError('Diagnostic changed checkpoint parameters')
    write_json(output/'result.json',result)


def execute(prepared,instruction):
    import psutil
    from clarify_video import scoped_supervision as supervisor
    m=manifest_at(prepared)
    if (prepared/'activation-consumed.json').exists():raise ValueError('Loss activation consumed; no replay')
    now=datetime.now(timezone.utc);cutoff=datetime.fromisoformat(m['hard_stop_at'])
    if cutoff.tzinfo is None or not now+timedelta(seconds=60)<cutoff<=now+timedelta(minutes=10) or not instruction.strip():raise ValueError('Current finite cutoff/instruction required')
    if shutil.disk_usage(prepared).free<5000000000:raise ValueError('Disk reserve')
    dataset(prepared,m);check_bindings(m['parent_provenance_sha256'])
    if m['supervisor_versions']!=dict(python=sys.version.split()[0],psutil=psutil.__version__):raise ValueError('Supervisor runtime differs')
    supervisor.child_identities(supervisor.identity(psutil.Process()))
    with (COURSE/'outputs/phase2-pilots-20261015/compute.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        write_json(prepared/'activation-consumed.json',dict(scope=SCOPE,manifest_sha256=digest(prepared/'manifest.json'),authorized_at=now.isoformat(),expires_at=cutoff.isoformat(),instruction=instruction))
        ledger=prepared/'ledger';ledger.mkdir()
        write_json(ledger/'plan.json',dict(research_memo='video-clarification/'+str(PROTOCOL.relative_to(ROOT)),research_memo_sha256=digest(PROTOCOL),session_max_seconds=120,
                   aggregate_heavy_process_wall_seconds=120,sampled_process_tree_memory_bytes=3000000000,cpu_threads=2))
        supervisor.save(ledger/'state.json',dict(status='idle',active_stage=None,plan_sha256=digest(ledger/'plan.json'),heavy_process_wall_seconds_used=60.,stage_receipts=[dict(kind='conservative_setup_QA',wall_seconds=60.)]))
        os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2',PYTHONDONTWRITEBYTECODE='1')
        began=time.monotonic();ending=dict(status='execution_incomplete',synthetic=m['synthetic'],selector_forwards=0,optimizer_updates=0,encoder_localizer_calls=0,development_scored=False,confirmation_scored=False)
        try:
            receipt=supervisor.run_stage(prepared/'experiment',dict(worker_script=str(Path(__file__).resolve()),qa=m['synthetic'],source_sha256=m['source_sha256'],prepared=str(prepared),
                       manifest_sha256=digest(prepared/'manifest.json'),activation_sha256=digest(prepared/'activation-consumed.json')),min(30.,cutoff.timestamp()-time.time()-30.),ROOT/'.venv/bin/python',COURSE,ledger)
            ending['control']=receipt;check_bindings({**m['source_sha256'],**m['input_sha256'],**m['parent_provenance_sha256']})
            if receipt['status']=='complete':
                ending['verification']=reconstruct(prepared,m);ending.update(status='complete',selector_forwards=16,result_sha256=digest(prepared/'experiment/result.json'))
        except Exception as error:ending.update(status='execution_incomplete',error=dict(type=type(error).__name__,reason=str(error)))
        finally:
            state=load_json(ledger/'state.json');worker_charge=state['heavy_process_wall_seconds_used']-60.
            overhead=max(30.,time.monotonic()-began-worker_charge);state['stage_receipts'].append(dict(kind='controller_and_reporting',wall_seconds=overhead));state['heavy_process_wall_seconds_used']+=overhead;supervisor.save(ledger/'state.json',state)
        ending.update(charged_seconds=state['heavy_process_wall_seconds_used'],ledger_sha256=digest(ledger/'state.json'))
        if ending['charged_seconds']>120 or time.time()>=cutoff.timestamp():ending['status']='execution_incomplete'
        write_json(prepared/'ending.json',ending);return ending


def fixture(output):
    permitted_output(output);output.mkdir(parents=True,exist_ok=False)
    bank=[dict(start=0.,end=2.+i*.01) for i in range(63)]+[dict(start=8.,end=10.)]
    result=analyze([0.]*63+[1e-6],bank,[0.,2.]);write_json(output/'result.json',result);return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    if '--worker' in sys.argv:
        p.add_argument('--worker',action='store_true');p.add_argument('--output',required=True,type=Path);p.add_argument('--stop-at',required=True,type=float)
        args=p.parse_args();worker(args.output.resolve(),args.stop_at);return
    sub=p.add_subparsers(dest='command',required=True)
    q=sub.add_parser('prepare');q.add_argument('--output',required=True,type=Path);q.add_argument('--parent',type=Path,default=PARENT)
    q=sub.add_parser('fixture');q.add_argument('--output',required=True,type=Path)
    for command in ['execute','verify']:
        q=sub.add_parser(command);q.add_argument('--prepared',required=True,type=Path)
        if command=='execute':q.add_argument('--instruction',required=True)
    args=p.parse_args()
    if args.command=='prepare':result=prepare(args.output.resolve(),args.parent.resolve())
    elif args.command=='fixture':result=fixture(args.output.resolve())
    elif args.command=='execute':result=execute(args.prepared.resolve(),args.instruction)
    else:result=verify(args.prepared.resolve())
    print(json.dumps(result,indent=2))
    if args.command=='execute' and result['status']!='complete':raise SystemExit(1)


if __name__=='__main__':main()
