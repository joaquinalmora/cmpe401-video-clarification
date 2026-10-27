"""Fixed70-source studio routing batch: sealed initials, privileged replies, shared crops."""
import argparse
import csv
from datetime import datetime,timedelta,timezone
import fcntl
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1];COURSE=ROOT.parent;sys.path.insert(0,str(ROOT/'src'))
from clarify_video import studio_runtime as runtime
from clarify_video.studio_natural_selection import PARENT,PARENT_SHA

SCOPE='studio-routing-benchmark-v1';PROTOCOL=ROOT/'docs/studio-routing-benchmark-design-20261026.md'
NORMALIZED=ROOT/'outputs/studio-fit-media-main-20261026'
ENVIRONMENT=ROOT/'outputs/studio-batch-environment-20261026/receipt.json'
CONTROLLER_RESERVE=30.
SCENARIOS=['normal','shared_reply','trap_labels','worker_label_probe','worker_reply_probe','slow','small_remaining','environment_probe','controller_hang','crop_failure']
LIMITS=dict(seconds_cap=7200,qa_debit_seconds=900,report_reserve_seconds=300,worker_seconds_cap=6000,stage_seconds_cap=150,cpu_threads=2,memory_bytes=3000000000,minimum_free_bytes=5000000000)


def permitted(value):
    path=Path(value)
    if 'Confidential' in path.parts:raise ValueError('Confidential lexical path forbidden')
    return runtime.permitted(path)


