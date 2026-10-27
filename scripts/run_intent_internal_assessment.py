"""One no-fit prediction lock and separately released internal TRAIN assessment."""
import argparse
import ast
from collections import Counter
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
from run_intent_candidate_audit import check_bindings,permitted_output
from clarify_video.intent_internal_analysis import METHODS,score_locked,split_sources,validate_methods
from clarify_video.feedback_protocol import filter_candidate,valid_window

SCOPE='video-intent-internal-assessment-v1'
PROTOCOL=ROOT/'docs/intent-internal-assessment-20261026.md'
LEARNERS=['primary','answer_blind','geometry']
RESPONSES=['earlier','later','overlap']
FIXED=dict(seconds_cap=600,setup_QA_debit_seconds=180,execution_seconds_cap=300,report_reserve_seconds=120,
           prediction_seconds_cap=120,scoring_seconds_cap=60,cpu_threads=2,sampled_memory_bytes=3000000000,
           min_free_disk_bytes=5000000000,episodes=48,fitting_enabled=False)


def value_hash(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def claim_path(manifest_sha256):
    if len(manifest_sha256)!=64 or any(c not in '0123456789abcdef' for c in manifest_sha256):raise ValueError('Exact numerical manifest digest required')
    return ROOT/'outputs/intent-assessment-claims-20261026'/(manifest_sha256+'.json')


def cached_control_equivalence():
    names={'RESPONSES','BANK_FIELDS','_validate_bank','select_clip'};forms=[]
    for path in [ROOT/'src/clarify_video/intent_internal_features.py',ROOT/'src/clarify_video/intent_cached_controls.py']:
        found={}
        for node in ast.parse(path.read_text()).body:
            name=node.name if isinstance(node,ast.FunctionDef) else node.targets[0].id if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) else None
            if name in names:found[name]=ast.dump(node,include_attributes=False)
        if set(found)!=names:raise ValueError('Exact frozen pure-control nodes required')
        forms.append(found)
    if forms[0]!=forms[1]:raise ValueError('Cached CLIP control differs from frozen original')
    return value_hash(forms[0])


def source_bindings(numerical_manifest):
    paths=[Path(__file__).resolve(),PROTOCOL,ROOT/'tests/e2e_intent_internal_assessment.py',
           ROOT/'scripts/preflight_intent_audit.py',ROOT/'scripts/run_intent_candidate_audit.py',ROOT/'scripts/run_intent_newton_stage.py',
           *[ROOT/'src/clarify_video'/(name+'.py') for name in ['__init__','intent_cached_controls','intent_internal_features',
             'intent_internal_analysis','intent_candidate_audit','intent_diagnostic_analysis','feedback_protocol','metrics','scoped_supervision']]]
    return {**numerical_manifest['source_sha256'],**{str(path):digest(path) for path in paths}}


def checked_numerical(numerical):
    from run_intent_newton_stage import manifest_at,verify
    permitted_output(numerical);verified=verify(numerical);m=manifest_at(numerical)
    ending=load_json(numerical/'ending.json');control=ending['optimization_control']
    if (verified['outcome']!='certified_fitting_only' or ending['status']!='complete'
            or not control['cleanup']['clean'] or control['cleanup']['forced'] or ending['holdout_labels_opened'] is not False):
        raise ValueError('Clean certified final numerical endpoints required before assessment')
    return m,verified


