"""Immutable numerical-only treatment of two fixed internal-TRAIN endpoints.

No prediction, holdout-label release or scoring entry point exists in this stage.
"""
import argparse
from datetime import datetime,timedelta,timezone
import fcntl
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1];COURSE=ROOT.parent
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from preflight_intent_audit import digest,load_json,write_json
from run_intent_candidate_audit import check_bindings,permitted_output,validate
from run_intent_internal_study import manifest_at as parent_manifest_at,dataset as parent_dataset,fit_cases
from clarify_video.intent_internal_analysis import split_sources,validate_methods

SCOPE='video-intent-internal-newton-v1'
PROTOCOL=ROOT/'docs/intent-internal-newton-20261026.md'
REAL_PARENT=ROOT/'outputs/intent-internal-study-main-20261025'
LEARNERS=['primary','answer_blind']
MODEL_NAMES=[*LEARNERS,'geometry']
FIXED=dict(seconds_cap=1200,setup_QA_debit_seconds=300,worker_seconds_cap=780,report_reserve_seconds=120,
           cpu_threads=2,sampled_memory_bytes=3000000000,min_free_disk_bytes=5000000000,
           fit_episodes=140,fit_wall_seconds=360,optimization_seconds=240,maxiter=200,scoring_enabled=False)
INPUT_NAMES=['method-inputs.json','fit-supervision.json','split.json','feature-index.json',
             *['start-'+name+'.json' for name in MODEL_NAMES]]


def value_hash(value):
    import hashlib
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def source_bindings(parent_manifest):
    libraries=[]
    for folder,pattern in [('numpy/linalg','_umath_linalg*.so'),('numpy/_core','_multiarray_umath*.so')]:
        matches=list((ROOT/'.venv/lib/python3.12/site-packages'/folder).glob(pattern))
        if len(matches)!=1:raise ValueError('Exact installed NumPy numerical library required')
        libraries.extend(matches)
    paths=[Path(__file__).resolve(),PROTOCOL,ROOT/'tests/e2e_intent_newton_stage.py',
           ROOT/'tests/e2e_intent_newton_solver.py',ROOT/'src/clarify_video/intent_internal_newton.py',*libraries]
    return {**parent_manifest['source_sha256'],**{str(p):digest(p) for p in paths}}


def checked_parent(parent):
    permitted_output(parent)
    m=parent_manifest_at(parent)
    if not m['synthetic'] and parent!=REAL_PARENT:raise ValueError('The unique completed real parent is required')
    check_bindings({**m['source_sha256'],**m['train_input_sha256'],**m['score_input_sha256'],**m['input_sha256'],**m['parent_provenance_sha256']})
    ending=load_json(parent/'ending.json');state=load_json(parent/'ledger/state.json')
    control=ending['training_control']
    if (ending['status']!='optimization_incomplete' or ending['holdout_labels_opened'] is not False
            or control['status']!='complete' or not control['cleanup']['clean'] or control['cleanup']['forced']
            or state['status']!='idle' or state['active_stage'] is not None
            or ending['ledger_sha256']!=digest(parent/'ledger/state.json')
            or abs(sum(r['wall_seconds'] for r in state['stage_receipts'])-ending['charged_seconds'])>1e-6
            or state['heavy_process_wall_seconds_used']!=ending['charged_seconds'] or ending['charged_seconds']>m['seconds_cap']):
        raise ValueError('Completed clean optimization-incomplete parent with sealed holdout required')
    if (parent/'scoring').exists() or (parent/'training/prediction-lock.json').exists():
        raise ValueError('Parent must have stopped before prediction/scoring release')
    record=load_json(parent/'training/result.json')
    if (record['status']!='complete' or record['outcome']!='optimization_incomplete'
            or not record['representation_unchanged'] or not record['holdout_labels_refused_before_lock']
            or record['fit_sources']!=70 or record['fit_episodes']!=140 or set(record['fits'])!=set(MODEL_NAMES)):
        raise ValueError('Exact fixed parent fitting endpoints required')
    if not m['synthetic'] and any(record['fits'][name]['certificate']['adequate'] for name in LEARNERS):
        raise ValueError('Only the two incomplete real parent endpoints may be treated')
    if m['synthetic'] and any(record['fits'][name]['certificate']['adequate'] for name in LEARNERS) and not record['injected_certificate_refusal']:
        raise ValueError('Adequate stopped parents are synthetic-refusal fixtures only')
    if not record['fits']['geometry']['certificate']['adequate']:
        raise ValueError('Parent geometry comparator must already certify')
    return m,record