def read(path):return runtime.read_json(permitted(path))
def write(path,value):return runtime.write_new(path,value)
def sha(path):return runtime.digest(path)
def value_sha(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def source_bindings(mode='synthetic'):
    paths=[Path(__file__).resolve(),PROTOCOL,ROOT/'tests/e2e_studio_routing_batch.py',ROOT/'tests/e2e_studio_routing.py',ROOT/'tests/e2e_studio_fit_media.py',
           ROOT/'src/clarify_video/studio_routing.py',ROOT/'src/clarify_video/studio_fit_media.py',ROOT/'src/clarify_video/studio_natural_selection.py',ROOT/'requirements.lock.txt',ROOT/'requirements-studio-batch.lock.txt',ROOT/'scripts/prepare_studio_media.py',ROOT/'tests/e2e_studio_media.py',ROOT/'docs/studio-media-canonicalization-20261026.md',ROOT/'src/clarify_video/intent_internal_analysis.py',ROOT/'src/clarify_video/intent_diagnostic_analysis.py']
    paths += [p for p in (ROOT/'web/studio').glob('*') if p.is_file()]
    values=runtime.bindings()|{str(p):sha(p) for p in paths}
    if mode=='live':
        values.update(runtime.vendor_sources())
        for path in [ROOT/'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt',ROOT/'.cache/ViT-B-32.pt',ROOT/'vendor/moment_detr/run_on_video/clip/bpe_simple_vocab_16e6.txt.gz']:values[str(path)]=sha(path)
    return values


def readiness(path):
    path=permitted(path);record=read(path);sources=source_bindings('synthetic')
    if set(record)!={'scope','source_sha256','receipts'} or record['scope']!='studio-routing-readiness-v1' or record['source_sha256']!=sources:raise ValueError('Current source-bound batch readiness required')
    required={'core','normalizer','batch','regressions','environment','canonicalizer'}
    if set(record['receipts'])!=required:raise ValueError('Core/normalizer/batch/62 evidence required')
    evidence={str(path):sha(path)}
    for name,item in record['receipts'].items():
        receipt_path=Path(item['path'])
        if 'Confidential' in receipt_path.parts:raise ValueError('Confidential evidence forbidden')
        receipt_path=receipt_path.resolve()
        if not receipt_path.is_relative_to(ROOT/'outputs') and not (name=='regressions' and receipt_path.is_relative_to(ROOT/'reports')):raise ValueError('Scoped QA evidence required')
        if sha(receipt_path)!=item['sha256']:raise ValueError('QA evidence hash differs')
        proof=runtime.read_json(receipt_path)
        if proof['status']!='passed':raise ValueError('Passed evidence required')
        if name=='regressions' and (proof['tests']!=62 or proof['exit_code']!=0):raise ValueError('Required62 regressions')
        if name=='environment' and (receipt_path!=ENVIRONMENT or proof['version']!='7.2.2' or proof['main_lock_unchanged'] is not True or proof['optional_lock_sha256']!=sha(ROOT/'requirements-studio-batch.lock.txt')):raise ValueError('Actual pinned worker environment evidence required')
        if name=='canonicalizer':
            from prepare_studio_media import sources as canonical_sources
            expected=canonical_sources()
            if proof['synthetic_only'] is not True or proof['source_sha256']!=expected or any(sources.get(path)!=expected_sha for path,expected_sha in expected.items()):raise ValueError('Current source-bound canonicalizer E2E required')
        if name=='batch' and (proof['source_sha256']!=sources or not proof['synthetic_only']):raise ValueError('Current synthetic batch E2E required')
        evidence[str(receipt_path)]=item['sha256']
    return evidence


def canonical_metadata(originals,manifest,normalization_path,normalization_sha,canonicalized,synthetic=False):
    """Validate the complete original/derivative metadata join before media IO."""
    canonicalized=permitted(canonicalized);normalization_path=permitted(normalization_path)
    required=dict(scope='studio-media-canonical-v1',status='complete',synthetic=synthetic,normalization_path=str(normalization_path),normalization_sha256=normalization_sha,annotation_targets_read=False,quality_scoring=False,no_redraw=True,model_calls=0)
    if any(key not in manifest or value_sha(manifest[key])!=value_sha(expected) for key,expected in required.items()):raise ValueError('Complete production canonical provenance required')
    rows=manifest['rows']
    if len(originals)!=70 or len(rows)!=70 or len({r['source_video_id'] for r in rows})!=70:raise ValueError('All70 canonical sources required; no shrink/redraw')
    counts=dict(identity=0,overhang=0,padding=0);tails={};identity_fields=['source_video_id','vid','qid','query','duration','case_index','prediction_path','prediction_sha256']
    for index,(original,row) in enumerate(zip(originals,rows,strict=True)):
        if any(value_sha(row[key])!=value_sha(original[key]) for key in identity_fields):raise ValueError('Canonical fixed identity/order differs')
        if any(row['original_'+key]!=original[key] for key in ['media_path','media_sha256','media_bytes']):raise ValueError('Canonical original media provenance differs')
        current=permitted(row['media_path']);prior=permitted(original['media_path']);pre=row['pre_summary'];post=row['post_summary'];d=Fraction(str(row['duration']))
        t=Fraction(pre['video_extent']);container=Fraction(pre['container_extent']);fps=Fraction(pre['fps'])
        if not 0<d<=150 or t<=0 or container<=0 or fps<=0 or Fraction(pre['origin'])!=0 or min(pre['width'],pre['height'])<=0:raise ValueError('Unsupported original canonical metadata')
        if t<=150 and container<=150 and abs(t-d)<=Fraction(15,100) and abs(container-d)<=Fraction(15,100):kind='identity'
        elif 0<t-d<=1/fps:kind='overhang'
        elif 0<d-t<2 and d.denominator==1 and d%2==0 and d==2*math.ceil(t/2):kind='padding'
        else:raise ValueError('Unsupported canonical transform class')
        if row['transform']!=kind:raise ValueError('Canonical class differs from frozen extent policy')
        counts[kind]+=1
        if kind=='identity':
            if current!=prior or any(row[key]!=original[key] for key in ['media_sha256','media_bytes']) or post!=pre or row['synthetic_tail'] is not None or row['source_overhang'] is not None:raise ValueError('Identity canonical media must remain unchanged')
        else:
            if current!=canonicalized/'derivatives'/f'{index:04}.mp4' or current==prior or row['media_bytes']<=0 or not isinstance(row['media_sha256'],str) or len(row['media_sha256'])!=64:raise ValueError('Canonical derivative path/hash/byte metadata differs')
            tick=Fraction(post['time_base'])
            if tick<=0 or Fraction(post['fps'])!=30 or Fraction(post['origin'])!=0 or post['frames']!=30*d or any(post[key]!=pre[key] for key in ['width','height']) or any(abs(Fraction(post[key])-d)>tick or Fraction(post[key])>150 or abs(Fraction(post[key])-d)>Fraction(15,100) for key in ['video_extent','container_extent']):raise ValueError('Canonical derivative endpoint/frame/dimension differs')
            if kind=='padding':
                if row['synthetic_tail']!=[float(t),float(d)] or row['source_overhang'] is not None:raise ValueError('Prelocked synthetic tail differs')
                tails[row['source_video_id']]=[str(t),str(d)]
            elif row['synthetic_tail'] is not None or row['source_overhang']!=float(t-d):raise ValueError('Prelocked overhang metadata differs')
    if manifest['class_counts']!=counts:raise ValueError('Canonical class counts differ from all70 rows')
    return rows,dict(applied=True,class_counts=counts,synthetic_tails=tails,preprocessing='Originals preserved; affected clips re-encoded CFR30 H264 medium CRF18 with trim/last-frame pad; preprocessing changed.',primary_denominator=140,tail_exclusions=False)


def canonical_bundle(normalized_path,normalization,canonicalized,synthetic=False):
    """Add the closed canonical stage; never replace original provenance."""
    canonicalized=permitted(canonicalized);normalized_path=permitted(normalized_path)
    path=permitted(canonicalized/'manifest.json');manifest=read(path)
    if read(canonicalized/'manifest-freeze.json')!={'sha256':sha(path)}:raise ValueError('Canonical manifest freeze differs')
    rows,info=canonical_metadata(normalization['rows'],manifest,normalized_path,sha(normalized_path),canonicalized,synthetic=synthetic)
    # Reject metadata edits before the closed verifier's first media read/probe.
    candidate_path=permitted(canonicalized/'stage/result.json');candidate=read(candidate_path)
    if candidate['status']!='complete' or candidate['rows']!=manifest['rows'] or manifest['stage_result_sha256']!=sha(candidate_path):raise ValueError('Canonical worker/manifest row binding differs')
    if manifest['transform_plan_sha256']!=sha(canonicalized/'transform-plan.json') or read(canonicalized/'transform-plan-freeze.json')!={'sha256':manifest['transform_plan_sha256']}:raise ValueError('Canonical transform-plan binding differs')
    for name,expected_sha in normalization['input_sha256'].items():
        if manifest['input_sha256'].get(name)!=expected_sha:raise ValueError('Canonical original input provenance conflicts or shrinks')
    from prepare_studio_media import verify as verify_canonical,sources as canonical_sources
    if manifest['source_sha256']!=canonical_sources():raise ValueError('Canonical source graph differs from verified current implementation')
    proof=verify_canonical(canonicalized)
    if proof['status']!='verified' or proof['sources']!=70 or proof['model_calls']!=0 or proof['quality_scoring'] is not False:raise ValueError('Closed complete70 canonical stage required')
    names=['manifest.json','manifest-freeze.json','plan.json','plan-freeze.json','transform-plan.json','transform-plan-freeze.json','activation-consumed.json','ending.json','dispositions.json','ledger/plan.json','ledger/state.json','stage/config.json','stage/launch.json','stage/owned-processes.json','stage/control.json','stage/result.json']
    inputs=dict(manifest['input_sha256'])
    for name in names:
        artifact=permitted(canonicalized/name);inputs[str(artifact)]=sha(artifact)
    for original,row in zip(normalization['rows'],rows,strict=True):
        for media_path,expected,size in [(original['media_path'],original['media_sha256'],original['media_bytes']),(row['media_path'],row['media_sha256'],row['media_bytes'])]:
            media=permitted(media_path)
            if media_path in inputs and inputs[media_path]!=expected:raise ValueError('Conflicting canonical original/derivative input map')
            if sha(media)!=expected or media.stat().st_size!=size:raise ValueError('Canonical original/derivative media hash or bytes differ')
            inputs[str(media)]=expected
    info.update(manifest_path=str(path),manifest_sha256=sha(path),normalization_path=str(normalized_path),normalization_sha256=sha(normalized_path),closed_stage_proof=proof,
                original_media=[dict(source_video_id=r['source_video_id'],media_path=r['media_path'],media_sha256=r['media_sha256'],media_bytes=r['media_bytes']) for r in normalization['rows']])
    return rows,info,inputs,manifest['source_sha256']


def prepare(output,mode='synthetic',normalized=None,ready=None,scenario='normal',canonicalized=None):
    output=permitted(output)
    if output.exists():raise ValueError('Fresh batch required; no reprepare/reset')
    if mode not in ['synthetic','live'] or scenario not in SCENARIOS or mode=='live' and scenario!='normal':raise ValueError('Supported mode/synthetic scenario required')
    if mode=='live' and canonicalized is None:raise ValueError('Live prepare requires --canonicalized completed media plus normalized provenance and readiness')
    if mode=='synthetic' and canonicalized is not None:raise ValueError('Synthetic mode does not consume canonicalized media')
    sources=source_bindings('synthetic');inputs={};rows=[];identities={};labels=None;canonical_info=dict(applied=False,synthetic_tails={})
    if mode=='live':
        if ready is None or normalized is None:raise ValueError('Live prepare requires readiness and successful normalized70 manifest before data access')
        inputs.update(readiness(ready));normalized=permitted(normalized)
        nm_path=normalized/'manifest.json';nm=read(nm_path)
        if read(normalized/'manifest-freeze.json')!={'sha256':sha(nm_path)} or nm['scope']!='fixed-fit70-media-provenance-v1' or nm['status']!='complete' or nm['synthetic'] is not False or len(nm['rows'])!=70 or nm['annotation_targets_read'] or nm['quality_scoring'] or nm['skipped_rows_semantically_decoded']!=0:raise ValueError('Successful exact70 media normalization required')
        if sha(normalized/'selected-index-lock.json')!=nm['selected_index_lock_sha256'] or read(normalized/'selected-index-lock-freeze.json')!={'sha256':nm['selected_index_lock_sha256']}:raise ValueError('Normalized selected-index lock differs')
        inputs.update(nm['input_sha256']);inputs[str(nm_path)]=sha(nm_path);inputs[str(normalized/'manifest-freeze.json')]=sha(normalized/'manifest-freeze.json')
        for name in ['selected-index-lock.json','selected-index-lock-freeze.json']:inputs[str(normalized/name)]=sha(normalized/name)
        if sha(PARENT/'manifest.json')!=PARENT_SHA:raise ValueError('Exact numerical parent required')
        parent=read(PARENT/'manifest.json');source_order=parent['fit_sources'];method_path=PARENT/'inputs/method-inputs.json';label_path=PARENT/'inputs/fit-supervision.json'
        if parent['input_sha256'][str(method_path)]!=sha(method_path) or parent['input_sha256'][str(label_path)]!=sha(label_path):raise ValueError('Fit-only metadata/opaque label binding differs')
        methods=read(method_path)
        from clarify_video.intent_internal_analysis import validate_methods
        groups=validate_methods(methods,source_order)
        if read(normalized/'selected-index-lock.json')['fit_sources']!=source_order or len(methods)!=140 or len(source_order)!=70 or [r['source_video_id'] for r in nm['rows']]!=source_order:raise ValueError('Fixed70/140 ordered fitting membership required')
        rows=nm['rows']
        for row in rows:
            for episode in groups[row['source_video_id']]:
                identity={k:methods[episode][k] for k in ['source_video_id','vid','qid','query','duration']}
                if any(identity[k]!=row[k] for k in identity):raise ValueError('Normalized media/query identity differs')
                identities[episode]=identity
        inputs.update({str(PARENT/'manifest.json'):PARENT_SHA,str(method_path):sha(method_path),str(label_path):sha(label_path)})
        rows,canonical_info,canonical_inputs,canonical_sources=canonical_bundle(nm_path,nm,canonicalized)
        for name,expected in canonical_inputs.items():
            if name in inputs and inputs[name]!=expected:raise ValueError('Conflicting historical/canonical input provenance')
            inputs[name]=expected
        runtime.check_bindings(inputs);sources=source_bindings('live')
        for name,expected in canonical_sources.items():
            if name in sources and sources[name]!=expected:raise ValueError('Conflicting batch/canonical source provenance')
            sources[name]=expected
        checkpoint=sources[str(ROOT/'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt')]
    else:
        if normalized is not None or ready is not None:raise ValueError('Synthetic fixture does not consume production provenance/readiness')
        source_order=[f'synthetic-routing-{i:03}' for i in range(70)];checkpoint=runtime.SYNTHETIC_SHA;labels={}
    output.mkdir(parents=True);folder=output/'inputs';folder.mkdir();(output/'requests').mkdir()
    if mode=='synthetic':
        media_dir=folder/'media';media_dir.mkdir();template=media_dir/'source-000.mp4';runtime.generate_video(template)
        for number,source in enumerate(source_order):
            media=media_dir/f'source-{number:03}.mp4'
            if number:shutil.copyfile(template,media)
            identity=dict(source_video_id=source,vid=source+'_0_12',qid=number,query='Synthetic fixed routing query',duration=12.)
            rows.append(identity|dict(media_path=str(media),media_sha256=sha(media),media_bytes=media.stat().st_size))
            for intent,target in enumerate([[0.,2.],[8.,10.]] if scenario!='shared_reply' else [[8.,10.],[9.,11.]]):
                episode=source+'-intent-'+str(intent);identities[episode]=dict(identity);labels[episode]=dict(source_video_id=source,split='train',target=target)
        label_path=folder/'fit-supervision.json'
        if scenario=='trap_labels':label_path.write_text('INVALID LABEL JSON MUST NOT BE PARSED BEFORE INITIAL LOCK')
        else:write(label_path,labels)
    write(folder/'source-index.json',rows);write(folder/'identities.json',identities)
    inputs.update({str(folder/'source-index.json'):sha(folder/'source-index.json'),str(folder/'identities.json'):sha(folder/'identities.json'),str(label_path):sha(label_path)})
    for row in rows:
        if row['media_path'] in inputs and inputs[row['media_path']]!=row['media_sha256']:raise ValueError('Conflicting normalized media provenance')
        inputs[row['media_path']]=row['media_sha256']
    if len(rows)!=70 or len(identities)!=140 or [r['source_video_id'] for r in rows]!=source_order:raise ValueError('Complete exact70/140 metadata required')
    manifest=dict(scope=SCOPE,mode=mode,scenario=scenario,source_order=source_order,source_count=70,episode_count=140,labels_path=str(label_path),labels_sha256=sha(label_path),checkpoint_sha256=checkpoint,
                  source_sha256=sources,input_sha256=inputs,**LIMITS,annotation_targets_read=False,quality_scoring_enabled_only_after_initial_lock=True,automatic_retry=False)
    manifest['canonicalization']=canonical_info
    manifest['worker_environment']=read(ENVIRONMENT) if mode=='live' else None
    write(output/'manifest.json',manifest);write(output/'manifest-freeze.json',dict(manifest_sha256=sha(output/'manifest.json')))
    return dict(status='prepared',mode=mode,source_count=70,episode_count=140,labels_parsed=False)


def manifest_at(prepared,check_inputs=True):
    prepared=permitted(prepared);m=read(prepared/'manifest.json')
    if read(prepared/'manifest-freeze.json')!={'manifest_sha256':sha(prepared/'manifest.json')} or m['scope']!=SCOPE or m['source_count']!=70 or m['episode_count']!=140 or any(m[k]!=v for k,v in LIMITS.items()):raise ValueError('Fixed batch manifest/freeze/envelope differs')
    if m['mode'] not in ['synthetic','live'] or m['scenario'] not in SCENARIOS or m['mode']=='live' and m['scenario']!='normal':raise ValueError('Production refuses fixture scenarios')
    runtime.check_bindings(m['source_sha256'])
    if check_inputs:runtime.check_bindings(m['input_sha256'])
    return m


def dataset(prepared,m):
    rows=read(prepared/'inputs/source-index.json');identities=read(prepared/'inputs/identities.json')
    if [r['source_video_id'] for r in rows]!=m['source_order'] or len(rows)!=70 or len(identities)!=140:raise ValueError('Exact70/140 source identities required')
    for row in rows:
        paired=[v for v in identities.values() if v['source_video_id']==row['source_video_id']]
        expected={k:row[k] for k in ['source_video_id','vid','qid','query','duration']}
        if paired!=[expected,expected]:raise ValueError('Both unchanged target-free intents required')
    return rows,identities


def request_for(prepared,m,row,region,operation):
    return dict(backend='synthetic' if m['mode']=='synthetic' else 'moment_detr',operation=operation,query=row['query'],duration=row['duration'],media_path=row['media_path'],video_sha256=row['media_sha256'],checkpoint_sha256=m['checkpoint_sha256'],region=region,cache_directory=str(prepared/'feature-cache'),fixture_scenario='slow' if m['scenario']=='slow' else 'failure' if m['scenario']=='crop_failure' and operation=='recovery' else 'normal',fixture_delay=5. if m['scenario']=='slow' else .2)


def stage_artifacts(stage):
    names=['config.json','launch.json','owned-processes.json','control.json','result.json','boundary-proof.json']
    values={str(stage/name):sha(stage/name) for name in names if (stage/name).exists()}
    if (stage/'result.json').exists():
        result=read(stage/'result.json')
        if not result['resources']['synthetic_fixture']:
            resources=result['resources'];prediction=result['prediction'];cache=permitted(resources['cache_path']);prepared=stage.parents[1]
            if not cache.is_relative_to(prepared/'feature-cache'):raise ValueError('Foreign referenced feature cache')
            features=permitted(cache/'features.npz');metadata=permitted(cache/'manifest.json');details=read(metadata)
            if sha(features)!=resources['cache_sha256'] or sha(metadata)!=resources['cache_manifest_sha256'] or details['feature_sha256']!=sha(features) or details['recipe']!=result['provenance']['feature_recipe'] or details['key']!=resources['cache_key'] or details['key']!=value_sha(details['recipe']) or cache.name!=details['key']:raise ValueError('Referenced feature cache provenance/hash differs')
            if any(details['recipe'][key]!=prediction[field] for key,field in [('query','query'),('region','region'),('original_media_sha256','video_sha256')]):raise ValueError('Feature cache identity differs')
            values.update({str(features):sha(features),str(metadata):sha(metadata)})
            if result['provenance']['crop_sha256'] is not None:
                crop=permitted(stage/'crop.mp4')
                if sha(crop)!=result['provenance']['crop_sha256']:raise ValueError('Physical crop media provenance differs')
                values[str(crop)]=sha(crop)
    return values


def initial_fields(prepared,m):
    if not (prepared/'initials').exists():raise ValueError('Complete70 initial-lock required before labels')
    rows,_=dataset(prepared,m);artifacts={};predictions={}
    for number,row in enumerate(rows):
        stage=prepared/'initials'/f'initial-{number:03}'
        if not (stage/'control.json').exists():raise ValueError('Complete70 initial-lock required before labels')
        control=read(stage/'control.json');result=read(stage/'result.json')
        if control['status']!='complete' or result['status']!='complete':raise ValueError('All70 valid initial endings required')
        prediction=result['prediction'];from clarify_video.studio_session import _prediction
        _prediction(prediction)
        expected=request_for(prepared,m,row,[0.,row['duration']],'initial')
        if any(prediction[k]!=expected[k] for k in ['backend','query','duration','video_sha256','checkpoint_sha256','region']):raise ValueError('Initial prediction provenance differs')
        artifacts.update(stage_artifacts(stage));request=prepared/'requests'/f'initial-{number:03}.json';artifacts[str(request)]=sha(request)
        if read(request)!=expected or read(stage/'config.json')['request']!=expected:raise ValueError('Exact initial request differs')
        predictions[row['source_video_id']]=prediction
    return dict(scope='studio-routing-initial-lock-v1',sources=70,episodes=140,manifest_sha256=sha(prepared/'manifest.json'),source_sha256=m['source_sha256'],artifacts_sha256=artifacts,predictions=predictions,labels_read=False)


def validate_initial_lock(prepared,m):
    if not (prepared/'initial-lock.json').exists():raise ValueError('Complete70 initial-lock required before labels')
    lock=read(prepared/'initial-lock.json')
    if lock!=initial_fields(prepared,m):raise ValueError('Initial lock changed; labels stay closed')
    return lock


def release_inputs(prepared,m):
    for name in ['source-index.json','identities.json']:
        path=prepared/'inputs'/name
        if sha(path)!=m['input_sha256'][str(path)]:raise ValueError('Target-free derivative changed before privileged release')
    if sha(permitted(m['labels_path']))!=m['labels_sha256']:raise ValueError('Opaque fitting label SHA changed before release')


def simulate_locked(prepared,m,output):
    lock=validate_initial_lock(prepared,m)
    if not (prepared/'activation-consumed.json').exists():raise ValueError('Single-use batch activation required')
    if (output/'plans.json').exists():raise ValueError('Privileged simulation already consumed; no retry')
    rows,identities=dataset(prepared,m)
    if sha(Path(m['labels_path']))!=m['labels_sha256']:raise ValueError('Exact fitting labels changed')
    release_inputs(prepared,m)
    labels=read(m['labels_path'])
    if set(labels)!=set(identities):raise ValueError('All140 fit-only labels required')
    from clarify_video.studio_routing import simulate_reply,plan_episode
    plans={};crops={};episode_crops={};by_source={r['source_video_id']:r for r in rows}
    for episode,identity in identities.items():
        source=identity['source_video_id'];initial=lock['predictions'][source];reply=simulate_reply(identity,initial,labels[episode]);plan=plan_episode(initial,reply);plans[episode]=plan
        pending=[trace['state']['region'] for trace in plan['policies'].values() if trace['state']['status']=='pending_recovery']
        if pending:
            request=request_for(prepared,m,by_source[source],pending[0],'recovery');key=value_sha(dict(source_video_id=source,request=request))
            if key not in crops:crops[key]=dict(key=key,request=request,episodes=[])
            crops[key]['episodes'].append(episode);episode_crops[episode]=key
    if len(plans)!=140 or len(crops)>140:raise ValueError('Fixed140 episode/crop ceiling required')
    write(output/'plans.json',dict(plans=plans,crops=list(crops.values()),episode_crops=episode_crops))
    write(output/'result.json',dict(status='complete',episodes=140,distinct_crops=len(crops),initial_lock_sha256=sha(prepared/'initial-lock.json'),plans_sha256=sha(output/'plans.json')))


def validate_reply_lock(prepared,m):
    validate_initial_lock(prepared,m);lock=read(prepared/'reply-lock.json')
    expected=dict(initial_lock_sha256=sha(prepared/'initial-lock.json'),plans_sha256=sha(prepared/'simulation/plans.json'),result_sha256=sha(prepared/'simulation/result.json'),episodes=140)
    if lock!=expected:raise ValueError('Reply/crop plans lock differs')
    return read(prepared/'simulation/plans.json')


def crop_fields(prepared,m):
    plans=validate_reply_lock(prepared,m);artifacts={};predictions={}
    for number,crop in enumerate(plans['crops']):
        stage=prepared/'crops'/f'crop-{number:03}';control=read(stage/'control.json');result=read(stage/'result.json');prediction=result['prediction']
        from clarify_video.studio_session import _prediction
        _prediction(prediction,initial=False)
        if control['status']!='complete' or result['status']!='complete' or any(prediction[k]!=crop['request'][k] for k in ['backend','query','duration','video_sha256','checkpoint_sha256','region']):raise ValueError('All required crop endings/provenance must be valid')
        artifacts.update(stage_artifacts(stage));request=prepared/'requests'/f'crop-{number:03}.json';artifacts[str(request)]=sha(request)
        if read(request)!=crop['request'] or read(stage/'config.json')['request']!=crop['request']:raise ValueError('Exact shared crop request differs')
        predictions[crop['key']]=prediction
    return dict(reply_lock_sha256=sha(prepared/'reply-lock.json'),artifacts_sha256=artifacts,predictions=predictions,crops=len(predictions))


def tail_diagnostics(scored,labels,identities,tails):
    """Post-lock exact rational intersections only; never filter or alter scores."""
    if len(identities)!=140 or set(scored['per_episode'])!=set(identities) or set(labels)!=set(identities):raise ValueError('All140 primary episodes required for tail diagnostics')
    policies=['original','filter','recover_if_empty','always_search'];selected_counts={p:0 for p in policies};selected_sources={p:set() for p in policies};absent={p:0 for p in policies};target_count=0;target_sources=set()
    for episode,identity in identities.items():
        source=identity['source_video_id'];tail=[Fraction(str(x)) for x in tails[source]] if source in tails else None
        if tail is not None:
            left,right=tail;start,end=[Fraction(str(x)) for x in labels[episode]['target']]
            if max(left,start)<min(right,end):target_count+=1;target_sources.add(source)
        for policy in policies:
            selected=scored['per_episode'][episode]['policies'][policy]['selected']
            if selected is None:absent[policy]+=1;continue
            if tail is not None:
                start,end=[Fraction(str(selected[key])) for key in ['start','end']]
                if max(left,start)<min(right,end):selected_counts[policy]+=1;selected_sources[policy].add(source)
    return dict(scope='studio-routing-tail-diagnostics-v1',primary_denominator=140,sources_with_synthetic_tail=len(tails),
                target_intersection_episodes=target_count,target_intersection_sources=len(target_sources),selected_window_intersection_episodes=selected_counts,
                selected_window_intersection_sources={p:len(sources) for p,sources in selected_sources.items()},absent_selected_episodes=absent,
                excluded_episodes=0,changes_primary_metrics=False,
                interpretation='Exact positive-duration intersection with prelocked rational last-frame tails; descriptive only, no new visual evidence or exclusion.')


def score_locked(prepared,m,output):
    plans=validate_reply_lock(prepared,m);crop_lock=read(prepared/'crop-lock.json')
    if crop_lock!=crop_fields(prepared,m):raise ValueError('Immutable shared crop lock differs')
    _,identities=dataset(prepared,m)
    from clarify_video.studio_routing import complete_episode,score
    records={episode:dict(disposition='completed',result=complete_episode(plan,crop_lock['predictions'][plans['episode_crops'][episode]] if episode in plans['episode_crops'] else None)) for episode,plan in plans['plans'].items()}
    write(output/'records.json',records);write(output/'prediction-lock.json',dict(episodes=140,records_sha256=sha(output/'records.json'),crop_lock_sha256=sha(prepared/'crop-lock.json')))
    release_inputs(prepared,m)
    labels=read(m['labels_path']);scored=score(records,labels,m['source_order'],identities)
    write(output/'tail-diagnostics.json',tail_diagnostics(scored,labels,identities,m['canonicalization']['synthetic_tails']))
    with (output/'episode-policy.csv').open('x',newline='') as stream:
        fields=['episode','source_video_id','reply','policy','status','hit','iou','logical_retrieval_calls'];writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
        for episode,row in scored['per_episode'].items():
            for policy,values in row['policies'].items():writer.writerow(dict(episode=episode,source_video_id=row['source_video_id'],reply=row['reply'],policy=policy,**{k:values[k] for k in ['status','hit','iou','logical_retrieval_calls']}))
    write(output/'result.json',dict(status='complete',score=scored,tail_diagnostics_sha256=sha(output/'tail-diagnostics.json'),records_sha256=sha(output/'records.json'),csv_sha256=sha(output/'episode-policy.csv'),prediction_lock_sha256=sha(output/'prediction-lock.json')))


def worker_identity_guard(stage,cfg,m,stop_at):
    import psutil
    from clarify_video import scoped_supervision as supervisor
    prepared=permitted(cfg['prepared']);activation=read(prepared/'activation-consumed.json')
    if cfg['activation_sha256']!=sha(prepared/'activation-consumed.json') or cfg['manifest_sha256']!=sha(prepared/'manifest.json') or activation['manifest_sha256']!=cfg['manifest_sha256'] or cfg['owner']!=activation['owner'] or not supervisor.alive(activation['owner']) or time.time()>=datetime.fromisoformat(activation['hard_stop_at']).timestamp():raise ValueError('Live current batch owner/activation required')
    until=time.monotonic()+1.;launch=None
    while time.monotonic()<until:
        if (stage/'launch.json').exists():
            launch=read(stage/'launch.json')
            if 'worker_pid' in launch and 'worker_create_time' in launch:break
        time.sleep(.01)
    if launch is None or 'worker_pid' not in launch or launch['worker_pid']!=os.getpid() or launch['supervisor_pid']!=os.getppid() or abs(psutil.Process().create_time()-launch['worker_create_time'])>=.01 or not supervisor.alive(dict(pid=launch['supervisor_pid'],created=launch['supervisor_create_time'])) or (stage/'control.json').exists():raise ValueError('Only the recorded live stage worker may execute')
    if stop_at>min(datetime.fromisoformat(activation['hard_stop_at']).timestamp(),launch['started_at']+cfg['window_seconds']):raise ValueError('Worker deadline exceeds recorded stage window')
    state=read(prepared/'ledger/state.json');active=state['active_stage']
    if state['status']!='running' or active is None or any(active[key]!=launch[key] for key in ['supervisor_pid','supervisor_create_time','config_sha256','started_at']) or launch['config_sha256']!=sha(stage/'config.json') or state['plan_sha256']!=sha(prepared/'ledger/plan.json'):raise ValueError('Current owned ledger active stage required')
    if m['mode']=='live':
        proof=m['worker_environment'];native=Path(psutil._psplatform.cext.__file__)
        if psutil.__version__!=proof['version'] or sha(Path(psutil.__file__))!=proof['module_sha256'] or sha(native)!=proof['native_binary_sha256']:raise ValueError('Pinned actual worker psutil environment differs')


def worker(stage,stop_at):
    stage=permitted(stage);cfg=read(stage/'config.json');prepared=permitted(cfg['prepared']);m=read(prepared/'manifest.json');worker_identity_guard(stage,cfg,m,stop_at);m=manifest_at(prepared,check_inputs=False)
    runtime.check_bindings({str(prepared/'manifest.json'):cfg['manifest_sha256'],str(prepared/'activation-consumed.json'):cfg['activation_sha256']})
    phase=cfg['phase'];labels=permitted(m['labels_path']);plans=prepared/'simulation/plans.json'
    base={prepared/'manifest.json',prepared/'manifest-freeze.json',prepared/'activation-consumed.json',prepared/'inputs/source-index.json',prepared/'inputs/identities.json'}
    allowed=set(base);privileged=phase in ['simulation','scoring'];labels_available=False
    if phase=='predict':allowed|={permitted(cfg['request_path']),permitted(cfg['request']['media_path'])}
    else:
        allowed|={prepared/'initial-lock.json',prepared/'reply-lock.json',prepared/'crop-lock.json',prepared/'simulation/plans.json',prepared/'simulation/result.json'}
        allowed|={p for directory in ['initials','crops'] for p in (prepared/directory).glob('*/*') if p.is_file()}
        allowed|={p for p in (prepared/'requests').glob('*.json')}
    source_paths={Path(p).resolve() for p in m['source_sha256']};cache=prepared/'feature-cache'
    denied_libraries=['torch','numpy','scipy','clip','tensorflow','transformers','sklearn','jax']
    if m['mode']=='synthetic' and any(name in sys.modules for name in denied_libraries):raise RuntimeError('Synthetic worker loaded numerical/model library')
    def boundary(event,args):
        if event in ['socket.connect','socket.bind']:raise PermissionError('Batch workers forbid network')
        if event=='import' and m['mode']=='synthetic' and args[0].split('.')[0] in denied_libraries:raise PermissionError('No model/numerical libraries in synthetic workers')
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0]))
            if 'Confidential' in path.parts:raise PermissionError('Confidential forbidden')
            path=path.resolve()
            if 'Confidential' in path.parts:raise PermissionError('Confidential forbidden')
            if path==labels:
                if not labels_available:raise PermissionError('Fitting labels unavailable before complete initial lock')
                return
            if phase=='predict' and (path==plans or path==prepared/'reply-lock.json'):raise PermissionError('Privileged reply plans unavailable to inference')
            if any(path.is_relative_to(ROOT/name) for name in ['data','reports','protocols']):raise PermissionError('Unrelated data/reports/protocols forbidden')
            if path.is_relative_to(ROOT) and path not in allowed and path not in source_paths and not path.is_relative_to(stage) and not path.is_relative_to(cache) and not path.is_relative_to((ROOT/'.venv').resolve()):raise PermissionError('Only explicit phase inputs, source/model assets and owned cache allowed')
    sys.addaudithook(boundary)
    if time.time()>=stop_at:raise TimeoutError('Batch worker cutoff')
    if phase=='predict':
        proof={}
        for name,path in [('labels_refused',labels),('reply_plans_refused',plans)]:
            if m['scenario']=='worker_label_probe' and name=='labels_refused' or m['scenario']=='worker_reply_probe' and name=='reply_plans_refused':path.read_bytes()
            try:path.read_bytes()
            except PermissionError:proof[name]=True
            else:raise RuntimeError('Privileged inference input unexpectedly readable')
        if read(cfg['request_path'])!=cfg['request']:raise ValueError('Request bytes differ')
        if m['scenario']=='environment_probe':
            dependency=ROOT/'.venv/pyvenv.cfg';payload=dependency.read_bytes();write(stage/'environment-probe.json',dict(dependency_read=True,sha256=hashlib.sha256(payload).hexdigest()))
            raise RuntimeError('Synthetic dependency probe completed; stop family without models')
        from clarify_video.studio_model import run_request
        run_request(cfg['request'],stage,stop_at);write(stage/'boundary-proof.json',proof)
    elif phase=='simulation':
        validate_initial_lock(prepared,m);labels_available=True;simulate_locked(prepared,m,stage)
    elif phase=='scoring':
        validate_initial_lock(prepared,m);validate_reply_lock(prepared,m)
        if read(prepared/'crop-lock.json')!=crop_fields(prepared,m):raise ValueError('Crop lock differs before scoring label release')
        labels_available=True;score_locked(prepared,m,stage)
    else:raise ValueError('Unknown worker phase')


