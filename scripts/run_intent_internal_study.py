"""One source-disjoint internal TRAIN comparison with certificates and a prediction-before-label lock."""
import argparse
from collections import Counter
from datetime import datetime,timedelta,timezone
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1];COURSE=ROOT.parent
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from preflight_intent_audit import digest,load_json,write_json
from run_intent_candidate_audit import check_bindings,permitted_output
from clarify_video.intent_candidate_audit import validate
from clarify_video.intent_internal_analysis import split_sources,validate_methods,score_locked,METHODS

RESPONSES=['earlier','later','overlap']
LEARNERS=['primary','answer_blind','geometry']
PROTOCOL=ROOT/'docs/intent-internal-study-20261025.md'
SCOPE='video-intent-internal-train-generalization-v1'
FIXED=dict(seconds_cap=1800,cpu_threads=2,sampled_memory_bytes=3000000000,min_free_disk_bytes=5000000000,
           feature_seconds=180,fit_seconds=300,optimization_seconds=210,score_seconds=120)


def source_bindings():
    native=list((ROOT/'.venv/lib/python3.12/site-packages/scipy/optimize').glob('_lbfgsb*.so'))
    if len(native)!=1:raise ValueError('Exact installed L-BFGS-B native library required')
    paths=[Path(__file__).resolve(),ROOT/'scripts/prepare_intent_internal_study.py',PROTOCOL,
           ROOT/'scripts/preflight_intent_audit.py',ROOT/'scripts/run_intent_candidate_audit.py',ROOT/'scripts/run_intent_span_study.py',ROOT/'scripts/run_intent_convex_objective.py',
           ROOT/'requirements.lock.txt',ROOT/'requirements-readout.lock.txt',*native,
           *[ROOT/'tests'/name for name in ['e2e_intent_internal_study.py','e2e_internal_inputs.py','e2e_internal_features.py','e2e_internal_optimizer_math.py']],
           *[ROOT/'src/clarify_video'/(name+'.py') for name in ['__init__','intent_internal_analysis','intent_internal_features','intent_internal_optimizer',
              'intent_span_model','intent_span_bank','intent_candidate_audit','intent_diagnostic_analysis','feedback_protocol','metrics','scoped_supervision']]]
    return {str(p):digest(p) for p in paths}


def freeze(prepared,descriptor):
    import psutil
    if not descriptor['synthetic']:
        from run_intent_convex_objective import verify as verify_capacity
        capacity=ROOT/'outputs/intent-convex-objective-main-20261025'
        checked=verify_capacity(capacity)
        if checked['classification']!='adequately_optimized_endpoint_with_complete_train_pairs' or checked['source_pairs']!=4:
            raise ValueError('Verified original-objective capacity is required before this new study')
        if load_json(capacity/'manifest.json')['source_order']!=descriptor['representation_sources']:
            raise ValueError('Capacity proof and representation sources differ')
        descriptor['parent_provenance_sha256'].update({str(capacity/name):digest(capacity/name) for name in ['manifest.json','source-freeze.json','ending.json','experiment/result.json']})
    inputs=prepared/'inputs'
    train={str(inputs/name):digest(inputs/name) for name in ['method-inputs.json','fit-supervision.json','crop-controls.json','split.json']}
    train.update({r['cache_path']:r['cache_sha256'] for r in descriptor['cache_rows']})
    train.update({descriptor['representation_path']:descriptor['representation_sha256'],descriptor['projection_path']:descriptor['projection_sha256']})
    score={str(inputs/name):digest(inputs/name) for name in ['holdout-method-inputs.json','holdout-supervision.json','split.json']}
    m=dict(**descriptor,scope=SCOPE,project_root=str(ROOT),**FIXED,train_input_sha256=train,score_input_sha256=score,
           source_sha256=source_bindings(),worker_versions=dict(numpy='2.5.3',scipy='1.18.1',torch='2.14.0'),
           supervisor_versions=dict(python=sys.version.split()[0],psutil=psutil.__version__),
           hard_stop_at=(datetime.now(timezone.utc)+timedelta(minutes=35)).isoformat())
    write_json(prepared/'manifest.json',m);write_json(prepared/'source-freeze.json',dict(manifest_sha256=digest(prepared/'manifest.json')))
    dataset(prepared,m,'training')
    return dict(status='prepared',synthetic=m['synthetic'],fit_sources=70,holdout_sources=24,
                manifest_sha256=digest(prepared/'manifest.json'),hard_stop_at=m['hard_stop_at'])