def prepare(parent,output):
    import psutil
    permitted_output(output)
    if output.exists():raise ValueError('Fresh numerical-stage output required; preserve old attempts')
    pm,record=checked_parent(parent)
    if split_sources(pm['source_order'],pm['representation_sources'])!=pm['split'] or len(pm['source_order'])!=94:
        raise ValueError('Exact original94-source index/split required')
    methods,labels=parent_dataset(parent,pm,'training');validate_methods(methods,pm['source_order'])
    fit_sources=pm['split']['fit'];fit_methods={i:v for i,v in methods.items() if v['source_video_id'] in fit_sources}
    validate(fit_methods,labels,fit_sources)
    if len(fit_sources)!=70 or len(fit_methods)!=140:raise ValueError('Exact70source140episode fitting subset required')
    index=load_json(parent/'training/feature-index.json')
    if [row['source_video_id'] for row in index]!=pm['source_order']:
        raise ValueError('Exact parent94-source feature index/order required')
    selected=[]
    for number,row in enumerate(index):
        if row['source_video_id'] not in fit_sources:continue
        feature=Path(row['feature_path']);bank=Path(row['bank_path'])
        if feature!=parent/'training'/f'features-{number:04}.npz' or bank!=parent/'training'/f'bank-{number:04}.json':
            raise ValueError('Only strict parent fitting feature/bank paths allowed')
        check_bindings({str(feature):row['feature_sha256'],str(bank):row['bank_sha256']});selected.append(row)
    if [row['source_video_id'] for row in selected]!=fit_sources:raise ValueError('Selected fitting feature order differs')
    models={};model_hashes={}
    for name in MODEL_NAMES:
        path=parent/'training'/('model-'+name+'.json');model=load_json(path)
        channels=1 if name=='answer_blind' else 3;dimension=20 if name=='geometry' else 32
        if (model!=record['fits'][name] or model['channels']!=channels or model['feature_class']!=('geometry' if name=='geometry' else 'hidden')
                or model['coefficient_bound']!=1000. or len(model['weights'])!=channels
                or any(len(row)!=dimension or any(not math.isfinite(v) or abs(v)>1000 for v in row) for row in model['weights'])):
            raise ValueError('Unique original endpoint/model metadata differs: '+name)
        models[name]=model;model_hashes[name]=digest(path)
    provenance={**pm['parent_provenance_sha256'],**pm['input_sha256'],**pm['train_input_sha256'],**pm['score_input_sha256']}
    for name in ['manifest.json','source-freeze.json','ending.json','ledger/state.json','training/result.json','training/feature-index.json']:
        provenance[str(parent/name)]=digest(parent/name)
    provenance.update({str(parent/'training'/('model-'+name+'.json')):model_hashes[name] for name in MODEL_NAMES})
    output.mkdir(parents=True);folder=output/'inputs';folder.mkdir()
    for name,value in [('method-inputs.json',fit_methods),('fit-supervision.json',labels),('split.json',pm['split']),('feature-index.json',selected)]:
        write_json(folder/name,value)
    model_paths={}
    for name in MODEL_NAMES:
        path=folder/('start-'+name+'.json')
        with (parent/'training'/('model-'+name+'.json')).open('rb') as source,path.open('xb') as destination:shutil.copyfileobj(source,destination)
        model_paths[name]=str(path)
    inputs={str(folder/name):digest(folder/name) for name in INPUT_NAMES}
    inputs.update({row['feature_path']:row['feature_sha256'] for row in selected});inputs.update({row['bank_path']:row['bank_sha256'] for row in selected})
    m=dict(scope=SCOPE,project_root=str(ROOT),parent=str(parent),synthetic=pm['synthetic'],learners=LEARNERS,
           **FIXED,source_order=pm['source_order'],representation_sources=pm['representation_sources'],split=pm['split'],fit_sources=fit_sources,
           feature_rows=selected,model_paths=model_paths,start_model_sha256=model_hashes,
           start_weights_sha256={name:value_hash(model['weights']) for name,model in models.items()},
           input_sha256=inputs,parent_provenance_sha256=provenance,source_sha256=source_bindings(pm),
           parent_holdout_supervision=str(parent/'inputs/holdout-supervision.json'),parent_holdout_sha256=digest(parent/'inputs/holdout-supervision.json'),
           worker_versions={name:pm['worker_versions'][name] for name in ['numpy','scipy']},
           supervisor_versions=dict(python=sys.version.split()[0],psutil=psutil.__version__),qa_refuse_certificate=False,qa_timeout_phase=None)
    write_json(output/'manifest.json',m);write_json(output/'source-freeze.json',dict(manifest_sha256=digest(output/'manifest.json')))
    dataset(output,m)
    return dict(status='prepared',scope=SCOPE,fit_sources=70,fit_episodes=140,scoring_enabled=False,manifest_sha256=digest(output/'manifest.json'))