def run_controller(prepared,stage_name,phase,request_path=None):
    import psutil
    from clarify_video import scoped_supervision as supervisor
    prepared=permitted(prepared);m=manifest_at(prepared,check_inputs=False);activation=read(prepared/'activation-consumed.json');owner=activation['owner']
    if not supervisor.alive(owner) or os.getppid()!=owner['pid']:raise ValueError('Owned batch parent must remain alive')
    if phase=='predict':
        request_path=permitted(request_path);request=read(request_path)
        if request_path!=prepared/'requests'/(stage_name+'.json'):raise ValueError('Canonical request required')
        if stage_name.startswith('initial-'):
            number=int(stage_name.removeprefix('initial-'));rows,_=dataset(prepared,m)
            if not 0<=number<70 or request!=request_for(prepared,m,rows[number],[0.,rows[number]['duration']],'initial'):raise ValueError('Exact original request identity required')
            stage=prepared/'initials'/stage_name
        elif stage_name.startswith('crop-'):
            plans=validate_reply_lock(prepared,m);number=int(stage_name.removeprefix('crop-'))
            if not 0<=number<len(plans['crops']) or request!=plans['crops'][number]['request']:raise ValueError('Exact frozen crop request required')
            stage=prepared/'crops'/stage_name
        else:raise ValueError('Known prediction stage required')
        runtime.check_bindings({request['media_path']:request['video_sha256']})
    elif phase in ['simulation','scoring']:
        if stage_name!=phase:raise ValueError('Canonical privileged phase required')
        validate_initial_lock(prepared,m);stage=prepared/phase;request=None
    else:raise ValueError('Known phase required')
    state=read(prepared/'ledger/state.json');deadline=datetime.fromisoformat(activation['hard_stop_at']).timestamp()
    remaining_worker=7200-state['heavy_process_wall_seconds_used']
    seconds=min(150.,remaining_worker-CONTROLLER_RESERVE,deadline-time.time()-CONTROLLER_RESERVE)
    if state['status']!='idle' or state['active_stage'] is not None or seconds<=1 or shutil.disk_usage(prepared).free<5000000000:raise ValueError('Batch ledger/window/disk is stopped; no continuation')
    if m['scenario']=='controller_hang':time.sleep(60)
    recipe=dict(worker_script=str(Path(__file__).resolve()),qa=m['mode']=='synthetic',source_sha256=m['source_sha256'],prepared=str(prepared),manifest_sha256=sha(prepared/'manifest.json'),activation_sha256=sha(prepared/'activation-consumed.json'),phase=phase,request=request,request_path=str(request_path) if request_path else None,owner=owner)
    mutex=COURSE/'outputs/phase2-pilots-20261015/compute.lock';mutex.parent.mkdir(parents=True,exist_ok=True)
    with mutex.open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        receipt=supervisor.run_stage(stage,recipe,seconds,ROOT/'.venv/bin/python' if m['mode']=='live' else Path(sys.executable),COURSE,prepared/'ledger',stop_check=lambda:None if supervisor.alive(owner) else 'batch_parent_ended')
    print(json.dumps(receipt));return receipt