def prepare(numerical,output):
    import psutil
    from run_intent_internal_study import manifest_at as original_manifest
    permitted_output(numerical);permitted_output(output)
    if output.exists():raise ValueError('Fresh assessment output required; preserve existing attempts')
    if claim_path(digest(numerical/'manifest.json')).exists():raise ValueError('This numerical family already released its assessment; no fresh predictions')
    nm,verified=checked_numerical(numerical);parent=Path(nm['parent']);pm=original_manifest(parent)
    if nm['source_order']!=pm['source_order'] or nm['split']!=pm['split']:
        raise ValueError('Unchanged original94source70/24split required')
    hold=pm['split']['holdout'];all_methods=load_json(parent/'inputs/method-inputs.json')
    validate_methods(all_methods,pm['source_order'])
    methods={i:v for i,v in all_methods.items() if v['source_video_id'] in hold};validate_methods(methods,hold)
    if len(methods)!=48:raise ValueError('All48 target-free holdout episodes required')
    crops_all=load_json(parent/'inputs/crop-controls.json');crops={i:crops_all[i] for i in methods}
    label_path=parent/'inputs/holdout-supervision.json';label_sha=digest(label_path)
    if label_sha!=pm['score_input_sha256'][str(label_path)]:raise ValueError('Original sealed label bytes changed')
    original_record=load_json(parent/'training/result.json');fit_categories=original_record['categories']['fit']
    index=load_json(parent/'training/feature-index.json')
    if [r['source_video_id'] for r in index]!=pm['source_order']:raise ValueError('Original feature index changed')
    rows=[];origins={};model_origins={}
    for number,row in enumerate(index):
        source=row['source_video_id']
        if source not in hold:continue
        feature=parent/'training'/f'features-{number:04}.npz';bank=parent/'training'/f'bank-{number:04}.json'
        if row['feature_path']!=str(feature) or row['bank_path']!=str(bank):raise ValueError('Strict original compact feature/bank paths required')
        check_bindings({str(feature):row['feature_sha256'],str(bank):row['bank_sha256']})
        item=next(v for v in methods.values() if v['source_video_id']==source)
        cache=next(v for v in pm['cache_rows'] if v['source_video_id']==source)
        if any(cache[k]!=item[k] for k in ['vid','qid','query','duration']):raise ValueError('Compact source/clip/query identity differs')
        rows.append(dict(source_video_id=source,original_index=number,**{k:item[k] for k in ['vid','qid','query','duration']},
                         feature_path=str(output/'inputs'/feature.name),feature_sha256=row['feature_sha256'],
                         bank_path=str(output/'inputs'/bank.name),bank_sha256=row['bank_sha256']))
        origins[str(feature)]=output/'inputs'/feature.name;origins[str(bank)]=output/'inputs'/bank.name
    if [r['source_video_id'] for r in rows]!=hold:raise ValueError('Only exact24holdout compact pairs required')
    for name in LEARNERS:
        path=(parent/'training' if name=='geometry' else numerical/'optimization')/('model-'+name+'.json')
        model=load_json(path)
        if not model['certificate']['adequate']:raise ValueError('Every fixed endpoint must certify')
        if name=='geometry' and digest(path)!=nm['start_model_sha256']['geometry']:raise ValueError('Original geometry bytes changed')
        origins[str(path)]=output/'inputs'/('model-'+name+'.json');model_origins[name]=digest(path)
    control_ast=cached_control_equivalence()
    output.mkdir(parents=True);folder=output/'inputs';folder.mkdir()
    for name,value in [('method-inputs.json',methods),('crop-controls.json',crops),('split.json',pm['split']),('feature-index.json',rows)]:write_json(folder/name,value)
    for source,destination in origins.items():
        with Path(source).open('rb') as src,destination.open('xb') as dst:shutil.copyfileobj(src,dst)
    prediction_inputs={str(folder/name):digest(folder/name) for name in ['method-inputs.json','crop-controls.json','split.json','feature-index.json']}
    prediction_inputs.update({str(path):digest(path) for path in origins.values()})
    scoring_inputs={str(folder/'method-inputs.json'):digest(folder/'method-inputs.json'),str(label_path):label_sha}
    provenance={**nm['parent_provenance_sha256'],**nm['input_sha256'],**pm['train_input_sha256'],**pm['score_input_sha256']}
    for base,names in [(numerical,['manifest.json','source-freeze.json','ending.json','result-lock.json','ledger/state.json','optimization/result.json']),
                       (parent,['manifest.json','source-freeze.json','ending.json','training/result.json','training/feature-index.json'])]:
        provenance.update({str(base/name):digest(base/name) for name in names})
    provenance.update({source:digest(source) for source in origins})
    m=dict(scope=SCOPE,project_root=str(ROOT),synthetic=nm['synthetic'],numerical=str(numerical),parent=str(parent),**FIXED,
           source_order=pm['source_order'],representation_sources=pm['representation_sources'],split=pm['split'],screening=pm['screening'],
           holdout_sources=hold,fit_response_counts=fit_categories,feature_rows=rows,
           model_sha256=model_origins,prediction_input_sha256=prediction_inputs,scoring_input_sha256=scoring_inputs,
           parent_provenance_sha256=provenance,source_sha256=source_bindings(nm),numerical_verification=verified,
           numerical_manifest_sha256=digest(numerical/'manifest.json'),holdout_supervision=str(label_path),holdout_supervision_sha256=label_sha,
           fitting_supervision=str(parent/'inputs/fit-supervision.json'),cached_control_ast_sha256=control_ast,
           worker_versions=dict(numpy=pm['worker_versions']['numpy']),supervisor_versions=dict(python=sys.version.split()[0],psutil=psutil.__version__),qa_failure=None)
    write_json(output/'manifest.json',m);write_json(output/'source-freeze.json',dict(manifest_sha256=digest(output/'manifest.json')))
    prediction_dataset(output,m)
    return dict(status='prepared',scope=SCOPE,holdout_sources=24,episodes=48,fitting_enabled=False,manifest_sha256=digest(output/'manifest.json'))