def manifest_at(prepared):
    permitted_output(prepared)
    if load_json(prepared/'source-freeze.json')['manifest_sha256']!=digest(prepared/'manifest.json'):raise ValueError('Numerical-stage manifest changed')
    m=load_json(prepared/'manifest.json')
    if (m['scope']!=SCOPE or m['project_root']!=str(ROOT) or m['learners']!=LEARNERS or any(m[k]!=v for k,v in FIXED.items())
            or split_sources(m['source_order'],m['representation_sources'])!=m['split'] or m['fit_sources']!=m['split']['fit']):
        raise ValueError('Fixed numerical stage/split/budget differs')
    if m['qa_timeout_phase'] not in [None,'input_geometry','primary']:raise ValueError('Unknown synthetic timing case')
    if (m['qa_refuse_certificate'] or m['qa_timeout_phase'] is not None) and not m['synthetic']:
        raise ValueError('Certificate/timing admission injection is synthetic-only')
    parent=Path(m['parent']);permitted_output(parent)
    if not m['synthetic'] and parent!=REAL_PARENT:raise ValueError('Original real parent required')
    if m['parent_holdout_supervision']!=str(parent/'inputs/holdout-supervision.json'):raise ValueError('Exact parent holdout-denial path required')
    expected={str(prepared/'inputs'/name) for name in INPUT_NAMES}
    if [r['source_video_id'] for r in m['feature_rows']]!=m['fit_sources']:raise ValueError('Only70 prescribed fitting feature rows allowed')
    for row in m['feature_rows']:
        number=m['source_order'].index(row['source_video_id'])
        if (row['feature_path']!=str(parent/'training'/f'features-{number:04}.npz')
                or row['bank_path']!=str(parent/'training'/f'bank-{number:04}.json')):
            raise ValueError('Strict parent fitting compact paths required')
        expected.update([row['feature_path'],row['bank_path']])
    if set(m['input_sha256'])!=expected:raise ValueError('Only fitting metadata/compact features may reach worker')
    if m['model_paths']!={name:str(prepared/'inputs'/('start-'+name+'.json')) for name in MODEL_NAMES}:
        raise ValueError('Exact normalized start-model paths required')
    return m


def dataset(prepared,m):
    check_bindings({**m['source_sha256'],**m['input_sha256']})
    methods=load_json(prepared/'inputs/method-inputs.json');labels=load_json(prepared/'inputs/fit-supervision.json')
    validate_methods(methods,m['fit_sources']);validate(methods,labels,m['fit_sources'])
    if len(methods)!=140 or len(m['fit_sources'])!=70 or load_json(prepared/'inputs/split.json')!=m['split']:
        raise ValueError('Same70source140episode problem required')
    if load_json(prepared/'inputs/feature-index.json')!=m['feature_rows']:raise ValueError('Normalized fitting feature index differs')
    models={}
    for name in MODEL_NAMES:
        path=Path(m['model_paths'][name]);model=load_json(path)
        if digest(path)!=m['start_model_sha256'][name] or value_hash(model['weights'])!=m['start_weights_sha256'][name]:
            raise ValueError('Unique fixed warmstart or geometry bytes differ')
        models[name]=model
    return methods,labels,models