def stage_call(prepared,stage_name,phase,request_path=None):
    from clarify_video import scoped_supervision as supervisor
    activation=read(prepared/'activation-consumed.json');until=datetime.fromisoformat(activation['hard_stop_at']).timestamp()
    state=read(prepared/'ledger/state.json');available=min(7200-state['heavy_process_wall_seconds_used'],until-time.time())
    if available<=CONTROLLER_RESERVE+1:raise ValueError('Insufficient family/controller/cleanup reserve; no new stage admitted')
    timeout=min(155.,available-25.)
    command=[sys.executable,'-B',str(Path(__file__).resolve()),'--stage-controller','--prepared',str(prepared),'--stage-name',stage_name,'--phase',phase]
    if request_path is not None:command+=['--request-path',str(request_path)]
    stage=prepared/phase if phase in ['simulation','scoring'] else prepared/('initials' if stage_name.startswith('initial-') else 'crops')/stage_name
    began=time.monotonic();process=None
    try:
        with (prepared/'controller-logs'/ (stage_name+'.log')).open('x') as log:
            process=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
            import psutil
            write(prepared/'controller-identities'/(stage_name+'.json'),supervisor.identity(psutil.Process(process.pid)))
            try:process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                process.terminate()
                try:process.wait(timeout=20)
                except subprocess.TimeoutExpired:process.kill();process.wait(timeout=5)
                raise TimeoutError('Owned stage controller deadline')
    finally:
        state=read(prepared/'ledger/state.json')
        worker_wall=read(stage/'control.json')['wall_seconds'] if (stage/'control.json').exists() else 0.
        overhead=max(0.,time.monotonic()-began-worker_wall)
        if (process is None or process.returncode!=0) and state['active_stage'] is None:state['status']='failed'
        state['stage_receipts'].append(dict(kind='stage_controller_overhead',stage=stage_name,wall_seconds=overhead));state['heavy_process_wall_seconds_used']+=overhead
        supervisor.save(prepared/'ledger/state.json',state)
    if process.returncode!=0:raise RuntimeError('Stage failed; preserve controller log and stop family: '+stage_name)
    receipt=read(stage/'control.json')
    if receipt['status']!='complete' or not receipt['cleanup']['clean'] or receipt['cleanup']['forced']:raise RuntimeError('Stage ended unsuccessfully: '+stage_name)
    return receipt