def manifest_at(prepared):
    permitted_output(prepared)
    if load_json(prepared/'source-freeze.json')['manifest_sha256']!=digest(prepared/'manifest.json'):raise ValueError('Assessment manifest changed')
    m=load_json(prepared/'manifest.json')
    if (m['scope']!=SCOPE or m['project_root']!=str(ROOT) or any(m[k]!=v for k,v in FIXED.items())
            or split_sources(m['source_order'],m['representation_sources'])!=m['split'] or m['holdout_sources']!=m['split']['holdout']):
        raise ValueError('Fixed assessment scope/split/budget differs')
    numerical=Path(m['numerical']);parent=Path(m['parent']);permitted_output(numerical);permitted_output(parent)
    if m['holdout_supervision']!=str(parent/'inputs/holdout-supervision.json') or m['fitting_supervision']!=str(parent/'inputs/fit-supervision.json'):
        raise ValueError('Exact original supervision paths required')
    if m['qa_failure'] not in [None,'incomplete_predictions','post_release_failure'] or m['qa_failure'] is not None and not m['synthetic']:
        raise ValueError('Assessment failure injection is synthetic-only')
    expected={str(prepared/'inputs'/name) for name in ['method-inputs.json','crop-controls.json','split.json','feature-index.json',*['model-'+name+'.json' for name in LEARNERS]]}
    if [r['source_video_id'] for r in m['feature_rows']]!=m['holdout_sources']:raise ValueError('Exact24source feature order required')
    for row in m['feature_rows']:
        number=m['source_order'].index(row['source_video_id'])
        if (row['original_index']!=number or row['feature_path']!=str(prepared/'inputs'/f'features-{number:04}.npz')
                or row['bank_path']!=str(prepared/'inputs'/f'bank-{number:04}.json')):raise ValueError('Only exact copied compact files allowed')
        expected.update([row['feature_path'],row['bank_path']])
    scoring={str(prepared/'inputs/method-inputs.json'):m['prediction_input_sha256'][str(prepared/'inputs/method-inputs.json')],
             m['holdout_supervision']:m['holdout_supervision_sha256']}
    if set(m['prediction_input_sha256'])!=expected or m['scoring_input_sha256']!=scoring:
        raise ValueError('Separate prediction/scoring input sets differ')
    if m['numerical_verification']['outcome']!='certified_fitting_only':raise ValueError('Numerically certified endpoints required')
    return m


def prediction_dataset(prepared,m):
    check_bindings({**m['source_sha256'],**m['prediction_input_sha256']})
    methods=load_json(prepared/'inputs/method-inputs.json');groups=validate_methods(methods,m['holdout_sources'])
    if len(methods)!=48 or len(groups)!=24 or load_json(prepared/'inputs/split.json')!=m['split'] or load_json(prepared/'inputs/feature-index.json')!=m['feature_rows']:
        raise ValueError('Complete unchanged24source48episode inputs required')
    crops=load_json(prepared/'inputs/crop-controls.json')
    if set(crops)!=set(methods):raise ValueError('All48frozen crop selections required')
    for i,c in crops.items():_prediction(c,methods[i]['duration'])
    for row in m['feature_rows']:
        for item in methods.values():
            if item['source_video_id']==row['source_video_id'] and any(item[k]!=row[k] for k in ['vid','qid','query','duration']):raise ValueError('Copied feature source identity differs')
    models={}
    for name in LEARNERS:
        path=prepared/'inputs'/('model-'+name+'.json');model=load_json(path)
        channels=1 if name=='answer_blind' else 3;dimension=20 if name=='geometry' else 32
        if (digest(path)!=m['model_sha256'][name] or model['channels']!=channels
                or model['feature_class']!=('geometry' if name=='geometry' else 'hidden') or model['coefficient_bound']!=1000.
                or not model['certificate']['adequate'] or len(model['weights'])!=channels
                or any(len(row)!=dimension or any(not math.isfinite(v) or abs(v)>1000 for v in row) for row in model['weights'])):
            raise ValueError('Unique fixed certified endpoint differs: '+name)
        models[name]=model
    return methods,crops,models