def manifest_at(prepared):
    permitted_output(prepared)
    if load_json(prepared/'source-freeze.json')['manifest_sha256']!=digest(prepared/'manifest.json'):raise ValueError('Frozen internal-study manifest differs')
    m=load_json(prepared/'manifest.json')
    if m['scope']!=SCOPE or m['project_root']!=str(ROOT) or any(m[k]!=v for k,v in FIXED.items()):raise ValueError('Fixed internal scope/budget differs')
    if not m['synthetic'] and m['scenario']!='production':raise ValueError('Failure injection is synthetic-only')
    if split_sources(m['source_order'],m['representation_sources'])!=m['split']:raise ValueError('Frozen source split differs')
    expected_train={str(prepared/'inputs'/name) for name in ['method-inputs.json','fit-supervision.json','crop-controls.json','split.json']}
    expected_train.update(r['cache_path'] for r in m['cache_rows']);expected_train.update([m['representation_path'],m['projection_path']])
    expected_score={str(prepared/'inputs'/name) for name in ['holdout-method-inputs.json','holdout-supervision.json','split.json']}
    if set(m['train_input_sha256'])!=expected_train or set(m['score_input_sha256'])!=expected_score:
        raise ValueError('Exact separate training/scoring input sets required')
    return m


def dataset(prepared,m,phase):
    check_bindings(m['source_sha256'])
    check_bindings(m['train_input_sha256'] if phase=='training' else m['score_input_sha256'])
    split=load_json(prepared/'inputs/split.json')
    if split!=m['split']:raise ValueError('Source partition changed')
    if phase=='training':
        methods=load_json(prepared/'inputs/method-inputs.json');validate_methods(methods,m['source_order'])
        fit={i:v for i,v in methods.items() if v['source_video_id'] in split['fit']}
        labels=load_json(prepared/'inputs/fit-supervision.json');validate(fit,labels,split['fit'])
        if len(fit)!=140 or len(methods)!=188:raise ValueError('Exact140fit/188total episodes required')
        rows=m['cache_rows']
        if len(rows)!=94 or {r['source_video_id'] for r in rows}!=set(m['source_order']):raise ValueError('Every prescribed cache/source required')
        for row in rows:
            for item in methods.values():
                if item['source_video_id']==row['source_video_id'] and any(item[k]!=row[k] for k in ['vid','qid','query','duration']):raise ValueError('Cache/source/clip/query identity differs')
        return methods,labels
    methods=load_json(prepared/'inputs/holdout-method-inputs.json');labels=load_json(prepared/'inputs/holdout-supervision.json')
    validate(methods,labels,split['holdout'])
    if len(methods)!=48:raise ValueError('All48holdout episodes required')
    return methods,labels


def fit_cases(methods,labels,banks):
    from clarify_video.metrics import temporal_iou
    cases=[]
    for episode,item in methods.items():
        bank=banks[item['source_video_id']]
        positive=[j for j,c in enumerate(bank) if temporal_iou([c['start'],c['end']],labels[episode]['target'])>=.5]
        if not positive:raise ValueError('Uncoverable fitting target; no dropped episodes')
        cases.append(dict(source=item['source_video_id'],response=item['response'],positive_indices=positive))
    return cases


