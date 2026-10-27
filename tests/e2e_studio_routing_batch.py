"""Full synthetic70/140 batch proof; no actual parent/labels/media/models.

Failures: target exposure before complete initial lock; unbound inputs/source;
replay/stale authority; hidden crop duplication; worker reading privileged plans;
missing denominators and unsupported accuracy after incomplete execution.
"""
import argparse
import os
import time
from datetime import datetime,timedelta,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1];CLI=ROOT/'scripts/run_studio_routing_benchmark.py'


def run(output):
    output.mkdir(parents=True,exist_ok=False);checks=[]
    def command(name,*args,valid=True,timeout=240):
        r=subprocess.run([sys.executable,'-B',str(CLI),*map(str,args)],capture_output=True,text=True,timeout=timeout)
        (output/(name+'.log')).write_text(r.stdout+r.stderr);assert (r.returncode==0)==valid,r.stdout+r.stderr
        return json.loads(r.stdout) if valid else r
    cutoff=(datetime.now(timezone.utc)+timedelta(minutes=15)).isoformat()
    for probe_flag,name in [('--probe-artifacts','opaque-artifacts'),('--probe-release','release-inputs'),('--probe-tails','tail-diagnostics'),('--probe-canonical-metadata','canonical-metadata'),('--probe-canonical-closed','canonical-closed'),('--probe-canonical-block','canonical-readiness')]:
        checked=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),probe_flag,'--output',str(output/name)],capture_output=True,text=True,timeout=180 if name=='canonical-closed' else 10)
        (output/(name+'.log')).write_text(checked.stdout+checked.stderr);assert checked.returncode==0,checked.stdout+checked.stderr
    checks.append('referenced cache/crop bytes are hash-bound and derivative/target SHA failures stop privileged release before parsing')
    checks.append('closed canonical70stage retains original+derivative provenance; malformed joins/hash/class/shrink are refused before media access')
    checks.append('exact rational tail target/selected episode+source diagnostics retain140denominator and exclude no observations')
    checks.append('live prepare requires canonicalized media and current six-receipt source-bound readiness before any production access')
    for scenario in ['small_remaining','environment_probe']:
        limited=output/scenario;command(scenario+'-prepare','prepare','--output',limited,'--scenario',scenario)
        command(scenario+'-execute','execute','--prepared',limited,'--instruction','Synthetic admission/dependency proof','--hard-stop-at',cutoff,valid=False)
        if scenario=='small_remaining':
            assert not (limited/'initials').exists() and not list((limited/'controller-logs').glob('*.log'))
            assert json.loads((limited/'ending.json').read_text())['actual_initial_calls']==0
        else:
            assert json.loads((limited/'initials/initial-000/environment-probe.json').read_text())['dependency_read']
    checks.append('insufficient familyreserve admits no stage; exactowned videoenvironment files are readable without model loading')
    hanging=output/'controller-hang';command('hang-prepare','prepare','--output',hanging,'--scenario','controller_hang')
    command('hang-execute','execute','--prepared',hanging,'--instruction','Synthetic bounded controller timeout','--hard-stop-at',cutoff,valid=False)
    timed=json.loads((hanging/'ending.json').read_text())
    assert timed['actual_initial_calls']==0 and timed['execution_controller_seconds']<43 and timed['charged_seconds']<=7200
    assert timed['error']['type']=='TimeoutError' and not (hanging/'initial-lock.json').exists()
    assert command('hang-verify','verify','--prepared',hanging)['run_outcome']=='incomplete'
    checks.append('controller timeout and its20+5second cleanup fit the remaining family budget without launching a modelworker')
    probe=output/'privileged-probe'
    command('probe-prepare','prepare','--output',probe,'--scenario','worker_label_probe')
    command('probe-execute','execute','--prepared',probe,'--instruction','Synthetic forbidden label read','--hard-stop-at',cutoff,valid=False)
    stopped=json.loads((probe/'ending.json').read_text());state=json.loads((probe/'ledger/state.json').read_text())
    assert any(r.get('kind')=='stage_controller_overhead' for r in state['stage_receipts'])
    assert stopped['status']=='incomplete' and not stopped['initial_labels_exposed'] and not stopped['quality_scored']
    assert not (probe/'initial-lock.json').exists() and not (probe/'scoring').exists()
    assert len(stopped['dispositions'])==140 and list(stopped['dispositions'].values()).count('failed_initial')==2
    assert stopped['real_model_calls']==0
    assert command('probe-verify','verify','--prepared',probe)['run_outcome']=='incomplete'
    replay_worker=subprocess.run([sys.executable,'-B',str(CLI),'--worker','--output',str(probe/'initials/initial-000'),'--stop-at',str(time.time()+60)],capture_output=True,text=True,timeout=10)
    (output/'worker-entry-replay.log').write_text(replay_worker.stdout+replay_worker.stderr)
    assert replay_worker.returncode and 'Live current batch owner/activation required' in replay_worker.stderr
    command('probe-replay','execute','--prepared',probe,'--instruction','No retry','--hard-stop-at',cutoff,valid=False)
    checks.append('actual forbidden workerlabelread stopsfamilybeforeinitiallock/labelsimulation/scoring, chargesoverhead and keeps140dispositions')
    trap=output/'label-trap';command('trap-prepare','prepare','--output',trap,'--scenario','trap_labels')
    denied=command('trap-simulate','privileged-simulate','--prepared',trap,valid=False)
    assert 'Complete70 initial-lock required' in denied.stderr and not (trap/'simulation').exists()
    checks.append('standalone privileged phase refuses missing initial lock before touching deliberately invalid target JSON')
    for scenario in ['worker_reply_probe','stale','source','manifest','readiness']:
        if scenario=='readiness':
            absent=output/'unready-live';denied=command('unready-live','prepare','--output',absent,'--mode','live',valid=False)
            assert 'readiness' in denied.stderr and not absent.exists();continue
        bad=output/scenario;command(scenario+'-prepare','prepare','--output',bad,'--scenario',scenario if scenario=='worker_reply_probe' else 'normal')
        manifest_path=bad/'manifest.json'
        if scenario=='source':
            changed=json.loads(manifest_path.read_text());changed['source_sha256'][str(CLI)]='0'*64;manifest_path.write_text(json.dumps(changed));(bad/'manifest-freeze.json').write_text(json.dumps(dict(manifest_sha256=hashlib.sha256(manifest_path.read_bytes()).hexdigest())))
        elif scenario=='manifest':
            with manifest_path.open('a') as stream:stream.write(' ')
        when=(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat() if scenario=='stale' else cutoff
        command(scenario+'-execute','execute','--prepared',bad,'--instruction','Synthetic refused stage','--hard-stop-at',when,valid=False)
        if scenario=='worker_reply_probe':
            assert not (bad/'initial-lock.json').exists() and not (bad/'scoring').exists()
            assert json.loads((bad/'ending.json').read_text())['actual_initial_calls']==1
        else:assert not (bad/'activation-consumed.json').exists()
    checks.append('inference also denies replyplans; source/manifest/stale/live-readiness refusals occur before processing')
    slow=output/'parent-death';command('parent-death-prepare','prepare','--output',slow,'--scenario','slow')
    with (output/'parent-death-execute.log').open('w') as log:
        process=subprocess.Popen([sys.executable,'-B',str(CLI),'execute','--prepared',str(slow),'--instruction','Synthetic owned parent-death proof','--hard-stop-at',cutoff],stdout=log,stderr=subprocess.STDOUT)
        stage=slow/'initials/initial-000';until=time.time()+15
        while not (stage/'owned-processes.json').exists():
            assert process.poll() is None and time.time()<until;time.sleep(.02)
        time.sleep(.2);process.terminate();process.wait(timeout=15)
        until=time.time()+15
        while not (stage/'control.json').exists():assert time.time()<until;time.sleep(.05)
    sys.path.insert(0,str(ROOT/'src'))
    from clarify_video import scoped_supervision as supervisor
    control=json.loads((stage/'control.json').read_text());launch=json.loads((stage/'launch.json').read_text());owned=json.loads((stage/'owned-processes.json').read_text())
    owned.append(dict(pid=launch['supervisor_pid'],created=launch['supervisor_create_time']))
    until=time.time()+10
    while any(supervisor.alive(item) for item in owned):assert time.time()<until;time.sleep(.05)
    parent_state=json.loads((slow/'ledger/state.json').read_text())
    assert control['status']=='failed' and control['termination_reason']=='batch_parent_ended' and control['cleanup']['clean']
    assert parent_state['status']=='failed' and parent_state['active_stage'] is None and not (slow/'scoring').exists()
    command('parent-death-replay','execute','--prepared',slow,'--instruction','No retry after parent death','--hard-stop-at',cutoff,valid=False)
    checks.append('terminating only the recorded outer execute process stops controller/model descendants, preserves failed ledger and blocks replay')
    prepared=output/'full'
    command('prepare','prepare','--output',prepared)
    cutoff=(datetime.now(timezone.utc)+timedelta(minutes=15)).isoformat()
    result=command('execute','execute','--prepared',prepared,'--instruction','Synthetic full denominator E2E only','--hard-stop-at',cutoff)
    assert result['status']=='complete' and result['source_count']==70 and result['episode_count']==140
    assert result['actual_initial_calls']==70 and result['actual_crop_calls']==140 and result['real_model_calls']==0
    scored=json.loads((prepared/'scoring/result.json').read_text())['score']
    assert scored['policies']['filter']['hits']==0 and scored['policies']['original']['hits']==0
    assert scored['policies']['recover_if_empty']['hits']==70 and scored['policies']['always_search']['hits']==70
    assert scored['policies']['recover_if_empty']['logical_retrieval_calls']==280
    verified=command('verify','verify','--prepared',prepared)
    assert verified['status']=='verified' and verified['episode_count']==140 and verified['owned_processes_alive']==0
    checks.append('full70initial+140distinctsharedcrops preserve140denominator and independent known70/140rescue count')
    command('replay','execute','--prepared',prepared,'--instruction','no retry','--hard-stop-at',cutoff,valid=False)
    checks.append('consumed family cannot execute again')
    crop_failure=output/'crop-failure';command('crop-failure-prepare','prepare','--output',crop_failure,'--scenario','crop_failure')
    command('crop-failure-execute','execute','--prepared',crop_failure,'--instruction','Synthetic firstcrop failure no continuation','--hard-stop-at',cutoff,valid=False)
    failed_crop=json.loads((crop_failure/'ending.json').read_text())
    assert failed_crop['actual_initial_calls']==70 and failed_crop['actual_crop_calls']==1 and failed_crop['quality_scored'] is False
    assert list(failed_crop['dispositions'].values()).count('crop_failed')==1 and list(failed_crop['dispositions'].values()).count('crop_not_attempted')==139
    assert command('crop-failure-verify','verify','--prepared',crop_failure)['run_outcome']=='incomplete'
    checks.append('first required crop failure stops entire family and preserves140 per-intent crop dispositions without a score')
    sys.path.insert(0,str(ROOT/'scripts'))
    from run_studio_routing_benchmark import retain_unpublished_score
    fault_paths={name:prepared/name for name in ['ending.json','ledger/state.json','scoring/control.json','scoring/result.json']};fault_original={name:path.read_bytes() for name,path in fault_paths.items()}
    try:
        control=json.loads(fault_original['scoring/control.json']);old_control=dict(control);control.update(status='failed',termination_reason='synthetic_post_score_supervisor_failure');fault_paths['scoring/control.json'].write_text(json.dumps(control))
        ledger=json.loads(fault_original['ledger/state.json']);ledger['status']='failed';ledger['stage_receipts']=[control if row==old_control else row for row in ledger['stage_receipts']];fault_paths['ledger/state.json'].write_text(json.dumps(ledger))
        post=json.loads(fault_original['ending.json']);post.update(status='incomplete',quality_scored=False,error=dict(type='RuntimeError',reason='Synthetic post-score closed supervisor failure'),ledger_sha256=hashlib.sha256(fault_paths['ledger/state.json'].read_bytes()).hexdigest())
        retain_unpublished_score(prepared,post);fault_paths['ending.json'].write_text(json.dumps(post))
        assert post['score_disposition']=='computed_but_not_published' and len(post['unpublished_score_sha256'])>=5
        assert command('postscore-incomplete-verify','verify','--prepared',prepared)['run_outcome']=='incomplete'
        fault_paths['scoring/result.json'].write_bytes(fault_original['scoring/result.json']+b' ')
        denied=command('postscore-byte-tamper','verify','--prepared',prepared,valid=False)
        assert 'Unpublished scorer artifact bytes changed' in denied.stderr
        (output/'postscore-result-tamper-preserved.json').write_bytes(fault_paths['scoring/result.json'].read_bytes())
        (output/'postscore-incomplete-preserved.json').write_bytes(fault_paths['ending.json'].read_bytes())
    finally:
        for name,path in fault_paths.items():path.write_bytes(fault_original[name])
    checks.append('post-score failed control stays incomplete; provisional artifacts are byte-sealed and tampering rejects without metric recomputation')
    shared=output/'shared-reply';command('shared-prepare','prepare','--output',shared,'--scenario','shared_reply')
    shared_result=command('shared-execute','execute','--prepared',shared,'--instruction','Synthetic same-reply ROI sharing proof','--hard-stop-at',cutoff)
    assert shared_result['actual_initial_calls']==70 and shared_result['actual_crop_calls']==70
    plans=json.loads((shared/'simulation/plans.json').read_text())
    assert len(plans['plans'])==140 and len(plans['crops'])==70 and all(len(crop['episodes'])==2 for crop in plans['crops'])
    assert command('shared-verify','verify','--prepared',shared)['episode_count']==140
    checks.append('equal newly simulated replies retain both intents but deduplicate exact source/query/media/checkpoint/ROI to70 shared crops')
    sys.path.insert(0,str(ROOT/'scripts'))
    from run_studio_routing_benchmark import source_bindings
    final=dict(status='passed',check_count=len(checks),checks=checks,synthetic_only=True,real_model_calls=0,actual_parent_access=False,source_sha256=source_bindings('synthetic'))
    (output/'receipt.json').write_text(json.dumps(final,indent=2)+'\n');return final


def probe_artifacts(output):
    output.mkdir(parents=True,exist_ok=False)
    sys.path[:0]=[str(ROOT/'scripts')]
    from run_studio_routing_benchmark import stage_artifacts,value_sha
    prepared=output/'owned';stage=prepared/'crops/crop-000';stage.mkdir(parents=True)
    prediction=dict(query='synthetic',duration=12.,video_sha256='a'*64,checkpoint_sha256='b'*64,backend='moment_detr',region=[6.,12.],candidates=[dict(start=8.,end=10.,score=.9)])
    recipe=dict(query='synthetic',region=[6.,12.],original_media_sha256='a'*64)
    cache=prepared/'feature-cache'/value_sha(recipe);cache.mkdir(parents=True);features=cache/'features.npz';features.write_bytes(b'opaque fake array, never numpy decoded')
    def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
    meta=cache/'manifest.json';meta.write_text(json.dumps(dict(key=cache.name,recipe=recipe,feature_sha256=digest(features))))
    crop=stage/'crop.mp4';crop.write_bytes(b'opaque fake crop')
    result=dict(status='complete',prediction=prediction,resources=dict(synthetic_fixture=False,cache_path=str(cache),cache_sha256=digest(features),cache_manifest_sha256=digest(meta),cache_key=cache.name),provenance=dict(feature_recipe=recipe,crop_sha256=digest(crop)))
    (stage/'result.json').write_text(json.dumps(result))
    bound=stage_artifacts(stage)
    assert bound[str(features)]==digest(features) and bound[str(meta)]==digest(meta) and bound[str(crop)]==digest(crop)
    features.write_bytes(b'tampered fake array')
    try:stage_artifacts(stage)
    except ValueError:pass
    else:raise AssertionError('Altered referenced feature bytes accepted')
    (output/'receipt.json').write_text(json.dumps(dict(status='passed',opaque_arrays_only=True))+'\n')


def probe_release(output):
    output.mkdir(parents=True,exist_ok=False);folder=output/'inputs';folder.mkdir()
    sys.path.insert(0,str(ROOT/'scripts'))
    from run_studio_routing_benchmark import release_inputs
    paths=[folder/'source-index.json',folder/'identities.json'];paths[0].write_text('[]');paths[1].write_text('{}')
    labels=folder/'fit-labels.json';labels.write_text('INVALID LABEL JSON; never parse')
    digest=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    m=dict(input_sha256={str(p):digest(p) for p in paths},labels_path=str(labels),labels_sha256=digest(labels))
    paths[1].write_text('{changed}')
    try:release_inputs(output,m)
    except ValueError as error:assert 'Target-free derivative changed' in str(error)
    else:raise AssertionError('Changed derivative accepted')
    paths[1].write_text('{}');labels.write_text('CHANGED INVALID LABEL JSON')
    try:release_inputs(output,m)
    except ValueError as error:assert 'Opaque fitting label SHA changed' in str(error)
    else:raise AssertionError('Changed labels accepted')
    (output/'receipt.json').write_text(json.dumps(dict(status='passed',labels_parsed=False))+'\n')


def probe_tails(output):
    output.mkdir(parents=True,exist_ok=False);sys.path.insert(0,str(ROOT/'scripts'))
    from run_studio_routing_benchmark import tail_diagnostics
    identities={};labels={};rows={}
    policies=['original','filter','recover_if_empty','always_search']
    for number in range(70):
        for intent in range(2):
            episode=f'synthetic-{number:03}-intent-{intent}';source=f'synthetic-{number:03}'
            identities[episode]=dict(source_video_id=source,vid=source+'_0_12',qid=number,query='synthetic',duration=12.)
            labels[episode]=dict(source_video_id=source,split='train',target=[0.,2.]);rows[episode]=dict(policies={p:dict(selected=None) for p in policies})
    a='synthetic-000-intent-0';b='synthetic-000-intent-1';c='synthetic-001-intent-0'
    labels[a]['target']=[10.5,11.5];labels[b]['target']=[9.,11.]
    rows[a]['policies']['original']['selected']=dict(start=10.,end=11.,score=.5)
    rows[b]['policies']['recover_if_empty']['selected']=dict(start=11.,end=12.,score=.5)
    rows[c]['policies']['always_search']['selected']=dict(start=10.5,end=11.5,score=.5)
    score=dict(per_episode=rows);tails={'synthetic-000':[11.,12.],'synthetic-001':[10.,12.]}
    result=tail_diagnostics(score,labels,identities,tails)
    assert result['primary_denominator']==140 and result['target_intersection_episodes']==1
    assert result['selected_window_intersection_episodes']==dict(original=0,filter=0,recover_if_empty=1,always_search=1)
    assert result['target_intersection_sources']==1
    assert result['selected_window_intersection_sources']==dict(original=0,filter=0,recover_if_empty=1,always_search=1)
    assert result['absent_selected_episodes']['filter']==140
    assert result['excluded_episodes']==0 and not result['changes_primary_metrics']
    labels[a]['target']=[10.,float(34/3)]
    exact=tail_diagnostics(score,labels,identities,{'synthetic-000':['34/3','12']})
    assert exact['target_intersection_episodes']==1,'Exact rational tail starts below the decimal float endpoint; no rounding tolerance'
    labels[a]['target']=[10.,11.5]
    assert tail_diagnostics(score,labels,identities,{'synthetic-000':['23/2','12']})['target_intersection_episodes']==0,'Touching exact T has zero intersection'
    assert tail_diagnostics(score,labels,identities,{})['target_intersection_episodes']==0
    (output/'receipt.json').write_text(json.dumps(dict(status='passed',result=result,synthetic_only=True))+'\n')


def probe_canonical_metadata(output):
    output.mkdir(parents=True,exist_ok=False);sys.path.insert(0,str(ROOT/'scripts'))
    from run_studio_routing_benchmark import canonical_metadata
    original=[];current=[];canonical=output/'canonical';normal=output/'normalized/manifest.json'
    for index in range(70):
        transform='identity' if index<29 else 'overhang' if index<67 else 'padding'
        duration=150. if transform=='overhang' else 12.;extent='7501/50' if transform=='overhang' else '11' if transform=='padding' else '12'
        row=dict(source_video_id=f'synthetic-{index:03}',vid=f'synthetic-{index:03}_0_12',qid=index,query='synthetic',duration=duration,case_index=index,prediction_path=str(output/f'case-{index}/prediction.json'),prediction_sha256='d'*64,media_path=str(output/f'case-{index}/video.mp4'),media_sha256='a'*64,media_bytes=5)
        pre=dict(video_extent=extent,container_extent=extent,fps='30',time_base='1/15360',origin='0',width=64,height=64,frames=360 if transform=='identity' else None)
        post=dict(pre) if transform=='identity' else pre|dict(video_extent=str(int(duration)),container_extent=str(int(duration)),frames=int(30*duration))
        original.append(row);current.append(row|dict(original_media_path=row['media_path'],original_media_sha256=row['media_sha256'],original_media_bytes=row['media_bytes'],media_path=row['media_path'] if transform=='identity' else str(canonical/'derivatives'/f'{index:04}.mp4'),media_sha256='a'*64 if transform=='identity' else 'b'*64,media_bytes=5 if transform=='identity' else 8,transform=transform,synthetic_tail=[11.,12.] if transform=='padding' else None,source_overhang=.02 if transform=='overhang' else None,pre_metadata={},post_metadata={},pre_summary=pre,post_summary=post))
    manifest=dict(scope='studio-media-canonical-v1',status='complete',synthetic=False,normalization_path=str(normal),normalization_sha256='c'*64,rows=current,class_counts=dict(identity=29,overhang=38,padding=3),annotation_targets_read=False,quality_scoring=False,no_redraw=True,model_calls=0)
    rows,info=canonical_metadata(original,manifest,normal,'c'*64,canonical)
    assert len(rows)==70 and info['class_counts']==dict(identity=29,overhang=38,padding=3) and len(info['synthetic_tails'])==3
    assert all(not Path(row['media_path']).exists() for row in rows),'Metadata fixture must not open or require media files'
    import copy
    mutations=[lambda m:m['rows'].pop(),lambda m:m['rows'][0].update(query='wrong'),lambda m:m['rows'][0].update(original_media_sha256='0'*64),lambda m:m['rows'][29].update(transform='identity'),lambda m:m['rows'][29]['post_summary'].update(fps='24'),lambda m:m['rows'][29]['post_summary'].update(frames=4499),lambda m:m['rows'][67].update(synthetic_tail=[10.,12.]),lambda m:m.update(class_counts=dict(identity=30,overhang=37,padding=3))]
    for mutate in mutations:
        changed=copy.deepcopy(manifest);mutate(changed)
        try:canonical_metadata(original,changed,normal,'c'*64,canonical)
        except ValueError:pass
        else:raise AssertionError('Canonical identity/provenance/class/shrink metadata accepted')
    (output/'receipt.json').write_text(json.dumps(dict(status='passed',synthetic_only=True,model_calls=0,media_files_opened=0,valid_rows=70,rejections=len(mutations)))+'\n')


def probe_canonical_closed(output):
    output.mkdir(parents=True,exist_ok=False);sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'tests')]
    from e2e_studio_media import fixture
    from run_studio_routing_benchmark import canonical_bundle
    normalized,_=fixture(output/'fixture');canonical=output/'canonical'
    commands=[['prepare','--normalized',str(normalized),'--output',str(canonical),'--synthetic'],['execute','--prepared',str(canonical),'--instruction','Synthetic batch canonical integration only','--hard-stop-at',(datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat()]]
    for index,arguments in enumerate(commands):
        process=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/prepare_studio_media.py'),*arguments],capture_output=True,text=True,timeout=120)
        (output/f'canonical-stage-{index}.log').write_text(process.stdout+process.stderr);assert process.returncode==0,process.stdout+process.stderr
    historical=json.loads(normalized.read_text());rows,info,inputs,sources=canonical_bundle(normalized,historical,canonical,synthetic=True)
    assert len(rows)==70 and len(info['synthetic_tails'])==3 and info['class_counts']==dict(identity=29,overhang=38,padding=3)
    assert len(info['original_media'])==70 and all(row['original_media_sha256']==original['media_sha256'] for row,original in zip(rows,historical['rows']))
    assert str(canonical/'transform-plan.json') in inputs and str(canonical/'ending.json') in inputs and str(canonical/'ledger/state.json') in inputs
    import copy
    manifest_path=canonical/'manifest.json';freeze_path=canonical/'manifest-freeze.json';original_manifest=manifest_path.read_bytes();original_freeze=freeze_path.read_bytes();manifest=json.loads(original_manifest)
    forbidden_media={Path(row['media_path']).resolve() for row in rows}|{Path(row['media_path']).resolve() for row in historical['rows']};context={'rejecting':False}
    def no_media(event,args):
        if context['rejecting'] and event=='open' and isinstance(args[0],(str,bytes,os.PathLike)) and Path(os.fsdecode(args[0])).resolve() in forbidden_media:raise AssertionError('Malformed canonical metadata reached media IO')
    sys.addaudithook(no_media)
    mutations=[lambda m:m['rows'].pop(),lambda m:m['rows'][0].update(query='wrong'),lambda m:m['rows'][0].update(original_media_sha256='0'*64),lambda m:m['rows'][29].update(media_sha256='0'*64),lambda m:m['rows'][29].update(transform='identity'),lambda m:m.update(class_counts=dict(identity=30,overhang=37,padding=3)),lambda m:m.update(synthetic=False),lambda m:m['rows'][67].update(synthetic_tail=[0.,4.])]
    for index,mutate in enumerate(mutations):
        changed=copy.deepcopy(manifest);mutate(changed);manifest_path.write_text(json.dumps(changed));freeze_path.write_text(json.dumps(dict(sha256=hashlib.sha256(manifest_path.read_bytes()).hexdigest())))
        context['rejecting']=True
        try:canonical_bundle(normalized,historical,canonical,synthetic=True)
        except ValueError:pass
        else:raise AssertionError('Malformed canonical join accepted')
        finally:context['rejecting']=False
        (output/f'rejected-manifest-{index}.json').write_bytes(manifest_path.read_bytes());manifest_path.write_bytes(original_manifest);freeze_path.write_bytes(original_freeze)
    canonical_bundle(normalized,historical,canonical,synthetic=True)
    (output/'receipt.json').write_text(json.dumps(dict(status='passed',synthetic_only=True,canonical_path=str(canonical),normalization_path=str(normalized),rows=70,rejections_before_media_io=len(mutations),real_model_calls=0))+'\n')


def probe_canonical_block(output):
    output.mkdir(parents=True,exist_ok=False)
    for supplied in [False,True]:
        destination=output/('supplied' if supplied else 'missing')
        command=[sys.executable,'-B',str(CLI),'prepare','--mode','live','--output',str(destination)]
        if supplied:
            false_ready=output/'unopened-readiness.json';false_ready.write_text(json.dumps(dict(scope='studio-routing-readiness-v1',source_sha256={},receipts={})))
            command+=['--normalized',str(output/'unopened-normalizer'),'--canonicalized',str(output/'unopened-canonical'),'--readiness',str(false_ready)]
        process=subprocess.run(command,capture_output=True,text=True,timeout=10)
        (output/('supplied.log' if supplied else 'missing.log')).write_text(process.stdout+process.stderr)
        assert process.returncode and not destination.exists()
        if supplied:assert 'Current source-bound batch readiness required' in process.stderr
        else:assert 'canonicalized' in process.stderr
    (output/'receipt.json').write_text(json.dumps(dict(status='passed',scope='live-canonical-integration-block-only',canonical_integration_ready='guard_only_not_live_proof',production_inputs_accessed=False,real_model_calls=0))+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--probe-artifacts',action='store_true');p.add_argument('--probe-release',action='store_true');p.add_argument('--probe-canonical-block',action='store_true');p.add_argument('--probe-tails',action='store_true');p.add_argument('--probe-canonical-metadata',action='store_true');p.add_argument('--probe-canonical-closed',action='store_true')
    args=p.parse_args()
    if args.probe_artifacts:probe_artifacts(args.output.resolve())
    elif args.probe_release:probe_release(args.output.resolve())
    elif args.probe_canonical_block:probe_canonical_block(args.output.resolve())
    elif args.probe_tails:probe_tails(args.output.resolve())
    elif args.probe_canonical_metadata:probe_canonical_metadata(args.output.resolve())
    elif args.probe_canonical_closed:probe_canonical_closed(args.output.resolve())
    else:print(json.dumps(run(args.output.resolve()),indent=2))