def _prediction(value,duration):
    if set(value)!={'start','end','score'} or not math.isfinite(value['score']):raise ValueError('Finite target-free prediction fields required')
    valid_window([value['start'],value['end']],duration)


def validate_payload(payload,methods,holdout_sources):
    groups=validate_methods(methods,holdout_sources)
    if payload['holdout_sources']!=holdout_sources or set(payload['predictions'])!={'float64','float32'} or set(payload['swapped'])!={'float64','float32'}:
        raise ValueError('Complete fixed-precision payload required')
    for precision in ['float64','float32']:
        predictions=payload['predictions'][precision]
        if set(predictions)!=set(METHODS) or set(payload['swapped'][precision])!=set(methods):raise ValueError('All prescribed controls/swaps required')
        for name,rows in [*predictions.items(),('swapped',payload['swapped'][precision])]:
            if set(rows)!=set(methods):raise ValueError('All48predictions required: '+name)
            for episode,value in rows.items():_prediction(value,methods[episode]['duration'])
        for a,b in groups.values():
            if predictions['answer_blind'][a]!=predictions['answer_blind'][b]:raise ValueError('Blind readout is not answer invariant')
            if payload['swapped'][precision][a]!=predictions['primary'][b] or payload['swapped'][precision][b]!=predictions['primary'][a]:raise ValueError('Exact paired response swaps required')
    return groups


def validate_prediction(prepared,m):
    methods,crops,models=prediction_dataset(prepared,m);folder=prepared/'prediction';record=load_json(folder/'result.json');payload=load_json(folder/'locked-predictions.json')
    expected=dict(readout_score_evaluations=384,encoder_calls=0,hidden_forwards=0,fits=0,holdout_labels_refused=True,fitting_labels_refused=True)
    if record['status']!='complete' or any(record[k]!=v for k,v in expected.items()) or not all(record['fitting_libraries_refused'].values()):raise ValueError('Prediction computation or boundary proof differs')
    if record['payload_sha256']!=digest(folder/'locked-predictions.json') or record['input_bindings_sha256']!=value_hash(m['prediction_input_sha256']):raise ValueError('Prediction bindings differ')
    validate_payload(payload,methods,m['holdout_sources'])
    if payload['fit_categories']!=m['fit_response_counts']:raise ValueError('Original fitting categories changed')
    banks={r['source_video_id']:load_json(Path(r['bank_path'])) for r in m['feature_rows']}
    for precision in ['float64','float32']:
        for episode,item in methods.items():
            source=item['source_video_id'];pred=payload['predictions'][precision]
            original={k:float(item['candidates'][0][k]) for k in ['start','end','score']}
            filtered={k:float(filter_candidate(item['candidates'],item['shown'],item['response'])[k]) for k in ['start','end','score']}
            if pred['original'][episode]!=original or pred['filter'][episode]!=filtered or pred['crop'][episode]!=crops[episode]:raise ValueError('Original/categorical/crop control changed')
            windows={(c['start'],c['end']) for c in banks[source]}
            for name in ['primary','answer_blind','geometry','clip']:
                chosen=pred[name][episode]
                if (chosen['start'],chosen['end']) not in windows:raise ValueError('Selected interval outside frozen bank')
            chosen=payload['swapped'][precision][episode]
            if (chosen['start'],chosen['end']) not in windows:raise ValueError('Swapped interval outside bank')
    return payload


def lock_fields(prepared,m):
    return dict(episodes=48,holdout_supervision_read=False,models=m['model_sha256'],source_sha256=m['source_sha256'],
                input_sha256=m['prediction_input_sha256'],parent_bindings_sha256=value_hash(m['parent_provenance_sha256']),
                methods_sha256=digest(prepared/'inputs/method-inputs.json'),feature_index_sha256=digest(prepared/'inputs/feature-index.json'),
                prediction_sha256=digest(prepared/'prediction/locked-predictions.json'),prediction_result_sha256=digest(prepared/'prediction/result.json'),
                numerical_manifest_sha256=m['numerical_manifest_sha256'])


def validate_lock(prepared,m,complete=True):
    lock=load_json(prepared/'prediction-lock.json');expected=lock_fields(prepared,m)
    if set(lock)!=set(expected)|{'locked_at'} or any(lock[k]!=v for k,v in expected.items()):raise ValueError('Complete immutable prediction lock differs')
    if complete:validate_prediction(prepared,m)
    return lock