def selected(bank,scores):
    import numpy as np
    values=np.asarray(scores)
    if len(values)!=len(bank) or not np.isfinite(values).all():raise ValueError('Complete finite readout scores required')
    index=int(values.argmax());c=bank[index]
    return dict(start=c['start'],end=c['end'],score=float(values[index]))


def training_worker(prepared,m,output,stop_at):
    import numpy as np
    import torch
    from clarify_video.intent_span_model import SpanSelector,state_digest
    from clarify_video.intent_internal_features import build_features,select_clip
    from clarify_video.intent_internal_optimizer import optimize
    from clarify_video.feedback_protocol import filter_candidate
    methods,labels=dataset(prepared,m,'training');split=m['split']
    try:
        with (prepared/'inputs/holdout-supervision.json').open() as stream:stream.read(1)
    except PermissionError:denied=True
    else:raise RuntimeError('Training worker unexpectedly opened holdout supervision')
    categories={part:dict(Counter(v['response'] for v in methods.values() if v['source_video_id'] in split[part])) for part in ['fit','holdout']}
    if any(set(values)!=set(RESPONSES) for values in categories.values()):
        write_json(output/'result.json',dict(status='complete',outcome='support_incomplete',categories=categories,holdout_labels_refused_before_lock=denied));return
    torch.set_num_threads(2);torch.set_num_interop_threads(2)
    checkpoint=torch.load(m['representation_path'],map_location='cpu',weights_only=True)
    model=SpanSelector(checkpoint['dimension']);model.load_state_dict(checkpoint['state']);model.requires_grad_(False);model.eval();before=state_digest(model.state_dict())
    projection=np.load(m['projection_path'],allow_pickle=False)
    compact={};banks={};clips={};index=[];began=time.monotonic()
    def check():
        import shutil
        if time.time()>=stop_at:raise InterruptedError('Internal study cutoff')
        if shutil.disk_usage(output).free<5000000000:raise RuntimeError('Disk reserve')
    with torch.no_grad():
        for number,row in enumerate(m['cache_rows']):
            check()
            if time.monotonic()-began>180:raise TimeoutError('Fixed feature phase limit')
            source=row['source_video_id'];item=next(v for v in methods.values() if v['source_video_id']==source)
            with np.load(row['cache_path'],allow_pickle=False) as raw:
                video,text=(torch.from_numpy(raw[name].copy()) for name in ['video','text'])
            if len(video)!=row['frames'] or len(text)!=row['tokens'] or video.shape[1]!=(4 if m['synthetic'] else 512):raise ValueError('Bound cache frame/token shape differs')
            feature=build_features(item,video,text,projection,model.hidden)
            if m['synthetic']:
                # The integration fixture uses two prespecified spans, keeping
                # its convex fits analytically simple. Dense-bank feature
                # construction has its own independent process coverage.
                keep=[j for j,c in enumerate(feature['bank']) if [c['start'],c['end']] in [[0.,2.],[8.,10.]]]
                if len(keep)!=2:raise ValueError('Two declared synthetic fixture spans required')
                feature['bank']=[feature['bank'][j] for j in keep]
                for field in ['hidden','geometry','clip_scores']:feature[field]=feature[field][keep]
            bank_path=output/f'bank-{number:04}.json';feature_path=output/f'features-{number:04}.npz'
            write_json(bank_path,feature['bank']);np.savez_compressed(feature_path,hidden=feature['hidden'],geometry=feature['geometry'],clip_scores=feature['clip_scores'])
            compact[source]={key:feature[key] for key in ['hidden','geometry']};banks[source]=feature['bank'];clips[source]=feature['clip_scores']
            index.append(dict(source_video_id=source,feature_path=str(feature_path),feature_sha256=digest(feature_path),bank_path=str(bank_path),bank_sha256=digest(bank_path)))
            write_progress=output/'progress-features.json'
            temporary=write_progress.with_suffix('.tmp')
            temporary.write_text(json.dumps(dict(completed_sources=number+1,prescribed_sources=94))+'\n')
            temporary.replace(write_progress)
    feature_seconds=time.monotonic()-began
    if state_digest(model.state_dict())!=before:raise ValueError('Frozen representation changed')
    write_json(output/'feature-index.json',index)
    fit_methods={i:v for i,v in methods.items() if v['source_video_id'] in split['fit']};cases=fit_cases(fit_methods,labels,banks)
    fits={};model_files={}
    for name in LEARNERS:
        check();started=time.monotonic();field='geometry' if name=='geometry' else 'hidden';channels=1 if name=='answer_blind' else 3
        data={s:compact[s][field] for s in split['fit']}
        result=optimize(data,cases,bound=1000.,channels=channels,max_seconds=210.,maxiter=2000)
        seconds=time.monotonic()-started
        if seconds>300:raise TimeoutError('Fixed per-fit limit')
        result.update(effective_coefficients=channels*data[split['fit'][0]].shape[1],feature_class=field,channels=channels,wall_seconds=seconds)
        path=output/('model-'+name+'.json');write_json(path,result);fits[name]=result;model_files[str(path)]=digest(path)
    adequate=all(row['certificate']['adequate'] for row in fits.values())
    injected=m['synthetic'] and m['scenario']=='certificate_failure'
    record=dict(status='complete',outcome='optimization_incomplete',fit_sources=70,fit_episodes=140,holdout_sources=24,
                fits=fits,categories=categories,feature_seconds=feature_seconds,hidden_forwards=94,
                representation_unchanged=True,holdout_labels_refused_before_lock=denied,injected_certificate_refusal=injected)
    if not adequate or injected:
        write_json(output/'result.json',record);return
    started=time.monotonic();hold={i:v for i,v in methods.items() if v['source_video_id'] in split['holdout']}
    crops=load_json(prepared/'inputs/crop-controls.json');predictions={};swapped={}
    grouped=validate_methods(hold,split['holdout'])
    for precision in ['float64','float32']:
        predictions[precision]={method:{} for method in METHODS};swapped[precision]={}
        for episode,item in hold.items():
            source=item['source_video_id'];bank=banks[source];original=item['candidates'][0]
            cheap=dict(original=original,filter=filter_candidate(item['candidates'],item['shown'],item['response']),
                       crop=crops[episode],clip=select_clip(bank,clips[source],item['shown'],item['response']))
            for name,c in cheap.items():predictions[precision][name][episode]={k:float(c[k]) for k in ['start','end','score']}
            for name in LEARNERS:
                row=fits[name];matrix=compact[source][row['feature_class']].astype(precision);weights=np.asarray(row['weights'],dtype=precision)
                channel=0 if row['channels']==1 else RESPONSES.index(item['response'])
                predictions[precision][name][episode]=selected(bank,matrix@weights[channel])
            pair=grouped[source];other=pair[1] if pair[0]==episode else pair[0]
            weights=np.asarray(fits['primary']['weights'],dtype=precision)
            swapped[precision][episode]=selected(bank,compact[source]['hidden'].astype(precision)@weights[RESPONSES.index(hold[other]['response'])])
        for a,b in grouped.values():
            if predictions[precision]['answer_blind'][a]!=predictions[precision]['answer_blind'][b]:raise ValueError('Common readout is not answer invariant')
            if swapped[precision][a]!=predictions[precision]['primary'][b] or swapped[precision][b]!=predictions[precision]['primary'][a]:raise ValueError('Paired answer swap differs')
    prediction_seconds=time.monotonic()-started
    if prediction_seconds>120:raise TimeoutError('Fixed prediction/scoring limit')
    payload=dict(holdout_sources=split['holdout'],predictions=predictions,swapped=swapped,fit_categories=categories['fit'])
    write_json(output/'locked-predictions.json',payload)
    write_json(output/'prediction-lock.json',dict(prediction_sha256=digest(output/'locked-predictions.json'),model_sha256=model_files,
                feature_index_sha256=digest(output/'feature-index.json'),locked_at=datetime.now(timezone.utc).isoformat(),holdout_supervision_read=False))
    record.update(outcome='predictions_locked',prediction_seconds=prediction_seconds,prediction_lock_sha256=digest(output/'prediction-lock.json'))
    write_json(output/'result.json',record)