def fitting_data(prepared,m):
    import numpy as np
    methods,labels,models=dataset(prepared,m);hidden={};geometry={};banks={}
    for row in m['feature_rows']:
        source=row['source_video_id'];banks[source]=load_json(Path(row['bank_path']))
        with np.load(row['feature_path'],allow_pickle=False) as data:
            hidden[source]=data['hidden'].copy();geometry[source]=data['geometry'].copy()
        count=len(banks[source])
        if (hidden[source].shape!=(count,32) or geometry[source].shape!=(count,20) or not 0<count<=2860
                or not np.isfinite(hidden[source]).all() or not np.isfinite(geometry[source]).all()):
            raise ValueError('Frozen fitting bank/feature shape or values differ')
    cases=fit_cases(methods,labels,banks)
    if len(cases)!=140:raise ValueError('Every original fitting positive set required')
    return models,hidden,geometry,cases


def verify_start(model,old_model,features,cases):
    from clarify_video.intent_internal_optimizer import objective_gradient
    expected,_=objective_gradient(old_model['weights'],features,cases)
    values=[old_model['certificate']['float64_objective'],model['initial_objective'],
            model['solvermetadata']['starting_objective'],model['objective_history'][0]]
    if any(not math.isclose(value,expected,rel_tol=1e-13,abs_tol=1e-12) for value in values):
        raise ValueError('Starting objective/history differs from independently evaluated fixed old weights')
    return expected


def phase_progress(output,phase,learner=None,backdate=0.):
    limit=60 if phase=='input_geometry' else 360 if phase=='fit' else 0
    value=dict(phase=phase,learner=learner,limit_seconds=limit,
               started_at=time.time()-backdate,started_monotonic=time.monotonic()-backdate)
    temporary=output/'phase-progress.tmp'
    with temporary.open('w') as stream:
        json.dump(value,stream,allow_nan=False);stream.write('\n');stream.flush();os.fsync(stream.fileno())
    temporary.replace(output/'phase-progress.json')


def phase_stop_reason(output):
    path=output/'phase-progress.json'
    if not path.exists():return None
    value=load_json(path);phase=value['phase']
    if phase=='done':return None
    if phase=='input_geometry':limit=60;reason='input_geometry_wall_limit'
    elif phase=='fit' and value['learner'] in LEARNERS:limit=360;reason='fit_'+value['learner']+'_wall_limit'
    else:return 'invalid_phase_progress'
    now=time.monotonic()
    if value['limit_seconds']!=limit or not math.isfinite(value['started_monotonic']) or value['started_monotonic']>now+1:
        return 'invalid_phase_progress'
    return reason if now-value['started_monotonic']>limit else None


def verify_result(prepared,m):
    from clarify_video.intent_internal_optimizer import certificate
    result=load_json(prepared/'optimization/result.json')
    if (result['status']!='complete' or result['fit_sources']!=70 or result['fit_episodes']!=140
            or result['feature_extractions']!=0 or result['hidden_forwards']!=0 or not result['holdout_labels_refused']
            or not result['geometry_reused'] or set(result['fits'])!=set(LEARNERS)
            or result['scoring_enabled'] is not False or result['holdout_labels_opened'] is not False
            or result['development_scored'] is not False or result['confirmation_scored'] is not False):
        raise ValueError('Complete fitting-only numerical endpoint required')
    models,hidden,geometry,cases=fitting_data(prepared,m)
    geometry_certificate=certificate(models['geometry']['weights'],geometry,cases,bound=1000.)
    if (geometry_certificate!=models['geometry']['certificate'] or geometry_certificate!=result['geometry_certificate']
            or not geometry_certificate['adequate'] or result['geometry_weights_sha256']!=m['start_weights_sha256']['geometry']):
        raise ValueError('Existing geometry comparator/certificate changed')
    adequate=[]
    for name in LEARNERS:
        model=result['fits'][name]
        if model!=load_json(prepared/'optimization'/('model-'+name+'.json')) or model['initial_sha256']!=m['start_weights_sha256'][name]:
            raise ValueError('Fixed warmstart/result model differs')
        verify_start(model,models[name],hidden,cases)
        if model['wall_seconds']>360:raise ValueError('Per-fit wall cap was exceeded')
        cert=certificate(model['weights'],hidden,cases,bound=1000.)
        if cert!=model['certificate'] or bool(model['adequate'])!=cert['adequate']:raise ValueError('Independent new-fit certificate differs')
        adequate.append(cert['adequate'])
    expected='certified_fitting_only' if all(adequate) and not m['qa_refuse_certificate'] else 'optimization_incomplete'
    if result['outcome']!=expected or result['injected_certificate_refusal']!=m['qa_refuse_certificate']:
        raise ValueError('Numerical endpoint cannot substitute for adequate certificates')
    if (prepared/'scoring').exists() or (prepared/'prediction-lock.json').exists() or (prepared/'optimization/prediction-lock.json').exists():
        raise ValueError('Numerical-only stage must never create a scoring release')
    return dict(status='verified',outcome=expected,fit_sources=70,fit_episodes=140,scoring_enabled=False)