def durable_json(path,value):
    with path.open('x') as stream:
        json.dump(value,stream,indent=2,allow_nan=False);stream.write('\n');stream.flush();os.fsync(stream.fileno())


def worker(output,stop_at):
    permitted_output(output);cfg=load_json(output/'config.json');prepared=Path(cfg['prepared']);permitted_output(prepared)
    check_bindings({str(prepared/'manifest.json'):cfg['manifest_sha256'],str(prepared/'activation-consumed.json'):cfg['activation_sha256']});m=manifest_at(prepared)
    phase=cfg['phase']
    if phase not in ['prediction','scoring']:raise ValueError('Unknown assessment phase')
    allowed={Path(p) for p in m['prediction_input_sha256' if phase=='prediction' else 'scoring_input_sha256']}|{prepared/name for name in ['manifest.json','source-freeze.json','activation-consumed.json']}
    if phase=='scoring':allowed|={prepared/'prediction-lock.json',prepared/'assessment-exposure.json',prepared/'prediction/locked-predictions.json',prepared/'prediction/result.json',prepared/'inputs/feature-index.json',claim_path(m['numerical_manifest_sha256'])}
    forbidden={Path(m['fitting_supervision'])}
    if phase=='prediction':forbidden.add(Path(m['holdout_supervision']))
    libraries=['torch','scipy','clip','ultralytics','transformers','tensorflow','sklearn','jax']
    if any(name in sys.modules for name in libraries):raise RuntimeError('Fitting/encoder framework was loaded before the boundary')
    def boundary(event,args):
        if event in ['socket.connect','socket.bind']:raise PermissionError('Assessment forbids network')
        if event=='import' and args[0].split('.')[0] in libraries:raise PermissionError('No fitting/encoder framework in assessment workers')
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if 'Confidential' in path.parts:raise PermissionError('Restricted path')
            if path in forbidden:raise PermissionError('Supervision unavailable in this phase')
            if path.is_relative_to(ROOT/'outputs') and path not in allowed and not path.is_relative_to(output):raise PermissionError('Only prescribed assessment inputs allowed')
            if any(path.is_relative_to(ROOT/name) for name in ['data','.cache','vendor']):raise PermissionError('No raw cache/media/model access')
    sys.addaudithook(boundary)
    import importlib.metadata
    if importlib.metadata.version('numpy')!=m['worker_versions']['numpy']:raise ValueError('Frozen NumPy runtime differs')
    if time.time()>=stop_at:raise InterruptedError('Assessment cutoff')
    if phase=='scoring':
        family=claim_path(m['numerical_manifest_sha256'])
        check_bindings({str(prepared/'prediction-lock.json'):cfg['prediction_lock_sha256'],str(prepared/'assessment-exposure.json'):cfg['exposure_sha256'],str(prepared/'prediction/locked-predictions.json'):cfg['prediction_sha256'],str(family):cfg['exposure_claim_sha256']})
        claim=load_json(family)
        if claim['prepared']!=str(prepared) or claim['manifest_sha256']!=digest(prepared/'manifest.json') or claim['prediction_lock_sha256']!=cfg['prediction_lock_sha256']:
            raise ValueError('Complete original family release claim required')
        validate_lock(prepared,m,complete=False)
        methods=load_json(prepared/'inputs/method-inputs.json');payload=load_json(prepared/'prediction/locked-predictions.json');validate_payload(payload,methods,m['holdout_sources'])
        check_bindings(m['scoring_input_sha256']);labels=load_json(Path(m['holdout_supervision']))
        if m['qa_failure']=='post_release_failure':raise RuntimeError('Synthetic post-release analysis failure')
        from clarify_video.intent_candidate_audit import validate
        validate(methods,labels,m['holdout_sources'])
        write_json(output/'result.json',score_locked(payload,methods,labels,payload['fit_categories']));return
    refused={}
    for name,path in [('holdout',m['holdout_supervision']),('fitting',m['fitting_supervision'])]:
        try:
            with Path(path).open('rb') as stream:stream.read(1)
        except PermissionError:refused[name]=True
        else:raise RuntimeError('Prediction worker unexpectedly opened '+name+' supervision')
    imports_refused={}
    for name in ['torch','scipy']:
        try:__import__(name)
        except PermissionError:imports_refused[name]=True
        else:raise RuntimeError('Prediction worker loaded a forbidden framework')
    import numpy as np
    from clarify_video.intent_cached_controls import select_clip,_validate_bank
    methods,crops,models=prediction_dataset(prepared,m);groups=validate_methods(methods,m['holdout_sources']);features={};banks={}
    for row in m['feature_rows']:
        source=row['source_video_id'];banks[source]=load_json(Path(row['bank_path']));_validate_bank(banks[source],row['duration'])
        with np.load(row['feature_path'],allow_pickle=False) as arrays:
            if set(arrays.files)!={'hidden','geometry','clip_scores'}:raise ValueError('Only frozen target-free compact arrays allowed')
            features[source]={name:arrays[name].copy() for name in arrays.files}
        count=len(banks[source]);a=features[source]
        if (not 0<count<=2860 or a['hidden'].shape!=(count,32) or a['geometry'].shape!=(count,20) or a['clip_scores'].shape!=(count,)
                or any(not np.isfinite(v).all() for v in a.values())):raise ValueError('Complete finite compact feature/bank shape required')
    predictions={};swapped={};evaluations=0
    for precision in ['float64','float32']:
        predictions[precision]={name:{} for name in METHODS};swapped[precision]={}
        for episode,item in methods.items():
            if time.time()>=stop_at:raise InterruptedError('Prediction cutoff')
            source=item['source_video_id'];bank=banks[source];data=features[source]
            cheap=dict(original=item['candidates'][0],filter=filter_candidate(item['candidates'],item['shown'],item['response']),crop=crops[episode],clip=select_clip(bank,data['clip_scores'],item['shown'],item['response']))
            for name,c in cheap.items():predictions[precision][name][episode]={k:float(c[k]) for k in ['start','end','score']}
            def select(matrix,weights,channel):
                nonlocal evaluations
                values=matrix.astype(precision)@np.asarray(weights,dtype=precision)[channel];evaluations+=1
                if values.shape!=(len(bank),) or not np.isfinite(values).all():raise ValueError('Finite complete readout scores required')
                index=int(values.argmax());c=bank[index]
                return dict(start=c['start'],end=c['end'],score=float(values[index]))
            for name,model in models.items():
                channel=0 if model['channels']==1 else RESPONSES.index(item['response'])
                predictions[precision][name][episode]=select(data[model['feature_class']],model['weights'],channel)
            a,b=groups[source];other=b if a==episode else a
            swapped[precision][episode]=select(data['hidden'],models['primary']['weights'],RESPONSES.index(methods[other]['response']))
    payload=dict(holdout_sources=m['holdout_sources'],predictions=predictions,swapped=swapped,fit_categories=m['fit_response_counts'])
    if m['qa_failure']=='incomplete_predictions':payload['predictions']['float64']['primary'].pop(next(iter(methods)))
    write_json(output/'locked-predictions.json',payload)
    write_json(output/'result.json',dict(status='complete',holdout_labels_refused=refused['holdout'],fitting_labels_refused=refused['fitting'],fitting_libraries_refused=imports_refused,
               readout_score_evaluations=evaluations,encoder_calls=0,hidden_forwards=0,fits=0,payload_sha256=digest(output/'locked-predictions.json'),input_bindings_sha256=value_hash(m['prediction_input_sha256'])))