def verify_readiness(prepared,m,recompute=True):
    from clarify_video.intent_internal_optimizer import certificate
    import numpy as np
    methods,labels=dataset(prepared,m,'training');split=m['split'];folder=prepared/'training';r=load_json(folder/'result.json')
    if r['status']!='complete' or r['outcome']!='predictions_locked' or not r['holdout_labels_refused_before_lock'] or not r['representation_unchanged']:raise ValueError('Predictions/certificates must lock before holdout labels')
    lock=load_json(folder/'prediction-lock.json')
    if lock['holdout_supervision_read'] is not False or lock['prediction_sha256']!=digest(folder/'locked-predictions.json') or r['prediction_lock_sha256']!=digest(folder/'prediction-lock.json'):
        raise ValueError('Immutable prediction lock differs')
    if set(r['fits'])!=set(LEARNERS):raise ValueError('All three fixed fits required')
    check_bindings(lock['model_sha256'])
    if lock['feature_index_sha256']!=digest(folder/'feature-index.json'):raise ValueError('Feature inventory changed')
    banks={};hidden={};geometry={}
    for row in load_json(folder/'feature-index.json'):
        check_bindings({row['feature_path']:row['feature_sha256'],row['bank_path']:row['bank_sha256']})
        s=row['source_video_id'];banks[s]=load_json(Path(row['bank_path']))
        if s in split['fit']:
            with np.load(row['feature_path'],allow_pickle=False) as a:hidden[s]=a['hidden'].copy();geometry[s]=a['geometry'].copy()
    fit={i:v for i,v in methods.items() if v['source_video_id'] in split['fit']};cases=fit_cases(fit,labels,banks)
    certificates={}
    for name in LEARNERS:
        model=load_json(folder/('model-'+name+'.json'))
        if model!=r['fits'][name] or not model['certificate']['adequate']:raise ValueError('A fixed fit lacks an adequate certificate')
        if recompute:
            cert=certificate(model['weights'],geometry if name=='geometry' else hidden,cases,bound=1000.)
            if cert!=model['certificate']:raise ValueError('Independent fit certificate reconstruction differs')
        certificates[name]=model['certificate']['certified_gap_upper_bound']
    return dict(status='verified_before_holdout',certificate_gaps=certificates,prediction_lock_sha256=digest(folder/'prediction-lock.json'))