def worker(output,stop_at):
    phase_started=time.monotonic()
    permitted_output(output);phase_progress(output,'input_geometry')
    cfg=load_json(output/'config.json');prepared=Path(cfg['prepared']);permitted_output(prepared)
    check_bindings({str(prepared/'manifest.json'):cfg['manifest_sha256'],str(prepared/'activation-consumed.json'):cfg['activation_sha256']})
    m=manifest_at(prepared)
    allowed={Path(p) for p in m['input_sha256']}|{prepared/name for name in ['manifest.json','source-freeze.json','activation-consumed.json']}
    def boundary(event,args):
        if event in ['socket.connect','socket.bind']:raise PermissionError('Numerical-only stage forbids network')
        if event=='import' and args[0].split('.')[0] in ['torch','clip','ultralytics','transformers']:raise PermissionError('No model/encoder framework in numerical worker')
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if 'Confidential' in path.parts:raise PermissionError('Restricted path')
            if path.is_relative_to(ROOT/'outputs') and path not in allowed and not path.is_relative_to(output):
                raise PermissionError('Only selected fitting compact files/new inputs allowed')
            if any(path.is_relative_to(ROOT/name) for name in ['data','.cache','vendor']):raise PermissionError('No raw data/model caches allowed')
    sys.addaudithook(boundary)
    try:
        opened=Path(m['parent_holdout_supervision']).open('rb')
    except PermissionError:denied=True
    else:
        opened.close();raise RuntimeError('Numerical worker unexpectedly opened holdout labels')
    import importlib.metadata
    for name,value in m['worker_versions'].items():
        if importlib.metadata.version(name)!=value:raise ValueError('Frozen numerical runtime differs')
    if m['qa_timeout_phase'] is not None:
        if m['qa_timeout_phase']=='input_geometry':phase_progress(output,'input_geometry',backdate=61.)
        else:phase_progress(output,'fit',learner='primary',backdate=361.)
        time.sleep(10.)
        raise RuntimeError('Synthetic wall timer was not enforced')
    import numpy as np
    from clarify_video.intent_internal_optimizer import certificate,objective_gradient
    from clarify_video.intent_internal_newton import optimize
    models,hidden,geometry,cases=fitting_data(prepared,m)
    geometry_certificate=certificate(models['geometry']['weights'],geometry,cases,bound=1000.)
    if geometry_certificate!=models['geometry']['certificate'] or not geometry_certificate['adequate']:
        raise ValueError('Reused geometry endpoint no longer certifies exactly')
    if time.monotonic()-phase_started>60:raise TimeoutError('Fixed input/geometry reuse check budget exceeded')
    fits={}
    for name in LEARNERS:
        if time.time()>=stop_at or shutil.disk_usage(output).free<5000000000:raise InterruptedError('Numerical stage cutoff/disk reserve')
        phase_progress(output,'fit',learner=name)
        started=time.monotonic();channels=1 if name=='answer_blind' else 3
        initial_objective,_=objective_gradient(models[name]['weights'],hidden,cases)
        result=optimize(hidden,cases,np.asarray(models[name]['weights'],dtype=np.float64),bound=1000.,channels=channels,max_seconds=240.,maxiter=200)
        elapsed=time.monotonic()-started
        if elapsed>360:raise TimeoutError('Fixed fit-plus-certificate360second cap exceeded')
        result.update(initial_sha256=m['start_weights_sha256'][name],initial_objective=initial_objective,
                      channels=channels,feature_class='hidden',wall_seconds=elapsed)
        verify_start(result,models[name],hidden,cases)
        write_json(output/('model-'+name+'.json'),result);fits[name]=result
    phase_progress(output,'done')
    adequate=all(fit['certificate']['adequate'] for fit in fits.values())
    record=dict(status='complete',outcome='certified_fitting_only' if adequate and not m['qa_refuse_certificate'] else 'optimization_incomplete',
                fit_sources=70,fit_episodes=140,holdout_labels_refused=denied,geometry_reused=True,geometry_certificate=geometry_certificate,
                geometry_weights_sha256=m['start_weights_sha256']['geometry'],feature_extractions=0,hidden_forwards=0,
                fits=fits,injected_certificate_refusal=m['qa_refuse_certificate'],holdout_labels_opened=False,
                development_scored=False,confirmation_scored=False,scoring_enabled=False)
    write_json(output/'result.json',record)


