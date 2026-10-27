"""Verify CLOSED studio evidence against immutable source snapshots, never activate."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import shutil
import sys
import types

ROOT=Path(__file__).resolve().parents[1]
ASSETS={'.pt','.ckpt','.gz'}


def permitted(value):
    path=Path(value)
    if 'Confidential' in path.parts:raise ValueError('Confidential lexical path forbidden')
    path=path.resolve()
    if 'Confidential' in path.parts or not path.is_relative_to(ROOT/'outputs'):raise ValueError('Implementation outputs only')
    return path


def read(path):
    path=permitted(path)
    def unique(pairs):
        value={}
        for key,item in pairs:
            if key in value:raise ValueError('Duplicate JSON field')
            value[key]=item
        return value
    def nonfinite(value):raise ValueError('Nonfinite JSON value')
    return json.loads(Path(path).read_text(),object_pairs_hook=unique,parse_constant=nonfinite)


def digest(path):
    result=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):result.update(chunk)
    return result.hexdigest()


def write(path,value):
    with path.open('x') as stream:json.dump(value,stream,indent=2,allow_nan=False);stream.write('\n')


def project_path(value,project):
    path=Path(value)
    if 'Confidential' in path.parts:raise ValueError('Confidential path forbidden')
    path=path.resolve()
    if 'Confidential' in path.parts or not path.is_relative_to(project):raise ValueError('Recorded project path escapes implementation')
    return path


def manifest(prepared):
    m=read(prepared/'manifest.json');sha=digest(prepared/'manifest.json')
    if m['scope']!='video-studio-workspace-v1' or m['mode'] not in ['synthetic','live'] or read(prepared/'source-freeze.json')!={'manifest_sha256':sha} or read(prepared/'activation-consumed.json')['manifest_sha256']!=sha:
        raise ValueError('Frozen studio manifest/activation differs')
    roots=[Path(path).parents[2] for path in m['source_sha256'] if path.endswith('/src/clarify_video/studio_runtime.py')]
    if len(roots)!=1:raise ValueError('Unique recorded studio project root required')
    project=roots[0]
    if 'Confidential' in project.parts:raise ValueError('Confidential project forbidden')
    project=project.resolve()
    if project!=ROOT and not project.is_relative_to(ROOT/'outputs'):raise ValueError('Recorded root must be implementation or copied output workspace')
    for key,value in dict(seconds_cap=600,memory_bytes=3000000000,cpu_threads=2,max_recovery_calls=1).items():
        if m[key]!=value:raise ValueError('Fixed studio resource envelope differs')
    if m['video_path']!=str(prepared/'assets/video.mp4') or digest(permitted(m['video_path']))!=m['video_sha256']:raise ValueError('Frozen media binding differs')
    return m,project,sha


def alive(item):
    import psutil
    try:
        process=psutil.Process(item['pid'])
        return abs(process.create_time()-item['created'])<.01 and process.is_running() and process.status()!=psutil.STATUS_ZOMBIE
    except psutil.NoSuchProcess:return False


def outer_at(path,prepared,m,project,workspace_sha):
    path=permitted(path);project_path(path,project)
    if path.name!='contract.json':raise ValueError('Named outer contract.json required')
    contract=read(path);sha=digest(path)
    freeze=project_path(path.parent/'contract-freeze.json',project)
    if read(freeze)!={'contract_sha256':sha}:raise ValueError('Outer contract freeze differs')
    fixed=dict(scope='video-studio-natural-demo-v1',mode=m['mode'],workspace=str(prepared),workspace_manifest_sha256=workspace_sha,
               scripted_reply='later',policies=['original','filter','recover_if_empty','always_search'],max_initial_calls=1,max_shared_recovery_calls=1,
               seconds_cap=600,qa_debit_seconds=180,report_reserve_seconds=120,worker_seconds_cap=300,stage_seconds_cap=150,cpu_threads=2,memory_bytes=3000000000,
               no_redraw=True,annotation_targets_read=False,quality_scoring=False)
    if any(key not in contract or json.dumps(contract[key],sort_keys=True)!=json.dumps(value,sort_keys=True) for key,value in fixed.items()):raise ValueError('Exact natural outer workspace/scope/envelope differs')
    source_map(dict(source_sha256=contract['source_sha256']),project)
    combined=dict(m['source_sha256'])
    for name,expected in contract['source_sha256'].items():
        project_path(name,project)
        if name in combined and combined[name]!=expected:raise ValueError('Conflicting outer/workspace source binding')
        combined[name]=expected
    inputs=contract['input_sha256']
    if inputs.get(str(prepared/'manifest.json'))!=workspace_sha or inputs.get(str(prepared/'source-freeze.json'))!=digest(prepared/'source-freeze.json'):raise ValueError('Outer input map must bind exact workspace manifest/freeze')
    for name,expected in inputs.items():
        if digest(project_path(name,project))!=expected:raise ValueError('Opaque outer input hash differs')
    activation=read(prepared/'activation-consumed.json');plan=read(prepared/'ledger/plan.json')
    for record in [activation,plan]:
        if (m['mode']=='live' or 'outer_contract_sha256' in record) and record.get('outer_contract_sha256')!=sha:raise ValueError('Activation/ledger outer contract binding differs')
    memo=str(project_path(project.parent/plan['research_memo'],project));natural=str(project/'docs/video-studio-natural-20261026.md')
    if (m['mode']=='live' or memo not in m['source_sha256']) and memo!=natural:raise ValueError('Only the bound natural protocol may extend workspace memo authority')
    if combined.get(memo)!=plan['research_memo_sha256']:raise ValueError('Outer-bound protocol memo differs')
    extras={name:expected for name,expected in contract['source_sha256'].items() if name not in m['source_sha256']}
    return dict(path=path,contract=contract,sha256=sha,combined=combined,extras=extras)


def outer_archive(outer,project,freeze=False):
    root=outer['path'].parent;archive=permitted(root/'frozen-outer-source');index=root/'frozen-outer-source-index.json';input_list=root/'frozen-outer-inputs.json'
    expected_inputs=dict(contract_path=str(outer['path']),contract_sha256=outer['sha256'],input_sha256=outer['contract']['input_sha256'])
    entries=[];drift=[]
    if freeze:
        if archive.exists() or index.exists() or input_list.exists():raise ValueError('Fresh outer source/input archive required')
        for name,expected in outer['extras'].items():
            if digest(project_path(name,project))!=expected:raise ValueError('Current extra source differs; cannot archive')
        archive.mkdir()
    for name,expected in outer['extras'].items():
        relative=Path(name).relative_to(project);destination=permitted(archive/relative)
        if not destination.is_relative_to(archive):raise ValueError('Outer archive source escapes snapshot')
        if freeze:
            destination.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(project_path(name,project),destination)
        if digest(destination)!=expected:raise ValueError('Archived outer source hash differs')
        entries.append(dict(original_path=name,archive_path=str(Path('frozen-outer-source')/relative),sha256=expected,bytes=destination.stat().st_size))
        working=project_path(name,project)
        if not working.exists():drift.append(dict(path=name,status='missing',frozen_sha256=expected))
        elif digest(working)!=expected:drift.append(dict(path=name,status='changed',current_sha256=digest(working),frozen_sha256=expected))
    if freeze:
        write(index,dict(contract_sha256=outer['sha256'],files=entries));write(input_list,expected_inputs)
    if read(index)!=dict(contract_sha256=outer['sha256'],files=entries) or read(input_list)!=expected_inputs:raise ValueError('Outer archive index/input binding differs')
    return dict(verified=True,contract_sha256=outer['sha256'],archived_additional_sources=len(entries),verified_opaque_inputs=len(expected_inputs['input_sha256']),
                working_tree_drift_count=len(drift),working_tree_drift=drift,working_sources_used_for_historical_validation=False,
                extra_modules_loaded=False,source_archive=str(archive))


def closure(prepared,m,project,sha,bound_sources=None):
    state=read(prepared/'ledger/state.json');plan=read(prepared/'ledger/plan.json')
    if state['status'] not in ['idle','failed'] or state['active_stage'] is not None or state['plan_sha256']!=digest(prepared/'ledger/plan.json'):
        raise ValueError('Closed idle/failed immutable ledger required')
    if any(plan[k]!=v for k,v in dict(session_max_seconds=600,aggregate_heavy_process_wall_seconds=600,sampled_process_tree_memory_bytes=3000000000,cpu_threads=2).items()):raise ValueError('Ledger limits differ')
    used=state['heavy_process_wall_seconds_used']
    if not math.isfinite(used) or not 0<=used<=600 or abs(sum(r['wall_seconds'] for r in state['stage_receipts'])-used)>1e-6 or any(not math.isfinite(r['wall_seconds']) or r['wall_seconds']<0 for r in state['stage_receipts']):raise ValueError('Ledger receipt arithmetic/cap differs')
    memo=str(project_path(project.parent/plan['research_memo'],project))
    if (m['source_sha256'] if bound_sources is None else bound_sources).get(memo)!=plan['research_memo_sha256']:raise ValueError('Recorded protocol source binding differs')
    endings=list(prepared.glob('server-closure-*.json'))
    if not endings or any(read(p)['status']!='closed' or read(p)['active_worker_threads']!=0 for p in endings):raise ValueError('Closed studio server receipt required')
    identities={};claims={}
    for path in sorted((prepared/'session-claims').glob('*.json')):
        claim=read(path)
        if claim['id']!=path.stem or claim['manifest_sha256']!=sha:raise ValueError('Session claim binding differs')
        claims[claim['id']]=claim;owner=claim['owner'];identities[owner['pid'],owner['created']]=owner
    if len(claims)>m['max_sessions']:raise ValueError('Session budget differs')
    controls=[];sealed=set();all_complete=state['status']=='idle'
    for folder in sorted((prepared/'sessions').iterdir()):
        if not folder.is_dir():raise ValueError('Unexpected session artifact')
        if folder.name not in claims:raise ValueError('Session without recorded claim')
        claim=claims[folder.name];receipts=list(folder.glob('receipt-*.json'))
        if not receipts:raise ValueError('Closed session must retain sealed artifacts')
        for seal in receipts:
            for name,expected in read(seal)['artifact_sha256'].items():
                path=permitted(name)
                if not path.is_relative_to(folder) or digest(path)!=expected:raise ValueError('Sealed session artifact differs')
                sealed.add(path)
        for operation in ['initial','recovery']:
            phase=folder/operation
            if not phase.exists():continue
            receipt=read(phase/'control.json');config=read(phase/'config.json');request_path=folder/(operation+'-request.json');request=read(request_path)
            if config['worker_script']!=str(project/'scripts/video_studio.py') or config['qa']!=(m['mode']=='synthetic') or config['cpu_threads']!=2 or config['sampled_memory_bytes']!=3000000000 or config['manifest_sha256']!=sha or config['activation_sha256']!=digest(prepared/'activation-consumed.json') or config['source_sha256']!=m['source_sha256'] or digest(phase/'config.json')!=receipt['config_sha256'] or config['prepared']!=str(prepared):raise ValueError('Stage configuration binding differs')
            if config['session_claim_sha256']!=digest(prepared/'session-claims'/(folder.name+'.json')) or config['studio_owner']!=claim['owner'] or config['request']!=request:raise ValueError('Stage claim/request binding differs')
            expected={k:m[k] for k in ['duration','video_sha256','checkpoint_sha256','fixture_scenario','fixture_delay']}
            expected.update(backend='synthetic' if m['mode']=='synthetic' else 'moment_detr',operation=operation,query=claim['query'],media_path=m['video_path'],cache_directory=str(prepared/'feature-cache'),region=request['region'])
            if request!=expected:raise ValueError('Frozen operation request identity differs')
            operation_claim=read(folder/('operation-claimed-'+operation+'.json'))
            if operation_claim!=dict(request_sha256=digest(request_path),manifest_sha256=sha,owner=claim['owner']):raise ValueError('Operation request claim differs')
            if receipt['limits']['window_seconds']>m['call_seconds'] or receipt['wall_seconds']<0 or receipt not in state['stage_receipts'] or not receipt['cleanup']['clean'] or receipt['cleanup']['remaining_pids'] or receipt['peak_tree_rss_bytes']>3000000000 or receipt['limits']['memory_bytes']!=3000000000 or receipt['limits']['cpu_threads']!=2:raise ValueError('Closed bounded stage receipt differs')
            for item in read(phase/'owned-processes.json'):identities[item['pid'],item['created']]=item
            launch=read(phase/'launch.json');owner=dict(pid=launch['supervisor_pid'],created=launch['supervisor_create_time']);identities[owner['pid'],owner['created']]=owner
            if launch['config_sha256']!=digest(phase/'config.json'):raise ValueError('Launch configuration differs')
            required=[phase/'control.json',phase/'config.json',phase/'launch.json',phase/'owned-processes.json',request_path,folder/('operation-claimed-'+operation+'.json')]
            if receipt['status']=='complete':
                result=read(phase/'result.json');required.append(phase/'result.json')
                if result['status']!='complete':raise ValueError('Complete stage result missing')
                prediction=result['prediction']
                if any(prediction[k]!=request[k] for k in ['backend','query','duration','video_sha256','checkpoint_sha256','region']):raise ValueError('Result prediction provenance differs')
                if m['mode']=='live':
                    resources=result['resources'];cache=permitted(resources['cache_path'])
                    if not cache.is_relative_to(prepared/'feature-cache'):raise ValueError('Foreign feature cache')
                    features=permitted(cache/'features.npz');metadata=permitted(cache/'manifest.json');details=read(metadata)
                    key=hashlib.sha256(json.dumps(details['recipe'],sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
                    if details['key']!=key or resources['cache_key']!=key or cache.name!=key or details['recipe']!=result['provenance']['feature_recipe'] or details['recipe']['query']!=request['query'] or details['recipe']['region']!=request['region'] or details['recipe']['original_media_sha256']!=m['video_sha256']:raise ValueError('Feature cache recipe binding differs')
                    if digest(features)!=resources['cache_sha256'] or digest(metadata)!=resources['cache_manifest_sha256'] or details['feature_sha256']!=digest(features):raise ValueError('Feature cache file/hash differs')
                if result['real_model_calls']!=(1 if m['mode']=='live' else 0):raise ValueError('Model call accounting differs')
            else:all_complete=False
            if not set(required)<=sealed:raise ValueError('Operation artifacts lack immutable seal')
            controls.append((folder,operation,request,receipt))
    if len([r for r in state['stage_receipts'] if 'config_sha256' in r])!=len(controls):raise ValueError('Ledger and operation coverage differ')
    if any(alive(item) for item in identities.values()):raise ValueError('Owned process is still alive')
    return state,controls,claims,identities,all_complete


def snapshot_engine(sources,sha):
    namespace='_closed_studio_'+sha
    package=types.ModuleType(namespace);package.__path__=[str(sources/'src/clarify_video')];package.__package__=namespace;sys.modules[namespace]=package
    modules={}
    for name in ['metrics','feedback_protocol','studio_session']:
        path=sources/'src/clarify_video'/(name+'.py');spec=importlib.util.spec_from_file_location(namespace+'.'+name,path)
        module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module
        # Compile verified bytes directly: a loader may create __pycache__ in
        # historical evidence when callers omit -B. Dependencies are preloaded
        # in this private package, so replay never writes snapshot bytecode.
        exec(compile(path.read_bytes(),str(path),'exec'),module.__dict__)
        if Path(module.__file__).resolve()!=path.resolve() or not Path(module.__file__).resolve().is_relative_to(sources):raise ValueError('Snapshot package origin differs')
        modules[name]=module
    if modules['studio_session'].relation is not modules['feedback_protocol'].relation or modules['studio_session'].crop_plan is not modules['feedback_protocol'].crop_plan or modules['feedback_protocol'].normalize_candidates is not modules['metrics'].normalize_candidates:raise ValueError('Snapshot engine imported foreign feedback module')
    return modules['studio_session'],{name:module.__file__ for name,module in modules.items()}


def source_map(m,project):
    result={}
    for original,sha in m['source_sha256'].items():
        path=Path(original)
        if 'Confidential' in path.parts or not path.is_absolute() or not path.is_relative_to(project):raise ValueError('Foreign recorded source')
        relative=path.relative_to(project)
        if '..' in relative.parts:raise ValueError('Source path traversal')
        result[original]=(relative,sha,path.suffix in ASSETS)
    return result


def verify(prepared,sources=None,outer_contract=None):
    prepared=permitted(prepared);m,project,sha=manifest(prepared)
    outer=outer_at(outer_contract,prepared,m,project,sha) if outer_contract is not None else None
    state,controls,claims,identities,complete=closure(prepared,m,project,sha,outer['combined'] if outer is not None else None)
    if outer is not None:
        if any(claim['query']!=outer['contract']['query'] for claim in claims.values()):raise ValueError('Actual session query differs from outer contract')
        if len(claims)>1 or sum(operation=='initial' for _,operation,_,_ in controls)>outer['contract']['max_initial_calls'] or sum(operation=='recovery' for _,operation,_,_ in controls)>outer['contract']['max_shared_recovery_calls']:raise ValueError('Actual operations exceed fixed outer call budget')
    outer_result=outer_archive(outer,project) if outer is not None else None
    sources=permitted(sources if sources is not None else prepared/'frozen-source');mapping=source_map(m,project)
    index_path=prepared/'frozen-source-index.json';entries=read(index_path)['files'] if index_path.exists() else None
    expected=[];drift=[];assets=0
    for original,(relative,expected_sha,asset) in mapping.items():
        if asset:
            if digest(project_path(original,project))!=expected_sha:raise ValueError('Pinned asset differs')
            assets+=1;continue
        archived=permitted(sources/relative)
        if not archived.is_relative_to(sources) or digest(archived)!=expected_sha:raise ValueError('Archived source hash differs: '+str(relative))
        expected.append(dict(original_path=original,archive_path=str(Path('frozen-source')/relative),sha256=expected_sha,bytes=archived.stat().st_size))
        working=Path(original)
        if working.exists():
            current=working.resolve()
            if 'Confidential' in current.parts or not current.is_relative_to(project):
                drift.append(dict(path=original,status='out_of_scope_symlink',frozen_sha256=expected_sha));continue
            actual=digest(current)
            if actual!=expected_sha:drift.append(dict(path=original,status='changed',current_sha256=actual,frozen_sha256=expected_sha))
        else:drift.append(dict(path=original,status='missing',frozen_sha256=expected_sha))
    if entries is not None and sorted(entries,key=lambda r:r['original_path'])!=sorted(expected,key=lambda r:r['original_path']):raise ValueError('Exact archive source index differs')
    engine,origins=snapshot_engine(sources,sha);traces=0;terminals={}
    for folder in sorted((prepared/'sessions').iterdir()):
        versions=sorted(folder.glob('trace-*.json'));latest=None
        for path in versions:
            if path not in {permitted(name) for seal in folder.glob('receipt-*.json') for name in read(seal)['artifact_sha256']}:raise ValueError('Trace version lacks seal')
            trace=read(path);latest=engine.replay(trace);traces+=1
            if trace['request']['strategy']!=claims[folder.name]['strategy'] or latest['query']!=claims[folder.name]['query']:raise ValueError('Trace session claim differs')
            initial=trace['events'][0]['payload']['prediction']
            if initial!=read(folder/'initial/result.json')['prediction']:raise ValueError('Trace initial prediction differs from sealed result')
            for event in trace['events']:
                if outer is not None and event['type']=='reply' and event['payload']['reply']!=outer['contract']['scripted_reply']:raise ValueError('Actual reply differs from fixed outer reply')
                if event['type']=='recovery_prediction' and event['payload']['prediction']!=read(folder/'recovery/result.json')['prediction']:raise ValueError('Trace recovery differs from sealed result')
        if latest is None:complete=False;continue
        terminals[folder.name]=latest['status']
        if latest['status'] not in ['complete','unresolved','cancelled']:complete=False
        if latest['status'] not in ['complete','unresolved']:complete=False
        latest_number=int(versions[-1].stem.split('-')[-1])
        final_seals=list(folder.glob(f'receipt-{latest_number+1:03}-*.json'))
        if not final_seals or any(read(seal)['status']!=latest['status'] for seal in final_seals):raise ValueError('Latest trace terminal/seal status differs')
        for op_folder,operation,request,_ in controls:
            if op_folder!=folder:continue
            if operation=='initial' and request['region']!=[0,m['duration']]:raise ValueError('Initial request region differs')
            if operation=='recovery':
                pending=[engine.replay(read(path)) for path in versions if read(path)['state']['status']=='pending_recovery']
                if not pending or request['region']!=pending[0]['region']:raise ValueError('Recovery request locked region differs')
    return dict(outer_contract=outer_result,status='verified',run_outcome='complete' if complete and bool(controls) else 'failed_or_incomplete',mode=m['mode'],
                archived_sources=len(expected),archive_index_present=entries is not None,verified_assets=assets,working_tree_drift_count=len(drift),working_tree_drift=drift,
                working_tree_used_for_historical_validation=False,source_validation='Archived source only; excluded pinned assets checked at recorded paths.',ledger_status=state['status'],charged_seconds=state['heavy_process_wall_seconds_used'],
                controls=len(controls),trace_versions=traces,sealed_receipts=sum(len(list(f.glob('receipt-*.json'))) for f in (prepared/'sessions').iterdir()),
                owned_processes_ended=len(identities),latest_session_status=terminals,unresolved_sessions=sum(status=='unresolved' for status in terminals.values()),
                operational_completion_is_quality_success=False,snapshot_module_origins=origins,
                quality_scoring=False,participant_storage_access=False)


def freeze(prepared,outer_contract=None):
    prepared=permitted(prepared);m,project,sha=manifest(prepared)
    outer=outer_at(outer_contract,prepared,m,project,sha) if outer_contract is not None else None
    closure(prepared,m,project,sha,outer['combined'] if outer is not None else None)
    archive=prepared/'frozen-source';index=prepared/'frozen-source-index.json'
    if archive.exists() or index.exists():raise ValueError('Fresh source archive/index required')
    mapping=source_map(m,project)
    for original,(_,expected,_) in mapping.items():
        if digest(project_path(original,project))!=expected:raise ValueError('Current source differs; cannot create historical archive')
    if outer is not None:
        root=outer['path'].parent
        if any((root/name).exists() for name in ['frozen-outer-source','frozen-outer-source-index.json','frozen-outer-inputs.json']):raise ValueError('Fresh outer archive required')
        for name,expected in outer['extras'].items():
            if digest(project_path(name,project))!=expected:raise ValueError('Current extra source differs; cannot archive')
    archive.mkdir();entries=[]
    for original,(relative,expected,asset) in mapping.items():
        if asset:continue
        destination=archive/relative;destination.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(original,destination)
        if digest(destination)!=expected:raise ValueError('Copied archive source differs')
        entries.append(dict(original_path=original,archive_path=str(Path('frozen-source')/relative),sha256=expected,bytes=destination.stat().st_size))
    write(index,dict(scope='Closed-run byte-identical source archive; assets remain separately verified.',files=entries))
    if outer is not None:outer_archive(outer,project,freeze=True)
    return verify(prepared,outer_contract=outer_contract)


def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('freeze');p.add_argument('--prepared',type=Path,required=True);p.add_argument('--outer-contract',type=Path)
    p=sub.add_parser('verify');p.add_argument('--prepared',type=Path,required=True);p.add_argument('--sources',type=Path);p.add_argument('--output',type=Path);p.add_argument('--outer-contract',type=Path)
    a=parser.parse_args();output=permitted(a.output) if a.command=='verify' and a.output is not None else None
    if output is not None and output.exists():raise ValueError('Fresh verification receipt required')
    result=freeze(a.prepared,a.outer_contract) if a.command=='freeze' else verify(a.prepared,a.sources,a.outer_contract)
    if output is not None:write(output,result)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__':main()