def verify_score(prepared,m):
    methods,labels=dataset(prepared,m,'scoring');folder=prepared/'training';lock=load_json(folder/'prediction-lock.json')
    if lock['prediction_sha256']!=digest(folder/'locked-predictions.json'):raise ValueError('Locked predictions changed')
    payload=load_json(folder/'locked-predictions.json');expected=score_locked(payload,methods,labels,payload['fit_categories'])
    if expected!=load_json(prepared/'scoring/result.json'):raise ValueError('Cached paired assessment differs')
    return dict(status='verified',progression=expected['progression'],sources=24,episodes=48)


def worker(output,stop_at):
    permitted_output(output);cfg=load_json(output/'config.json');prepared=Path(cfg['prepared']);permitted_output(prepared)
    check_bindings({str(prepared/'manifest.json'):cfg['manifest_sha256'],str(prepared/'activation-consumed.json'):cfg['activation_sha256']});m=manifest_at(prepared)
    phase=cfg['phase']
    if phase not in ['training','scoring']:raise ValueError('Unknown study phase')
    allowed={Path(p) for p in m['train_input_sha256' if phase=='training' else 'score_input_sha256']}|{prepared/name for name in ['manifest.json','source-freeze.json','activation-consumed.json']}
    if phase=='scoring':
        allowed|={prepared/'training/locked-predictions.json',prepared/'training/prediction-lock.json'}
        check_bindings({str(prepared/'training/prediction-lock.json'):cfg['prediction_lock_sha256'],str(prepared/'training/locked-predictions.json'):cfg['prediction_sha256']})
    def boundary(event,args):
        if event in ['socket.connect','socket.bind']:raise PermissionError('Internal TRAIN study forbids network')
        if phase=='scoring' and event=='import' and args[0].split('.')[0] in ['torch','scipy','clip','ultralytics']:raise PermissionError('Scoring cannot load or fit models')
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if 'Confidential' in path.parts:raise PermissionError('Restricted path')
            if path.is_relative_to(ROOT/'outputs') and path not in allowed and not path.is_relative_to(output):raise PermissionError('Phase refuses labels or unselected/mixed outcomes')
            if any(path.is_relative_to(ROOT/name) for name in ['data','.cache','vendor']):raise PermissionError('No raw media/encoder/pretrained access')
    sys.addaudithook(boundary)
    import importlib.metadata
    for name,value in m['worker_versions'].items():
        if phase=='scoring' and name!='numpy':continue
        if importlib.metadata.version(name)!=value:raise ValueError('Frozen phase runtime differs')
    if phase=='training':training_worker(prepared,m,output,stop_at)
    else:
        methods,labels=dataset(prepared,m,'scoring');payload=load_json(prepared/'training/locked-predictions.json')
        if time.time()>=stop_at:raise InterruptedError('Scoring cutoff')
        write_json(output/'result.json',score_locked(payload,methods,labels,payload['fit_categories']))