def archive_sources(prepared,m):
    folder=prepared/'frozen-source';folder.mkdir();entries=[]
    for original,expected in m['source_sha256'].items():
        path=Path(original)
        if path.suffix in ['.pt','.ckpt','.gz']:continue
        relative=path.relative_to(ROOT);destination=folder/relative;destination.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,destination)
        if sha(destination)!=expected:raise ValueError('Source changed before close archive')
        entries.append(dict(original_path=original,archive_path=str(destination.relative_to(prepared)),sha256=expected))
    write(prepared/'frozen-source-index.json',dict(files=entries,manifest_sha256=sha(prepared/'manifest.json')))


def retain_unpublished_score(prepared,ending):
    """Seal a failed family's provisional outputs as bytes, never as accuracy."""
    folder=prepared/'scoring'
    if ending['status']=='complete' or not (folder/'result.json').exists():return
    ending['quality_scored']=False;ending['score_disposition']='computed_but_not_published'
    ending['score_nonpublication_reason']=ending['error'] if 'error' in ending else dict(type='InvalidResourceEnding',reason='Family cap or cutoff did not admit completed publication')
    ending['unpublished_score_sha256']={str(permitted(path)):sha(permitted(path)) for path in sorted(folder.iterdir()) if path.is_file()}


def verify_unpublished_score(prepared,ending):
    if ending['quality_scored'] or ending['score_disposition']!='computed_but_not_published':raise ValueError('Incomplete scorer artifacts must remain unpublished')
    folder=prepared/'scoring';current={str(permitted(path)):sha(permitted(path)) for path in sorted(folder.iterdir()) if path.is_file()}
    if str(folder/'result.json') not in ending['unpublished_score_sha256'] or current!=ending['unpublished_score_sha256']:raise ValueError('Unpublished scorer artifact bytes changed')
    return dict(sealed_artifacts=len(current),quality_published=False)