def execute(prepared,instruction,hard_stop):
    import psutil
    from clarify_video import scoped_supervision as supervisor
    m=manifest_at(prepared)
    if (prepared/'activation-consumed.json').exists():raise ValueError('Numerical-stage activation consumed; no reset/replay')
    now=datetime.now(timezone.utc);cutoff=datetime.fromisoformat(hard_stop)
    if (cutoff.tzinfo is None or not now+timedelta(seconds=180)<cutoff<=now+timedelta(minutes=25)
            or not instruction.strip()):raise ValueError('Fresh current cutoff within25minutes and instruction required')
    if shutil.disk_usage(prepared).free<5000000000:raise ValueError('Disk reserve')
    dataset(prepared,m);check_bindings(m['parent_provenance_sha256'])
    if m['supervisor_versions']!=dict(python=sys.version.split()[0],psutil=psutil.__version__):raise ValueError('Supervisor runtime differs')
    supervisor.child_identities(supervisor.identity(psutil.Process()))
    with (COURSE/'outputs/phase2-pilots-20261015/compute.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        write_json(prepared/'activation-consumed.json',dict(scope=SCOPE,manifest_sha256=digest(prepared/'manifest.json'),authorized_at=now.isoformat(),
                   expires_at=cutoff.isoformat(),instruction=instruction,seconds_cap=1200))
        ledger=prepared/'ledger';ledger.mkdir()
        write_json(ledger/'plan.json',dict(research_memo='video-clarification/'+str(PROTOCOL.relative_to(ROOT)),research_memo_sha256=digest(PROTOCOL),
                   session_max_seconds=1200,aggregate_heavy_process_wall_seconds=1200,sampled_process_tree_memory_bytes=3000000000,cpu_threads=2))
        supervisor.save(ledger/'state.json',dict(status='idle',active_stage=None,plan_sha256=digest(ledger/'plan.json'),heavy_process_wall_seconds_used=300.,
                        stage_receipts=[dict(kind='conservative_setup_QA',wall_seconds=300.)]))
        os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2',PYTHONDONTWRITEBYTECODE='1',CUDA_VISIBLE_DEVICES='-1')
        began=time.monotonic();guard=None
        ending=dict(status='execution_incomplete',synthetic=m['synthetic'],holdout_labels_opened=False,scoring_enabled=False,
                    feature_extractions=0,hidden_forwards=0,development_scored=False,confirmation_scored=False)
        try:
            guard=subprocess.Popen(['/usr/bin/caffeinate','-i','-w',str(os.getpid())]);created=psutil.Process(guard.pid).create_time()
            write_json(prepared/'sleep-guard.json',dict(pid=guard.pid,created=created))
            receipt=supervisor.run_stage(prepared/'optimization',dict(worker_script=str(Path(__file__).resolve()),qa=m['synthetic'],source_sha256=m['source_sha256'],
                        prepared=str(prepared),manifest_sha256=digest(prepared/'manifest.json'),activation_sha256=digest(prepared/'activation-consumed.json')),
                        min(780.,cutoff.timestamp()-time.time()-120.),ROOT/'.venv/bin/python',COURSE,ledger,
                        stop_check=lambda:phase_stop_reason(prepared/'optimization'))
            ending['optimization_control']=receipt
            if receipt['status']=='complete':
                verified=verify_result(prepared,m);record=load_json(prepared/'optimization/result.json')
                write_json(prepared/'result-lock.json',dict(result_sha256=digest(prepared/'optimization/result.json'),
                           model_sha256={name:digest(prepared/'optimization'/('model-'+name+'.json')) for name in LEARNERS},
                           locked_at=datetime.now(timezone.utc).isoformat(),scoring_enabled=False,holdout_labels_opened=False))
                ending.update(status='complete' if record['outcome']=='certified_fitting_only' else 'optimization_incomplete',
                              verification=verified,result_sha256=digest(prepared/'optimization/result.json'),result_lock_sha256=digest(prepared/'result-lock.json'))
            check_bindings({**m['source_sha256'],**m['input_sha256'],**m['parent_provenance_sha256']})
        except Exception as error:ending.update(status='execution_incomplete',error=dict(type=type(error).__name__,reason=str(error)))
        finally:
            state=load_json(ledger/'state.json');worker_charge=state['heavy_process_wall_seconds_used']-300.
            if guard is not None and guard.poll() is None:
                if abs(psutil.Process(guard.pid).create_time()-created)>=.01:raise RuntimeError('Sleep guard identity changed; do not signal')
                guard.terminate();guard.wait(timeout=3)
            overhead=max(120.,time.monotonic()-began-worker_charge)
            state['stage_receipts'].append(dict(kind='controller_and_reporting',wall_seconds=overhead));state['heavy_process_wall_seconds_used']+=overhead
            supervisor.save(ledger/'state.json',state)
        ending.update(charged_seconds=state['heavy_process_wall_seconds_used'],ledger_sha256=digest(ledger/'state.json'))
        if ending['charged_seconds']>1200 or time.time()>=cutoff.timestamp():ending['status']='execution_incomplete'
        write_json(prepared/'ending.json',ending);return ending