def execute(prepared,instruction):
    import psutil
    import shutil
    from clarify_video import scoped_supervision as supervisor
    m=manifest_at(prepared)
    if (prepared/'activation-consumed.json').exists():raise ValueError('Internal study activation consumed; no replay')
    now=datetime.now(timezone.utc);cutoff=datetime.fromisoformat(m['hard_stop_at'])
    if cutoff.tzinfo is None or not now+timedelta(seconds=180)<cutoff<=now+timedelta(minutes=45) or not instruction.strip():raise ValueError('Current finite study window/instruction required')
    if shutil.disk_usage(prepared).free<5000000000:raise ValueError('Disk reserve')
    dataset(prepared,m,'training');check_bindings(m['score_input_sha256']);check_bindings(m['parent_provenance_sha256'])
    if m['supervisor_versions']!=dict(python=sys.version.split()[0],psutil=psutil.__version__):raise ValueError('Supervisor version differs')
    supervisor.child_identities(supervisor.identity(psutil.Process()))
    with (COURSE/'outputs/phase2-pilots-20261015/compute.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        write_json(prepared/'activation-consumed.json',dict(scope=SCOPE,manifest_sha256=digest(prepared/'manifest.json'),authorized_at=now.isoformat(),expires_at=cutoff.isoformat(),instruction=instruction))
        ledger=prepared/'ledger';ledger.mkdir();write_json(ledger/'plan.json',dict(research_memo='video-clarification/'+str(PROTOCOL.relative_to(ROOT)),research_memo_sha256=digest(PROTOCOL),session_max_seconds=1800,
                   aggregate_heavy_process_wall_seconds=1800,sampled_process_tree_memory_bytes=3000000000,cpu_threads=2))
        supervisor.save(ledger/'state.json',dict(status='idle',active_stage=None,plan_sha256=digest(ledger/'plan.json'),heavy_process_wall_seconds_used=300.,stage_receipts=[dict(kind='conservative_setup_QA',wall_seconds=300.)]))
        os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2',PYTHONDONTWRITEBYTECODE='1',CUDA_VISIBLE_DEVICES='-1')
        began=time.monotonic();ending=dict(status='execution_incomplete',synthetic=m['synthetic'],holdout_labels_opened=False,development_scored=False,confirmation_scored=False)
        guard=None
        try:
            guard=subprocess.Popen(['/usr/bin/caffeinate','-i','-w',str(os.getpid())]);created=psutil.Process(guard.pid).create_time()
            write_json(prepared/'sleep-guard.json',dict(pid=guard.pid,created=created))
            recipe=dict(worker_script=str(Path(__file__).resolve()),qa=m['synthetic'],source_sha256=m['source_sha256'],prepared=str(prepared),manifest_sha256=digest(prepared/'manifest.json'),activation_sha256=digest(prepared/'activation-consumed.json'))
            train=supervisor.run_stage(prepared/'training',dict(recipe,phase='training'),min(1260.,cutoff.timestamp()-time.time()-240.),ROOT/'.venv/bin/python',COURSE,ledger)
            ending['training_control']=train
            if train['status']=='complete':
                record=load_json(prepared/'training/result.json')
                if record['outcome']=='predictions_locked':
                    readiness=verify_readiness(prepared,m)
                    write_json(prepared/'fit-readiness.json',readiness)
                    lock_record=load_json(prepared/'training/prediction-lock.json')
                    ending['holdout_labels_opened']=True
                    score=supervisor.run_stage(prepared/'scoring',dict(recipe,phase='scoring',prediction_lock_sha256=digest(prepared/'training/prediction-lock.json'),prediction_sha256=lock_record['prediction_sha256']),
                                              min(120.,cutoff.timestamp()-time.time()-120.),Path(sys.executable),COURSE,ledger)
                    ending['scoring_control']=score
                    if record['prediction_seconds']+score['wall_seconds']>120:raise TimeoutError('Combined prediction/scoring budget exceeded')
                    if score['status']=='complete':
                        ending.update(status='complete',verification=verify_score(prepared,m),result_sha256=digest(prepared/'scoring/result.json'))
                elif record['outcome'] in ['optimization_incomplete','support_incomplete']:
                    ending['status']=record['outcome']
            check_bindings({**m['source_sha256'],**m['train_input_sha256'],**m['score_input_sha256'],**m['parent_provenance_sha256']})
        except Exception as error:ending.update(status='execution_incomplete',error=dict(type=type(error).__name__,reason=str(error)))
        finally:
            state=load_json(ledger/'state.json');worker_charge=state['heavy_process_wall_seconds_used']-300.
            if guard is not None and guard.poll() is None:
                if abs(psutil.Process(guard.pid).create_time()-created)>=.01:raise RuntimeError('Sleep guard identity changed; do not signal')
                guard.terminate();guard.wait(timeout=3)
            overhead=max(120.,time.monotonic()-began-worker_charge);state['stage_receipts'].append(dict(kind='controller_and_reporting',wall_seconds=overhead));state['heavy_process_wall_seconds_used']+=overhead
            supervisor.save(ledger/'state.json',state)
        ending.update(charged_seconds=state['heavy_process_wall_seconds_used'],ledger_sha256=digest(ledger/'state.json'))
        if ending['charged_seconds']>1800 or time.time()>=cutoff.timestamp():ending['status']='execution_incomplete'
        write_json(prepared/'ending.json',ending);return ending


def verify(prepared):
    m=manifest_at(prepared);verify_readiness(prepared,m);value=verify_score(prepared,m);e=load_json(prepared/'ending.json');s=load_json(prepared/'ledger/state.json')
    if (e['status']!='complete' or e['result_sha256']!=digest(prepared/'scoring/result.json') or e['ledger_sha256']!=digest(prepared/'ledger/state.json')
            or s['status']!='idle' or s['active_stage'] is not None or s['heavy_process_wall_seconds_used']!=e['charged_seconds']
            or abs(sum(r['wall_seconds'] for r in s['stage_receipts'])-e['charged_seconds'])>1e-6 or e['charged_seconds']>1800):raise ValueError('Completed study ending/ledger differs')
    check_bindings(m['parent_provenance_sha256']);return value


def gate_fixture(output,scenario):
    permitted_output(output);output.mkdir(parents=True,exist_ok=False);inputs={};labels={};sources=[];original={};truth={};wrong={}
    for n in range(24):
        source='synthetic-hold-'+str(n);sources.append(source);shown=[0.,2.] if n%2==0 else [8.,10.]
        candidates=[dict(start=shown[0],end=shown[1],score=.9-r*.01,rank=r+1) for r in range(10)]
        for j,target in enumerate([[0.,2.],[8.,10.]]):
            from clarify_video.feedback_protocol import relation
            episode=source+':'+str(j);inputs[episode]=dict(source_video_id=source,vid=source+'_0_12',qid=1,query='synthetic',duration=12.,shown=shown,candidates=candidates,response=relation(target,shown))
            labels[episode]=dict(source_video_id=source,split='train',target=target)
            original[episode]=dict(start=shown[0],end=shown[1],score=1.)
            truth[episode]=dict(start=target[0],end=target[1],score=1.);wrong[episode]=dict(start=4.,end=6.,score=1.)
    predictions={};swapped={}
    for precision in ['float64','float32']:
        count=28 if scenario=='precision_disagreement' and precision=='float32' else 33
        primary={i:truth[i] if k<count else wrong[i] for k,i in enumerate(inputs)}
        predictions[precision]={method:dict(original) for method in METHODS};predictions[precision]['primary']=primary
        swapped[precision]={i:truth[i] if k<(33 if scenario=='gate_fail' else 30) else wrong[i] for k,i in enumerate(inputs)}
    payload=dict(holdout_sources=sources,predictions=predictions,swapped=swapped)
    result=score_locked(payload,inputs,labels,dict(earlier=40,later=40,overlap=60));write_json(output/'result.json',result);return dict(status='synthetic_gate_fixture',progression=result['progression'])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    if '--worker' in sys.argv:
        p.add_argument('--worker',action='store_true');p.add_argument('--output',required=True,type=Path);p.add_argument('--stop-at',required=True,type=float)
        a=p.parse_args();worker(a.output.resolve(),a.stop_at);return
    sub=p.add_subparsers(dest='command',required=True);q=sub.add_parser('prepare');q.add_argument('--output',required=True,type=Path)
    q=sub.add_parser('fixture');q.add_argument('--output',required=True,type=Path);q.add_argument('--scenario',choices=['gate_pass','gate_fail','precision_disagreement','integration','certificate_failure'],required=True);q.add_argument('--representation',type=Path)
    for command in ['execute','verify']:
        q=sub.add_parser(command);q.add_argument('--prepared',required=True,type=Path)
        if command=='execute':q.add_argument('--instruction',required=True)
    a=p.parse_args()
    if a.command=='prepare':
        from prepare_intent_internal_study import prepare_inputs
        value=freeze(a.output.resolve(),prepare_inputs(a.output.resolve()))
    elif a.command=='fixture':
        if a.scenario.startswith('gate_') or a.scenario=='precision_disagreement':value=gate_fixture(a.output.resolve(),a.scenario)
        else:
            from prepare_intent_internal_study import fixture_inputs
            value=freeze(a.output.resolve(),fixture_inputs(a.output.resolve(),a.representation.resolve(),a.scenario))
    elif a.command=='execute':value=execute(a.prepared.resolve(),a.instruction)
    else:value=verify(a.prepared.resolve())
    print(json.dumps(value,indent=2))
    if a.command=='execute' and value['status']!='complete':raise SystemExit(1)


if __name__=='__main__':main()