def execute(prepared,instruction,hard_stop):
    import psutil
    from clarify_video import scoped_supervision as supervisor
    m=manifest_at(prepared)
    if (prepared/'activation-consumed.json').exists():raise ValueError('Assessment activation consumed; no replay')
    now=datetime.now(timezone.utc);cutoff=datetime.fromisoformat(hard_stop)
    if cutoff.tzinfo is None or not now+timedelta(seconds=300)<cutoff<=now+timedelta(minutes=15) or not instruction.strip():raise ValueError('Fresh bounded assessment cutoff/instruction required')
    if shutil.disk_usage(prepared).free<5000000000:raise ValueError('Disk reserve')
    began=time.monotonic();prediction_dataset(prepared,m);check_bindings(m['parent_provenance_sha256'])
    if digest(Path(m['numerical'])/'manifest.json')!=m['numerical_manifest_sha256'] or load_json(Path(m['numerical'])/'manifest.json')['synthetic']!=m['synthetic']:
        raise ValueError('Unique numerical-parent identity differs')
    if m['supervisor_versions']!=dict(python=sys.version.split()[0],psutil=psutil.__version__):raise ValueError('Supervisor runtime differs')
    supervisor.child_identities(supervisor.identity(psutil.Process()))
    with (COURSE/'outputs/phase2-pilots-20261015/compute.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        family_claim=claim_path(m['numerical_manifest_sha256'])
        if family_claim.exists():raise ValueError('This numerical family already released its assessment; no fresh predictions')
        if (prepared/'prediction-lock.json').exists() or (prepared/'assessment-exposure.json').exists():raise ValueError('Fresh untouched assessment required')
        write_json(prepared/'activation-consumed.json',dict(scope=SCOPE,manifest_sha256=digest(prepared/'manifest.json'),authorized_at=now.isoformat(),expires_at=cutoff.isoformat(),instruction=instruction))
        ledger=prepared/'ledger';ledger.mkdir();write_json(ledger/'plan.json',dict(research_memo='video-clarification/'+str(PROTOCOL.relative_to(ROOT)),research_memo_sha256=digest(PROTOCOL),
                   session_max_seconds=600,aggregate_heavy_process_wall_seconds=600,sampled_process_tree_memory_bytes=3000000000,cpu_threads=2))
        supervisor.save(ledger/'state.json',dict(status='idle',active_stage=None,plan_sha256=digest(ledger/'plan.json'),heavy_process_wall_seconds_used=180.,stage_receipts=[dict(kind='conservative_setup_QA',wall_seconds=180.)]))
        os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2',PYTHONDONTWRITEBYTECODE='1')
        ending=dict(status='execution_incomplete',synthetic=m['synthetic'],assessment_exposed=False,fits=0,encoder_calls=0,hidden_forwards=0,development_scored=False,confirmation_scored=False)
        recipe=dict(worker_script=str(Path(__file__).resolve()),qa=m['synthetic'],source_sha256=m['source_sha256'],prepared=str(prepared),manifest_sha256=digest(prepared/'manifest.json'),activation_sha256=digest(prepared/'activation-consumed.json'))
        try:
            window=min(120.,300-(time.monotonic()-began),cutoff.timestamp()-time.time()-120)
            receipt=supervisor.run_stage(prepared/'prediction',dict(recipe,phase='prediction'),window,ROOT/'.venv/bin/python',COURSE,ledger)
            ending['prediction_control']=receipt
            if receipt['status']!='complete':raise RuntimeError('Prediction stage incomplete')
            validate_prediction(prepared,m);check_bindings(m['parent_provenance_sha256'])
            locked=dict(lock_fields(prepared,m),locked_at=datetime.now(timezone.utc).isoformat());write_json(prepared/'prediction-lock.json',locked);validate_lock(prepared,m)
            if time.monotonic()-began>=300:raise TimeoutError('Combined assessment execution/controller cap')
            if digest(Path(m['holdout_supervision']))!=m['holdout_supervision_sha256']:raise ValueError('Sealed supervision bytes changed')
            family_claim.parent.mkdir(parents=True,exist_ok=True)
            durable_json(family_claim,dict(scope=SCOPE,numerical_manifest_sha256=m['numerical_manifest_sha256'],
                         prepared=str(prepared),manifest_sha256=digest(prepared/'manifest.json'),prediction_lock_sha256=digest(prepared/'prediction-lock.json'),claimed_at=datetime.now(timezone.utc).isoformat()))
            durable_json(prepared/'assessment-exposure.json',dict(prediction_lock_sha256=digest(prepared/'prediction-lock.json'),prediction_sha256=locked['prediction_sha256'],released_at=datetime.now(timezone.utc).isoformat(),holdout_sources=24,episodes=48))
            ending['assessment_exposed']=True
            window=min(60.,300-(time.monotonic()-began),cutoff.timestamp()-time.time()-120)
            score=supervisor.run_stage(prepared/'scoring',dict(recipe,phase='scoring',prediction_lock_sha256=digest(prepared/'prediction-lock.json'),prediction_sha256=locked['prediction_sha256'],exposure_sha256=digest(prepared/'assessment-exposure.json'),exposure_claim_sha256=digest(family_claim)),
                       window,ROOT/'.venv/bin/python',COURSE,ledger)
            ending['scoring_control']=score
            if score['status']!='complete':raise RuntimeError('Exposed scoring stage incomplete; no prediction retry')
            ending['verification']=verify_score(prepared,m)
            ending.update(status='complete',prediction_lock_sha256=digest(prepared/'prediction-lock.json'),scoring_sha256=digest(prepared/'scoring/result.json'))
            check_bindings({**m['source_sha256'],**m['prediction_input_sha256'],**m['parent_provenance_sha256']})
        except Exception as error:ending.update(status='execution_incomplete',error=dict(type=type(error).__name__,reason=str(error)))
        finally:
            state=load_json(ledger/'state.json');worker_charge=state['heavy_process_wall_seconds_used']-180.
            elapsed=time.monotonic()-began;overhead=max(120.,elapsed-worker_charge)
            state['stage_receipts'].append(dict(kind='controller_and_reporting',wall_seconds=overhead));state['heavy_process_wall_seconds_used']+=overhead;supervisor.save(ledger/'state.json',state)
        ending.update(assessment_exposed=(prepared/'assessment-exposure.json').exists() or family_claim.exists(),
                      exposure_claim_sha256=digest(family_claim) if family_claim.exists() else None,
                      charged_seconds=state['heavy_process_wall_seconds_used'],ledger_sha256=digest(ledger/'state.json'),execution_controller_seconds=elapsed)
        if ending['charged_seconds']>600 or elapsed>300 or time.time()>=cutoff.timestamp():ending['status']='execution_incomplete'
        write_json(prepared/'ending.json',ending);return ending


def verify_score(prepared,m):
    lock=validate_lock(prepared,m);check_bindings(m['scoring_input_sha256'])
    methods=load_json(prepared/'inputs/method-inputs.json');labels=load_json(Path(m['holdout_supervision']));payload=load_json(prepared/'prediction/locked-predictions.json')
    expected=score_locked(payload,methods,labels,payload['fit_categories'])
    if expected!=load_json(prepared/'scoring/result.json'):raise ValueError('Unchanged locked assessment reconstruction differs')
    return dict(status='verified',sources=24,episodes=48,progression=expected['progression'])


def verify(prepared):
    m=manifest_at(prepared);ending=load_json(prepared/'ending.json');state=load_json(prepared/'ledger/state.json')
    family_claim=claim_path(m['numerical_manifest_sha256']);exposed=(prepared/'assessment-exposure.json').exists() or family_claim.exists()
    if family_claim.exists():
        claim=load_json(family_claim)
        if claim['prepared']!=str(prepared) or claim['manifest_sha256']!=digest(prepared/'manifest.json') or ending['exposure_claim_sha256']!=digest(family_claim):raise ValueError('Immutable assessment family claim differs')
    allowed_status=['idle'] if ending['status']=='complete' else ['idle','failed']
    if (ending['assessment_exposed']!=exposed or ending['ledger_sha256']!=digest(prepared/'ledger/state.json') or state['status'] not in allowed_status or state['active_stage'] is not None
            or state['heavy_process_wall_seconds_used']!=ending['charged_seconds'] or abs(sum(r['wall_seconds'] for r in state['stage_receipts'])-ending['charged_seconds'])>1e-6
            or ending['charged_seconds']>600):raise ValueError('Assessment ending/exposure/ledger differs')
    check_bindings({**m['source_sha256'],**m['prediction_input_sha256'],**m['parent_provenance_sha256']})
    if ending['status']!='complete':
        if exposed:validate_lock(prepared,m)
        return dict(status='exposed_analysis_incomplete' if exposed else 'unexposed_execution_incomplete',assessment_exposed=exposed)
    if not exposed or ending['prediction_lock_sha256']!=digest(prepared/'prediction-lock.json') or ending['scoring_sha256']!=digest(prepared/'scoring/result.json'):
        raise ValueError('Complete immutable exposed assessment required')
    return verify_score(prepared,m)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    if '--worker' in sys.argv:
        p.add_argument('--worker',action='store_true');p.add_argument('--output',required=True,type=Path);p.add_argument('--stop-at',required=True,type=float)
        a=p.parse_args();worker(a.output.resolve(),a.stop_at);return
    sub=p.add_subparsers(dest='command',required=True)
    q=sub.add_parser('prepare');q.add_argument('--numerical',required=True,type=Path);q.add_argument('--output',required=True,type=Path)
    for command in ['execute','verify']:
        q=sub.add_parser(command);q.add_argument('--prepared',required=True,type=Path)
        if command=='execute':q.add_argument('--instruction',required=True);q.add_argument('--hard-stop-at',required=True)
    a=p.parse_args()
    if a.command=='prepare':result=prepare(a.numerical.resolve(),a.output.resolve())
    elif a.command=='execute':result=execute(a.prepared.resolve(),a.instruction,a.hard_stop_at)
    else:result=verify(a.prepared.resolve())
    print(json.dumps(result,indent=2))
    if a.command=='execute' and result['status']!='complete':raise SystemExit(1)


if __name__=='__main__':main()