def verify(prepared):
    m=manifest_at(prepared);ending=load_json(prepared/'ending.json');state=load_json(prepared/'ledger/state.json');lock=load_json(prepared/'result-lock.json')
    if (ending['status'] not in ['complete','optimization_incomplete'] or ending['holdout_labels_opened'] is not False or ending['scoring_enabled'] is not False
            or ending['result_sha256']!=digest(prepared/'optimization/result.json') or ending['result_lock_sha256']!=digest(prepared/'result-lock.json')
            or lock['result_sha256']!=ending['result_sha256'] or lock['holdout_labels_opened'] is not False or lock['scoring_enabled'] is not False
            or ending['ledger_sha256']!=digest(prepared/'ledger/state.json') or state['status']!='idle' or state['active_stage'] is not None
            or state['heavy_process_wall_seconds_used']!=ending['charged_seconds'] or ending['charged_seconds']>1200
            or abs(sum(r['wall_seconds'] for r in state['stage_receipts'])-ending['charged_seconds'])>1e-6):raise ValueError('Immutable numerical-stage ending/result/ledger differs')
    if set(lock['model_sha256'])!=set(LEARNERS):raise ValueError('Both fixed model locks required')
    for name,value in lock['model_sha256'].items():check_bindings({str(prepared/'optimization'/('model-'+name+'.json')):value})
    verified=verify_result(prepared,m)
    if (ending['status']=='complete')!=(verified['outcome']=='certified_fitting_only'):raise ValueError('Transport status cannot promote incomplete fitting')
    check_bindings(m['parent_provenance_sha256']);return verified


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    if '--worker' in sys.argv:
        parser.add_argument('--worker',action='store_true');parser.add_argument('--output',required=True,type=Path);parser.add_argument('--stop-at',required=True,type=float)
        args=parser.parse_args();worker(args.output.resolve(),args.stop_at);return
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('prepare');p.add_argument('--parent',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    for command in ['execute','verify']:
        p=sub.add_parser(command);p.add_argument('--prepared',required=True,type=Path)
        if command=='execute':p.add_argument('--instruction',required=True);p.add_argument('--hard-stop-at',required=True)
    args=parser.parse_args()
    if args.command=='prepare':result=prepare(args.parent.resolve(),args.output.resolve())
    elif args.command=='execute':result=execute(args.prepared.resolve(),args.instruction,args.hard_stop_at)
    else:result=verify(args.prepared.resolve())
    print(json.dumps(result,indent=2))
    if args.command=='execute' and result['status']!='complete':raise SystemExit(1)


if __name__=='__main__':main()