def execute(prepared,instruction,hard_stop):
    import psutil
    from clarify_video import scoped_supervision as supervisor
    prepared=permitted(prepared);m=manifest_at(prepared);rows,identities=dataset(prepared,m)
    if (prepared/'activation-consumed.json').exists():raise ValueError('Batch activation consumed; no retry/reset')
    now=datetime.now(timezone.utc);cutoff=datetime.fromisoformat(hard_stop)
    if cutoff.tzinfo is None or not now+timedelta(seconds=180)<cutoff<=now+timedelta(hours=2) or not instruction.strip():raise ValueError('Fresh bounded cutoff/instruction required')
    supervisor.child_identities(supervisor.identity(psutil.Process()))
    if shutil.disk_usage(prepared).free<5000000000:raise ValueError('Disk reserve')
    with (prepared/'batch-execution.lock').open('a') as claim:
        fcntl.flock(claim,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (prepared/'activation-consumed.json').exists():raise ValueError('Batch activation consumed')
        write(prepared/'activation-consumed.json',dict(manifest_sha256=sha(prepared/'manifest.json'),instruction=instruction,owner=supervisor.identity(psutil.Process()),created_at=now.isoformat(),hard_stop_at=cutoff.isoformat()))
        ledger=prepared/'ledger';ledger.mkdir();(prepared/'controller-logs').mkdir();(prepared/'controller-identities').mkdir()
        write(ledger/'plan.json',dict(research_memo=str(PROTOCOL.relative_to(COURSE)),research_memo_sha256=sha(PROTOCOL),session_max_seconds=7200,aggregate_heavy_process_wall_seconds=7200,sampled_process_tree_memory_bytes=3000000000,cpu_threads=2))
        supervisor.save(ledger/'state.json',dict(status='idle',active_stage=None,plan_sha256=sha(ledger/'plan.json'),heavy_process_wall_seconds_used=7190. if m['scenario']=='small_remaining' else 7158. if m['scenario']=='controller_hang' else 1200.,stage_receipts=[dict(kind='setup_QA',wall_seconds=900.),dict(kind='verification_report_reserve',wall_seconds=300.)]+([dict(kind='synthetic_prior_consumed',wall_seconds=5990. if m['scenario']=='small_remaining' else 5958.)] if m['scenario'] in ['small_remaining','controller_hang'] else [])))
        os.environ.update(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2')
        ending=dict(status='incomplete',source_count=70,episode_count=140,initial_labels_exposed=False,quality_scored=False,actual_initial_calls=0,actual_crop_calls=0,real_model_calls=0,
                    dispositions={episode:'not_attempted' for episode in identities},automatic_retry=False)
        began=time.monotonic()
        try:
            for number,row in enumerate(rows):
                name=f'initial-{number:03}';request=prepared/'requests'/(name+'.json');write(request,request_for(prepared,m,row,[0.,row['duration']],'initial'))
                stage_call(prepared,name,'predict',request);ending['actual_initial_calls']+=1
            write(prepared/'initial-lock.json',initial_fields(prepared,m));validate_initial_lock(prepared,m)
            ending['initial_labels_exposed']=True;stage_call(prepared,'simulation','simulation')
            write(prepared/'reply-lock.json',dict(initial_lock_sha256=sha(prepared/'initial-lock.json'),plans_sha256=sha(prepared/'simulation/plans.json'),result_sha256=sha(prepared/'simulation/result.json'),episodes=140))
            plans=validate_reply_lock(prepared,m)
            for number,crop in enumerate(plans['crops']):
                name=f'crop-{number:03}';request=prepared/'requests'/(name+'.json');write(request,crop['request']);stage_call(prepared,name,'predict',request);ending['actual_crop_calls']+=1
            write(prepared/'crop-lock.json',crop_fields(prepared,m));stage_call(prepared,'scoring','scoring')
            scored=read(prepared/'scoring/result.json')
            if scored['score']['episode_count']!=140:raise ValueError('Full140 denominator required')
            ending.update(status='complete',quality_scored=True,dispositions={episode:'completed' for episode in identities},score_sha256=sha(prepared/'scoring/result.json'),records_sha256=sha(prepared/'scoring/records.json'))
        except Exception as error:ending['error']=dict(type=type(error).__name__,reason=str(error))
        finally:
            state=read(ledger/'state.json');elapsed=time.monotonic()-began;worker=state['heavy_process_wall_seconds_used']-1200.;overhead=max(0.,elapsed-worker)
            state['stage_receipts'].append(dict(kind='controller_overhead',wall_seconds=overhead));state['heavy_process_wall_seconds_used']+=overhead;supervisor.save(ledger/'state.json',state)
        results=[read(path) for directory in ['initials','crops'] for path in (prepared/directory).glob('*/result.json')]
        ending['controller_identity_sha256']={str(path):sha(path) for path in (prepared/'controller-identities').glob('*.json')}
        ending.update(actual_initial_calls=len(list((prepared/'initials').glob('*/control.json'))),actual_crop_calls=len(list((prepared/'crops').glob('*/control.json'))),real_model_calls=sum(r['real_model_calls'] for r in results),charged_seconds=state['heavy_process_wall_seconds_used'],execution_controller_seconds=elapsed,ledger_sha256=sha(ledger/'state.json'))
        failed_predictions=sum(read(path)['status']!='complete' for directory in ['initials','crops'] for path in (prepared/directory).glob('*/control.json'))
        ending['recorded_real_model_calls']=ending['real_model_calls'];ending['failed_prediction_attempts_unknown_head_calls']=failed_predictions if m['mode']=='live' else 0
        if m['mode']=='live' and failed_predictions:ending['real_model_calls']=None
        if ending['charged_seconds']>7200 or time.time()>=cutoff.timestamp():
            ending['status']='incomplete';ending['quality_scored']=False;ending['score_disposition']='computed_but_not_published_resource_ending_invalid' if (prepared/'scoring/result.json').exists() else 'not_computed'
        if ending['status']!='complete':
            for number,row in enumerate(rows):
                path=prepared/'initials'/f'initial-{number:03}'/'control.json'
                if path.exists():
                    disposition='initial_completed_not_scored' if read(path)['status']=='complete' else 'failed_initial'
                    for episode,identity in identities.items():
                        if identity['source_video_id']==row['source_video_id']:ending['dispositions'][episode]=disposition
        if ending['status']!='complete' and (prepared/'reply-lock.json').exists():
            frozen=read(prepared/'simulation/plans.json')
            for episode in identities:
                key=frozen['episode_crops'].get(episode)
                if key is None:ending['dispositions'][episode]='initial_completed_no_crop_required_not_scored';continue
                number=next(i for i,crop in enumerate(frozen['crops']) if crop['key']==key);control=prepared/'crops'/f'crop-{number:03}'/'control.json'
                ending['dispositions'][episode]='crop_not_attempted' if not control.exists() else 'crop_completed_not_scored' if read(control)['status']=='complete' else 'crop_failed'
        retain_unpublished_score(prepared,ending)
        archive_sources(prepared,m);write(prepared/'ending.json',ending)
        return ending


def verify(prepared):
    from clarify_video import scoped_supervision as supervisor
    prepared=permitted(prepared);m=manifest_at(prepared);ending=read(prepared/'ending.json');state=read(prepared/'ledger/state.json')
    if state['active_stage'] is not None or state['status'] not in ['idle','failed'] or ending['ledger_sha256']!=sha(prepared/'ledger/state.json') or state['plan_sha256']!=sha(prepared/'ledger/plan.json') or state['heavy_process_wall_seconds_used']!=ending['charged_seconds'] or ending['charged_seconds']>7200 or abs(sum(r['wall_seconds'] for r in state['stage_receipts'])-ending['charged_seconds'])>1e-6:raise ValueError('Closed immutable resource arithmetic required')
    runtime.check_bindings(ending['controller_identity_sha256'])
    owner=read(prepared/'activation-consumed.json')['owner'];identities={(owner['pid'],owner['created']):owner};controls=[]
    for path in ending['controller_identity_sha256']:
        item=read(path);identities[item['pid'],item['created']]=item
    for path in sorted(prepared.glob('**/control.json')):
        control=read(path);stage=path.parent;config=read(stage/'config.json')
        if control not in state['stage_receipts'] or sha(stage/'config.json')!=control['config_sha256'] or config['manifest_sha256']!=sha(prepared/'manifest.json') or config['activation_sha256']!=sha(prepared/'activation-consumed.json') or config['source_sha256']!=m['source_sha256'] or not control['cleanup']['clean'] or control['peak_tree_rss_bytes']>3000000000:raise ValueError('Stage control/source/cleanup binding differs')
        for item in read(stage/'owned-processes.json'):identities[item['pid'],item['created']]=item
        launch=read(stage/'launch.json');identities[launch['supervisor_pid'],launch['supervisor_create_time']]=dict(pid=launch['supervisor_pid'],created=launch['supervisor_create_time']);controls.append(control)
    if any(supervisor.alive(item) for item in identities.values()):raise ValueError('Owned process remains alive')
    index=read(prepared/'frozen-source-index.json')
    for entry in index['files']:
        if sha(permitted(prepared/entry['archive_path']))!=entry['sha256'] or m['source_sha256'][entry['original_path']]!=entry['sha256']:raise ValueError('Archived source differs')
    if ending['status']=='complete':
        if state['status']!='idle' or any(c['status']!='complete' for c in controls):raise ValueError('Complete batch cannot contain a failed stage')
        validate_initial_lock(prepared,m);plans=validate_reply_lock(prepared,m)
        if read(prepared/'crop-lock.json')!=crop_fields(prepared,m):raise ValueError('Crop lock differs')
        final=read(prepared/'scoring/result.json');records=read(prepared/'scoring/records.json');labels=read(m['labels_path']);_,identities_data=dataset(prepared,m)
        from clarify_video.studio_routing import score,complete_episode
        expected={episode:dict(disposition='completed',result=complete_episode(plan,read(prepared/'crop-lock.json')['predictions'][plans['episode_crops'][episode]] if episode in plans['episode_crops'] else None)) for episode,plan in plans['plans'].items()}
        expected_score=score(records,labels,m['source_order'],identities_data)
        if sha(prepared/'scoring/tail-diagnostics.json')!=final['tail_diagnostics_sha256'] or read(prepared/'scoring/tail-diagnostics.json')!=tail_diagnostics(expected_score,labels,identities_data,m['canonicalization']['synthetic_tails']):raise ValueError('Separate tail diagnostic reconstruction differs')
        if records!=expected or expected_score!=final['score'] or sha(prepared/'scoring/episode-policy.csv')!=final['csv_sha256'] or sha(prepared/'scoring/records.json')!=final['records_sha256'] or sha(prepared/'scoring/prediction-lock.json')!=final['prediction_lock_sha256'] or read(prepared/'scoring/prediction-lock.json')!=dict(episodes=140,records_sha256=sha(prepared/'scoring/records.json'),crop_lock_sha256=sha(prepared/'crop-lock.json')) or ending['score_sha256']!=sha(prepared/'scoring/result.json'):raise ValueError('Locked full140 scoring reconstruction differs')
    elif (prepared/'scoring/result.json').exists():verify_unpublished_score(prepared,ending)
    elif ending['quality_scored']:raise ValueError('Incomplete execution must not publish full accuracy')
    return dict(status='verified',run_outcome=ending['status'],source_count=70,episode_count=140,owned_processes_alive=0,owned_processes_ended=len(identities),charged_seconds=ending['charged_seconds'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    if '--worker' in sys.argv:
        parser.add_argument('--worker',action='store_true');parser.add_argument('--output',type=Path,required=True);parser.add_argument('--stop-at',type=float,required=True);a=parser.parse_args();worker(a.output,a.stop_at);return
    if '--stage-controller' in sys.argv:
        parser.add_argument('--stage-controller',action='store_true');parser.add_argument('--prepared',type=Path,required=True);parser.add_argument('--stage-name',required=True);parser.add_argument('--phase',required=True);parser.add_argument('--request-path',type=Path);a=parser.parse_args();receipt=run_controller(a.prepared,a.stage_name,a.phase,a.request_path);raise SystemExit(0 if receipt['status']=='complete' else 1)
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('prepare');p.add_argument('--output',type=Path,required=True);p.add_argument('--mode',choices=['synthetic','live'],default='synthetic');p.add_argument('--normalized',type=Path);p.add_argument('--canonicalized',type=Path);p.add_argument('--readiness',type=Path);p.add_argument('--scenario',choices=SCENARIOS,default='normal')
    for name in ['execute','privileged-simulate','verify']:
        p=sub.add_parser(name);p.add_argument('--prepared',type=Path,required=True)
        if name=='execute':p.add_argument('--instruction',required=True);p.add_argument('--hard-stop-at',required=True)
    a=parser.parse_args()
    if a.command=='prepare':result=prepare(a.output,a.mode,a.normalized,a.readiness,a.scenario,a.canonicalized)
    elif a.command=='execute':result=execute(a.prepared,a.instruction,a.hard_stop_at)
    elif a.command=='verify':result=verify(a.prepared)
    else:
        prepared=permitted(a.prepared);m=manifest_at(prepared,False)
        if m['mode']!='synthetic':raise ValueError('Production privileged simulation is supervised-only')
        validate_initial_lock(prepared,m)
        raise ValueError('Privileged simulation is supervised-only; public command is a synthetic pre-lock refusal probe')
    print(json.dumps(result,indent=2,allow_nan=False))
    if a.command=='execute' and result['status']!='complete':raise SystemExit(1)


if __name__=='__main__':main()
