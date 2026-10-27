"""Prepare and supervise one generated long-video operational pipeline."""
import argparse
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import uuid

ROOT=Path(__file__).resolve().parents[1]
COURSE=ROOT.parent
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
import psutil
from clarify_video import scoped_supervision as supervisor, studio_runtime as runtime
from clarify_video import long_video
from clarify_video.long_video_index import score

PROTOCOL=ROOT/'docs/long-video-operational-20261027.md'
QUERY='A light flashes across the screen.'
SOURCE_ID='generated-operational-300'
PHASES=['coarse','media','retrieval-0','retrieval-1']
CEILINGS=dict(coarse=120,media=90,**{'retrieval-0':120,'retrieval-1':120})
REQUIRED={'runtime','coordinator','index','media','frames','model','regressions','first_use'}
sha=runtime.digest
read=runtime.read_json
write=runtime.write_new
permitted=runtime.permitted


def sources():
    paths=[PROTOCOL,Path(__file__).resolve(),ROOT/'src/clarify_video/long_video.py',
        ROOT/'src/clarify_video/long_video_index.py',ROOT/'src/clarify_video/long_video_model.py',
        *[ROOT/'scripts'/name for name in ['long_video.py','score_long_video_index.py',
          'prepare_long_video_media.py','prepare_long_video_frames.py']],
        *[ROOT/'tests'/name for name in ['e2e_long_video.py','e2e_long_video_index.py',
          'e2e_long_video_media.py','e2e_long_video_frames.py','e2e_long_video_model.py','e2e_long_video_runtime.py','e2e_studio_first_use.py']],
        ROOT/'requirements-studio-standalone.lock.txt',ROOT/'requirements-studio-batch.lock.txt']
    return runtime.bindings()|{str(p):sha(p) for p in paths}


def worker_environment():
    python=ROOT/'.venv/bin/python'
    probe="import importlib.metadata as m,json,psutil,sys;print(json.dumps({'python':sys.version.split()[0],'packages':{d.metadata['Name'].lower().replace('_','-'):d.version for d in m.distributions()},'psutil_module':psutil.__file__,'psutil_native':psutil._psplatform.cext.__file__}))"
    result=subprocess.run([str(python),'-I','-B','-c',probe],capture_output=True,text=True,check=True,timeout=15)
    proof=json.loads(result.stdout)
    expected={}
    for name in ['requirements.lock.txt','requirements-studio-batch.lock.txt']:
        for line in (ROOT/name).read_text().splitlines():
            if line.strip() and not line.startswith('#'):
                package,version=line.strip().split('==');expected[package.lower().replace('_','-')]=version
    if any(proof['packages'].get(name)!=version for name,version in expected.items()):
        raise ValueError('Exact main and optional model-worker pins required')
    return dict(python=str(python),resolved_executable=str(python.resolve()),executable_sha256=sha(python.resolve()),version=proof['python'],pins=expected,
                psutil_module_sha256=sha(proof['psutil_module']),psutil_native_sha256=sha(proof['psutil_native']))


def vendor_assets():
    tree_path=ROOT/'provenance/moment_detr_tree.json';tree=read(tree_path)
    if tree['sha']!='b7e553ac3b0c898ee6b85e03ee507c064eab89ca' or tree['truncated']:
        raise ValueError('Complete pinned upstream Git tree required')
    assets=runtime.vendor_sources()
    needed={str(Path(p).relative_to(ROOT/'vendor/moment_detr')) for p in assets}
    needed|={'run_on_video/moment_detr_ckpt/model_best.ckpt','run_on_video/clip/bpe_simple_vocab_16e6.txt.gz'}
    blobs={r['path']:r for r in tree['tree'] if r['path'] in needed}
    if set(blobs)!=needed:raise ValueError('Required upstream source/blob identities missing')
    for name,entry in blobs.items():
        path=ROOT/'vendor/moment_detr'/name;payload=path.read_bytes()
        blob=hashlib.sha1(b'blob '+str(len(payload)).encode()+b'\0'+payload).hexdigest()
        if blob!=entry['sha'] or len(payload)!=entry['size']:raise ValueError('Pinned upstream blob differs: '+name)
        assets[str(path)]=sha(path)
    for path in [tree_path,ROOT/'.cache/ViT-B-32.pt',ROOT/'requirements.lock.txt']:
        assets[str(path)]=sha(path)
    if assets[str(ROOT/'.cache/ViT-B-32.pt')]!='40d365715913c9da98579312b702a82c18be219cc2a73407c4526f58eba950af':
        raise ValueError('Pinned released CLIP bytes required')
    return assets


def boot_identity():
    try:
        result=subprocess.run(['/usr/sbin/sysctl','-n','kern.bootsessionuuid'],capture_output=True,text=True,timeout=3)
    except (FileNotFoundError,subprocess.TimeoutExpired) as error:
        return dict(uuid=None,reason=type(error).__name__)
    if result.returncode!=0:return dict(uuid=None,reason='boot session identity unavailable')
    try:
        value=str(uuid.UUID(result.stdout.strip()))
    except ValueError:
        return dict(uuid=None,reason='boot session identity was not a UUID')
    return dict(uuid=value,reason=None)


def validate_readiness(path,bound):
    path=permitted(path);proof=read(path)
    if proof['status']!='passed' or proof['source_sha256']!=bound:raise ValueError('Current passing readiness/source graph required')
    entries=proof['receipts']
    if len(entries)!=len(REQUIRED) or {r['name'] for r in entries}!=REQUIRED:
        raise ValueError('All mandatory readiness receipts are required')
    evidence={str(path):sha(path)}
    required_files={
        'coordinator':['src/clarify_video/long_video.py','scripts/long_video.py','tests/e2e_long_video.py'],
        'index':['src/clarify_video/long_video_index.py','scripts/score_long_video_index.py','tests/e2e_long_video_index.py'],
        'media':['scripts/prepare_long_video_media.py','tests/e2e_long_video_media.py'],
        'frames':['scripts/prepare_long_video_frames.py','tests/e2e_long_video_frames.py'],
        'model':['src/clarify_video/long_video_model.py','tests/e2e_long_video_model.py'],
        'first_use':['src/clarify_video/studio_runtime.py','tests/e2e_studio_first_use.py']}
    for item in entries:
        receipt_path=permitted(item['path']);receipt=read(receipt_path);name=item['name']
        if sha(receipt_path)!=item['sha256'] or receipt['status']!='passed':raise ValueError('Readiness evidence differs')
        evidence[str(receipt_path)]=sha(receipt_path)
        if name=='runtime':
            if receipt['source_sha256']!=bound:raise ValueError('Current runtime E2E required')
        elif name=='regressions':
            if receipt['tests']!=62 or receipt['exit_code']!=0:raise ValueError('Required62 regressions must pass')
        else:
            fields=receipt['current_source_sha256'] if name=='first_use' else receipt['source_sha256']
            normalized={str((ROOT/Path(p)).resolve()):value for p,value in fields.items()}
            if any(normalized.get(str(ROOT/p))!=bound[str(ROOT/p)] for p in required_files[name]):
                raise ValueError('Current source-bound '+name+' evidence required')
    return evidence


def prepare(output,mode,readiness=None,scenario='normal',qa_execution_seconds=480):
    output=permitted(output)
    if output.exists():raise ValueError('Fresh long-video workspace required')
    if mode not in ['synthetic','live'] or scenario not in ['normal','fail-coarse','slow-coarse','probe-reply','stall-controller']:
        raise ValueError('Supported mode and synthetic scenario required')
    if mode=='live' and scenario!='normal':raise ValueError('Failure injection is synthetic-only')
    if not 0<long_video._number(qa_execution_seconds)<=480 or mode=='live' and qa_execution_seconds!=480:
        raise ValueError('Only synthetic QA may lower the480-second execution cap')
    bound=sources();evidence={};assets={};environment=None
    if mode=='live':
        if readiness is None:raise ValueError('Current source-bound readiness is required before live preparation')
        readiness=permitted(readiness);evidence=validate_readiness(readiness,bound)
        environment=worker_environment()
        assets=vendor_assets()
    if psutil.__version__!='7.2.2' or sys.platform!='darwin':raise ValueError('Pinned Darwin controller required')
    if shutil.disk_usage(ROOT).free<5_000_000_000:raise ValueError('5GB free-space reserve required')
    tools={name:str(Path(shutil.which(name) or name).resolve(strict=True)) for name in ['ffmpeg','ffprobe']}
    executables={path:sha(path) for path in [*tools.values(),str(Path(sys.executable).resolve())]}
    if environment:executables[environment['resolved_executable']]=environment['executable_sha256']
    output.mkdir(parents=True);(output/'inputs').mkdir()
    video=output/'inputs/generated-300.mp4'
    command=['ffmpeg','-v','error','-nostdin','-f','lavfi','-i','color=black:s=320x180:r=2:d=300',
        '-vf',"drawbox=x=0:y=0:w=iw:h=ih:color=white:t=fill:enable='gte(t,149)*lt(t,151)'",'-an','-c:v','libx264',
        '-threads','1','-filter_threads','1','-pix_fmt','yuv420p','-movflags','+faststart',str(video)]
    subprocess.run(command,check=True,capture_output=True,timeout=30)
    reply=output/'inputs/scripted-reply.json';write(reply,dict(reply='later',scripted=True))
    checkpoint=sha(ROOT/'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt') if mode=='live' else 'b'*64
    manifest=dict(scope='long-video-operational-v1',mode=mode,scenario=scenario,source_id=SOURCE_ID,query=QUERY,
        video_path=str(video),video_sha256=sha(video),duration=300,checkpoint_sha256=checkpoint,
        private_reply_path=str(reply),private_reply_sha256=sha(reply),source_sha256=bound,asset_sha256=assets,
        evidence_sha256=evidence,worker_environment=environment,controller_version=runtime.controller_versions(),
        seconds_cap=900,qa_seconds=300,report_seconds=120,execution_seconds_cap=480,
        memory_bytes=3_000_000_000,cpu_threads=2,window_budget=2,phase_ceilings=CEILINGS,
        generation_command=command,tool_paths=tools,executable_sha256=executables,
        readiness_path=str(readiness) if mode=='live' else None,qa_execution_seconds=qa_execution_seconds)
    for name in ['ledger','controllers','requests','stages','source-archive']:(output/name).mkdir()
    for path,expected in bound.items():
        target=output/'source-archive'/Path(path).relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(path,target)
        if sha(target)!=expected:raise ValueError('Source changed during preparation archive freeze')
    write(output/'ledger/plan.json',dict(research_memo=str(PROTOCOL.relative_to(COURSE)),research_memo_sha256=sha(PROTOCOL),
        session_max_seconds=120,aggregate_heavy_process_wall_seconds=900,sampled_process_tree_memory_bytes=3_000_000_000,cpu_threads=2))
    supervisor.save(output/'ledger/state.json',dict(status='idle',active_stage=None,plan_sha256=sha(output/'ledger/plan.json'),
        heavy_process_wall_seconds_used=420.,stage_receipts=[dict(kind='QA',wall_seconds=300.),dict(kind='verification_report_reserve',wall_seconds=120.)]))
    write(output/'initial-phase-dispositions.json',{p:'not_attempted' for p in PHASES})
    write(output/'manifest.json',manifest);write(output/'manifest-freeze.json',dict(sha256=sha(output/'manifest.json')))
    return dict(status='prepared',mode=mode,workspace=str(output),real_model_calls=0)


def manifest_at(prepared,inputs=True):
    prepared=permitted(prepared);m=read(prepared/'manifest.json')
    if read(prepared/'manifest-freeze.json')!={'sha256':sha(prepared/'manifest.json')}:
        raise ValueError('Manifest freeze differs')
    if m['scope']!='long-video-operational-v1' or m['source_sha256']!=sources():raise ValueError('Current source graph differs')
    if m['mode'] not in ['synthetic','live'] or m['scenario'] not in ['normal','fail-coarse','slow-coarse','probe-reply','stall-controller']:
        raise ValueError('Supported operational mode/scenario required')
    if m['mode']=='live':
        if m['scenario']!='normal' or not m['worker_environment'] or not m['asset_sha256'] or not m['evidence_sha256']:
            raise ValueError('Live mode requires its actual environment, pinned assets and source-bound readiness')
        if inputs and (m['worker_environment']!=worker_environment() or m['asset_sha256']!=vendor_assets()):
            raise ValueError('Live environment or pinned upstream assets differ')
        if m['qa_execution_seconds']!=480 or inputs and validate_readiness(m['readiness_path'],m['source_sha256'])!=m['evidence_sha256']:
            raise ValueError('Live readiness/execution envelope differs')
    elif m['worker_environment'] is not None or m['asset_sha256'] or m['evidence_sha256']:
        raise ValueError('Synthetic work cannot carry a live model environment')
    if not 0<long_video._number(m['qa_execution_seconds'])<=480:raise ValueError('Bounded QA execution limit required')
    expected=dict(seconds_cap=900,qa_seconds=300,report_seconds=120,execution_seconds_cap=480,
                  memory_bytes=3_000_000_000,cpu_threads=2,window_budget=2,phase_ceilings=CEILINGS,
                  source_id=SOURCE_ID,query=QUERY,duration=300)
    if any(long_video._hash(m[k])!=long_video._hash(v) for k,v in expected.items()):raise ValueError('Fixed operational contract differs')
    runtime.check_bindings(m['asset_sha256'])
    runtime.check_bindings(m['executable_sha256'])
    if any(str(Path(shutil.which(name) or name).resolve())!=path for name,path in m['tool_paths'].items()):
        raise ValueError('Prepared ffmpeg/ffprobe executable selection changed')
    if m['video_path']!=str(prepared/'inputs/generated-300.mp4') or m['private_reply_path']!=str(prepared/'inputs/scripted-reply.json'):
        raise ValueError('Canonical source/private input paths required')
    if inputs:
        if runtime.controller_versions()!=m['controller_version'] or str(Path(sys.executable).resolve()) not in m['executable_sha256']:
            raise ValueError('Prepared controller interpreter/runtime differs')
        runtime.check_bindings({m['video_path']:m['video_sha256'],m['private_reply_path']:m['private_reply_sha256'],**m['evidence_sha256']})
    for path,expected in m['source_sha256'].items():
        if sha(prepared/'source-archive'/Path(path).relative_to(ROOT))!=expected:raise ValueError('Prepared source archive differs')
    return m


def activation_at(prepared):
    activation=read(prepared/'activation-consumed.json')
    if activation['manifest_sha256']!=sha(prepared/'manifest.json'):raise ValueError('Activation differs')
    if not supervisor.alive(activation['owner']):raise ValueError('Live current outer owner required')
    if time.time()>=datetime.fromisoformat(activation['hard_stop_at']).timestamp():raise TimeoutError('Execution cutoff')
    return activation


def stage_controller(prepared,phase):
    m=manifest_at(prepared);activation=activation_at(prepared);owner=activation['owner']
    if os.getppid()!=owner['pid']:raise ValueError('Only the live outer owner may dispatch a stage controller')
    if m['scenario']=='stall-controller' and phase=='coarse':time.sleep(30)
    stage=prepared/'stages'/phase
    remaining=m['qa_execution_seconds']-(time.monotonic()-activation['started_monotonic'])
    seconds=min(CEILINGS[phase],remaining,datetime.fromisoformat(activation['hard_stop_at']).timestamp()-time.time())
    if seconds<=1:raise TimeoutError('No remaining stage/aggregate time')
    recipe=dict(worker_script=str(Path(__file__).resolve()),qa=m['mode']=='synthetic',
        source_sha256=m['source_sha256'],prepared=str(prepared),phase=phase,
        manifest_sha256=sha(prepared/'manifest.json'),activation_sha256=sha(prepared/'activation-consumed.json'),owner=owner,
        input_sha256=phase_bindings(prepared,m,phase))
    python=Path(m['worker_environment']['python']) if m['mode']=='live' else Path(sys.executable)
    def stopped():
        if not supervisor.alive(owner):return 'long_video_parent_ended'
        if (prepared/'STOP').exists():return 'user_cancel'
        if time.monotonic()-activation['started_monotonic']>=m['qa_execution_seconds']:return 'aggregate_deadline'
        if time.time()>=datetime.fromisoformat(activation['hard_stop_at']).timestamp():return 'hard_stop'
        return None
    control=supervisor.run_stage(stage,recipe,seconds,python,COURSE,prepared/'ledger',stop_check=stopped)
    print(json.dumps(control))
    return control['status']=='complete'


def worker(stage,stop_at):
    stage=permitted(stage);cfg=read(stage/'config.json');prepared=permitted(cfg['prepared'])
    m=manifest_at(prepared,inputs=False);activation=activation_at(prepared)
    until=time.monotonic()+1
    while not (stage/'launch.json').exists() and time.monotonic()<until:time.sleep(.01)
    launch=read(stage/'launch.json')
    until=time.monotonic()+1
    while 'worker_pid' not in launch and time.monotonic()<until:
        time.sleep(.01);launch=read(stage/'launch.json')
    if (launch['worker_pid']!=os.getpid() or abs(psutil.Process().create_time()-launch['worker_create_time'])>=.01 or
        launch['supervisor_pid']!=os.getppid() or not supervisor.alive(dict(pid=launch['supervisor_pid'],created=launch['supervisor_create_time'])) or
        cfg['owner']!=activation['owner'] or cfg['manifest_sha256']!=sha(prepared/'manifest.json') or
        cfg['activation_sha256']!=sha(prepared/'activation-consumed.json') or launch['config_sha256']!=sha(stage/'config.json')):
        raise ValueError('Exact recorded live worker/controller/activation identity required')
    if stop_at>min(datetime.fromisoformat(activation['hard_stop_at']).timestamp(),launch['started_at']+cfg['window_seconds']):
        raise ValueError('Worker deadline exceeds recorded stage')
    ledger=read(prepared/'ledger/state.json');active=ledger['active_stage']
    if (ledger['status']!='running' or active is None or ledger['plan_sha256']!=sha(prepared/'ledger/plan.json') or
        any(active[k]!=launch[k] for k in ['supervisor_pid','supervisor_create_time','config_sha256','started_at']) or
        cfg['phase'] not in PHASES or stage!=prepared/'stages'/cfg['phase'] or cfg['source_sha256']!=m['source_sha256']):
        raise ValueError('Exact current phase/active ledger required')
    runtime.check_bindings(cfg['input_sha256'])
    if cfg['input_sha256']!=phase_bindings(prepared,m,cfg['phase']):raise ValueError('Frozen phase input identities differ')
    if m['mode']=='live':
        environment=m['worker_environment']
        if (sys.version.split()[0]!=environment['version'] or psutil.__version__!='7.2.2' or
            sha(Path(psutil.__file__))!=environment['psutil_module_sha256'] or
            sha(Path(psutil._psplatform.cext.__file__))!=environment['psutil_native_sha256']):
            raise ValueError('Actual pinned model-worker environment differs')
    os.environ['PATH']=os.pathsep.join(dict.fromkeys([str(Path(p).parent) for p in m['tool_paths'].values()]))+os.pathsep+os.defpath
    private=Path(m['private_reply_path']);denied={'torch','numpy','scipy','tensorflow','transformers','clip','jax','sklearn'}
    def boundary(event,args):
        if event in ['socket.connect','socket.bind']:raise PermissionError('Long-video workers have no network')
        if event=='import' and m['mode']=='synthetic' and args[0].split('.')[0] in denied:raise PermissionError('Synthetic workers forbid ML libraries')
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0]))
            if 'Confidential' in path.parts:raise PermissionError('Confidential forbidden')
            path=path.resolve()
            if 'Confidential' in path.parts or path==private:raise PermissionError('Privileged reply/Confidential unavailable to inference')
            if any(path.is_relative_to(ROOT/name) for name in ['data','reports','protocols']):raise PermissionError('No unrelated study data/outcomes')
            if path.is_relative_to(ROOT/'outputs') and not path.is_relative_to(prepared):raise PermissionError('Only owned long-video artifacts')
            if path.is_relative_to(ROOT/'.cache') and str(path) not in m['asset_sha256']:raise PermissionError('No historical feature caches')
    sys.addaudithook(boundary)
    from clarify_video.long_video_model import coarse,retrieve
    phase=cfg['phase']
    if m['scenario']=='probe-reply':private.read_bytes()
    if m['scenario']=='fail-coarse' and phase=='coarse':raise RuntimeError('Synthetic coarse failure')
    if m['scenario']=='slow-coarse' and phase=='coarse':time.sleep(30)
    if phase=='coarse':
        coarse(Path(m['video_path']),m['source_id'],m['query'],stage,stop_at,m['mode'])
    elif phase=='media':
        from prepare_long_video_media import prepare as prepare_media
        manifest=prepare_media(prepared/'plan.json',Path(m['video_path']),stage/'windows',min(90,stop_at-time.time()))
        write(stage/'result.json',dict(status='complete',manifest_path=str(stage/'windows/manifest.json'),
              manifest_sha256=sha(stage/'windows/manifest.json'),real_model_calls=0))
    else:
        request=read(prepared/'requests'/f'{phase}.json')
        retrieve(request,stage,stop_at,m['mode'])


def call_stage(prepared,m,phase):
    activation=activation_at(prepared)
    watched=prepared/'controller-watch'/phase;watched.mkdir(parents=True)
    owned={};cleanup=None;stop_requested=None
    with (prepared/(phase+'-controller.log')).open('x') as log:
        child=subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'stage-controller',
            '--prepared',str(prepared),'--phase',phase],stdout=log,stderr=log,start_new_session=True)
        identity=supervisor.identity(psutil.Process(child.pid));write(prepared/'controllers'/f'{phase}.json',identity)
        owned[identity['pid'],identity['created']]=identity
        def remaining():
            return min(m['qa_execution_seconds']-(time.monotonic()-activation['started_monotonic']),
                       datetime.fromisoformat(activation['hard_stop_at']).timestamp()-time.time())
        reserve=min(5.,m['qa_execution_seconds']/3)
        try:
            while child.poll() is None:
                supervisor.capture(owned,watched)
                if remaining()<=reserve or (prepared/'STOP').exists():
                    (prepared/'STOP').touch(exist_ok=True)
                    if stop_requested is None:stop_requested=time.monotonic()
                    if time.monotonic()-stop_requested>=max(.05,min(reserve/2,remaining()/2)):
                        raise TimeoutError('Controller did not close within the reserved aggregate allowance')
                time.sleep(.02)
        finally:
            if child.poll() is None:
                (prepared/'STOP').touch(exist_ok=True)
                supervisor.capture(owned,watched)
                cleanup=supervisor.cleanup(child,owned,watched,max(.05,min(5.,remaining())))
                write(watched/'outer-cleanup.json',cleanup)
        if child.returncode!=0:raise RuntimeError('Stage controller failed: '+phase)
    stage=prepared/'stages'/phase;control=read(stage/'control.json')
    if control['status']!='complete' or not control['cleanup']['clean'] or control['cleanup']['forced']:
        raise RuntimeError('Stage failed or cleanup was forced: '+phase)
    return read(stage/'result.json')


def index_and_plan(prepared,m):
    coarse=read(prepared/'stages/coarse/result.json')
    path=permitted(coarse['features_path'])
    if sha(path)!=coarse['features_sha256']:raise ValueError('Locked feature bytes differ')
    features=read(path)
    if any(features[k]!=m[k] for k in ['source_id','video_sha256','duration','query']):raise ValueError('Coarse source/query identity differs')
    index=score(features);write(prepared/'index.json',index)
    request=dict(source_id=m['source_id'],video_sha256=m['video_sha256'],duration=300,query=m['query'],
        checkpoint_sha256=m['checkpoint_sha256'],method='coarse',call_budget=2,coarse_index=index['index'])
    trace=long_video.plan(request);write(prepared/'plan.json',trace)
    write(prepared/'index-plan-lock.json',dict(features_path=str(path),features_sha256=sha(path),
        coarse_result_sha256=sha(prepared/'stages/coarse/result.json'),index_sha256=sha(prepared/'index.json'),plan_sha256=sha(prepared/'plan.json')))
    return trace


def checked_index_plan(prepared,m):
    locked=read(prepared/'index-plan-lock.json');coarse_path=prepared/'stages/coarse/result.json';coarse=read(coarse_path)
    features_path=prepared/'stages/coarse/features.json';frames_path=prepared/'stages/coarse/frames/manifest.json'
    if (locked['coarse_result_sha256']!=sha(coarse_path) or coarse['features_path']!=str(features_path) or
        locked['features_path']!=str(features_path) or locked['features_sha256']!=coarse['features_sha256'] or
        sha(features_path)!=coarse['features_sha256'] or coarse['frames_manifest_path']!=str(frames_path) or
        sha(frames_path)!=coarse['frames_manifest_sha256'] or coarse['synthetic_fixture']!=(m['mode']=='synthetic')):
        raise ValueError('Coarse result/feature/frame provenance differs')
    features=read(features_path);frames=read(frames_path)
    if any(features[k]!=m[k] for k in ['source_id','video_sha256','duration','query']):raise ValueError('Coarse source/query identity differs')
    expected_encoder='c'*64 if m['mode']=='synthetic' else '40d365715913c9da98579312b702a82c18be219cc2a73407c4526f58eba950af'
    if features['encoder_sha256']!=expected_encoder:raise ValueError('Coarse encoder identity differs')
    tools={p:m['executable_sha256'][p] for p in m['tool_paths'].values()}
    from prepare_long_video_frames import RECIPE
    if (frames['status']!='complete' or frames['source_sha256']!=m['video_sha256'] or frames['source_id']!=m['source_id'] or
        frames['executable_sha256']!=tools or frames['recipe']!=RECIPE or frames['frame_times']!=list(range(0,300,2)) or
        frames['frame_count']!=150 or frames['canonical_frame_count']!=9000 or frames['raw_bytes']!=150*224*224*3 or
        frames['raw_path']!=str(frames_path.parent/'frames.rgb') or sha(frames['raw_path'])!=frames['raw_sha256'] or
        sha(frames_path.parent/'decode.log')!=frames['decode_log_sha256']):
        raise ValueError('Exact coarse raw-frame provenance/recipe differs')
    index=score(features)
    if index!=read(prepared/'index.json') or locked['index_sha256']!=sha(prepared/'index.json'):
        raise ValueError('Feature-derived index differs from its bound envelope')
    request=dict(source_id=m['source_id'],video_sha256=m['video_sha256'],duration=300,query=m['query'],
        checkpoint_sha256=m['checkpoint_sha256'],method='coarse',call_budget=2,coarse_index=index['index'])
    expected=long_video.plan(request)
    if long_video._hash(expected)!=long_video._hash(read(prepared/'plan.json')) or locked['plan_sha256']!=sha(prepared/'plan.json'):
        raise ValueError('Feature/index-bound plan differs')
    return expected


def checked_media(prepared,m,trace):
    result=read(prepared/'stages/media/result.json');path=prepared/'stages/media/windows/manifest.json'
    if result['manifest_path']!=str(path) or sha(path)!=result['manifest_sha256']:
        raise ValueError('Physical media manifest differs')
    media=read(path);tools={p:m['executable_sha256'][p] for p in m['tool_paths'].values()}
    if (media['status']!='complete' or media['plan_sha256']!=sha(prepared/'plan.json') or
        media['source_sha256']!=m['video_sha256'] or media['source_path']!=m['video_path'] or
        media['executable_sha256']!=tools or len(media['windows'])!=2 or media['coordinator_requests_completed']!=0):
        raise ValueError('Physical source/plan/executable provenance differs')
    for request,window in zip(trace['state']['requests'],media['windows'],strict=True):
        length=request['region'][1]-request['region'][0]
        if (any(request[k]!=window[k] for k in ['window_id','region','request_sha256']) or window['status']!='prepared' or
            window['path']!=str(path.parent/f'window-{request["window_id"]}.mp4') or sha(window['path'])!=window['sha256'] or
            window['decoded_duration']!=length or window['decoded_frames']!=30*length or window['first_pts']!=0 or
            window['final_presentation_extent']!=length):
            raise ValueError('Prepared physical window differs from the frozen request')
    return media


def short_request(prepared,m,window):
    length=window['region'][1]-window['region'][0]
    return dict(backend='moment_detr' if m['mode']=='live' else 'synthetic_long_window',operation='initial',query=m['query'],
        duration=length,media_path=window['path'],video_sha256=window['sha256'],checkpoint_sha256=m['checkpoint_sha256'],
        region=[0,length],cache_directory=str(prepared/'feature-cache'),fixture_scenario='normal',fixture_delay=.2)


def replay_window_locks(prepared,m,trace,media,count):
    requests=list(trace['state']['requests'])
    for number in range(count):
        request,window=requests[number],media['windows'][number]
        phase=f'retrieval-{number}';request_path=prepared/'requests'/f'{phase}.json';result_path=prepared/'stages'/phase/'result.json'
        short=short_request(prepared,m,window);result=read(result_path);locked=read(prepared/f'{phase}-prediction-lock.json')
        if (read(request_path)!=short or sha(request_path)!=locked['request_sha256'] or
            sha(result_path)!=locked['result_sha256'] or locked['media_manifest_sha256']!=sha(prepared/'stages/media/windows/manifest.json')):
            raise ValueError('Prediction/request/media bytes differ')
        got=result['prediction']
        if any(got[k]!=short[k] for k in ['backend','query','duration','video_sha256','checkpoint_sha256','region']):
            raise ValueError('Recorded short-window coordinate/provenance differs')
        trace=long_video.transition(trace,'claim',dict(window_id=request['window_id']))
        if long_video._hash(trace)!=long_video._hash(read(prepared/f'{phase}-claimed.json')):raise ValueError('Issued claim trace differs')
        trace=long_video.transition(trace,'result',dict(window_id=request['window_id'],request_sha256=request['request_sha256'],candidates=got['candidates']))
        if long_video._hash(trace)!=long_video._hash(locked['coordinator']):raise ValueError('Prediction lock differs from actual window predictions')
    return trace


def phase_bindings(prepared,m,phase):
    bound={m['video_path']:m['video_sha256']}
    if phase=='coarse':return bound
    trace=checked_index_plan(prepared,m)
    for path in [prepared/'index.json',prepared/'plan.json',prepared/'index-plan-lock.json',prepared/'stages/coarse/result.json']:
        bound[str(path)]=sha(path)
    if phase=='media':return bound
    media=checked_media(prepared,m,trace);number=int(phase.rsplit('-',1)[1])
    trace=replay_window_locks(prepared,m,trace,media,number)
    request=trace['state']['requests'][number];window=media['windows'][number]
    claimed=long_video.transition(trace,'claim',dict(window_id=request['window_id']))
    claim_path=prepared/f'{phase}-claimed.json';request_path=prepared/'requests'/f'{phase}.json'
    if long_video._hash(claimed)!=long_video._hash(read(claim_path)) or read(request_path)!=short_request(prepared,m,window):
        raise ValueError('Current claim/short-window request differs before inference')
    for path in [prepared/'stages/media/result.json',prepared/'stages/media/windows/manifest.json',
                 claim_path,request_path,Path(window['path'])]:bound[str(path)]=sha(path)
    return bound


def model_work(prepared,m):
    counters=dict(image_batches_issued=0,image_batches_confirmed=0,image_frames_issued=0,image_frames_confirmed=0,text_issued=0,text_confirmed=0)
    progress=prepared/'stages/coarse/encoder-progress'
    for status in ['issued','confirmed']:
        for path in progress.glob('*-'+status+'.json'):
            record=read(path);kind=record['kind']
            if kind not in ['image','text']:raise ValueError('Unknown encoder work kind')
            flag='issued' if status=='issued' else 'forward_returned'
            if set(record)!={'kind','frames',flag} or record[flag] is not True:raise ValueError('Positive issued/returned-forward record required')
            if type(record['frames']) is not int or not 0<=record['frames']<=16 or kind=='text' and record['frames']!=0:
                raise ValueError('Bounded encoder request/frame count required')
            if status=='confirmed':
                issued=read(path.with_name(path.name.replace('-confirmed.json','-issued.json')))
                if issued['kind']!=kind or issued['frames']!=record['frames']:raise ValueError('Confirmed forward has no matching issue')
            if kind=='text':counters['text_'+status]+=1
            else:
                counters['image_batches_'+status]+=1;counters['image_frames_'+status]+=record['frames']
    localizers=video=text=0;unknown=0
    for phase in PHASES[2:]:
        path=prepared/'stages'/phase/'result.json'
        if path.exists():
            result=read(path);localizers+=result['resources']['localizer_calls']
            video+=result['resources']['video_encoding_requests'];text+=result['resources']['text_encoding_requests']
        elif (prepared/'stages'/phase/'control.json').exists() and m['mode']=='live':unknown+=1
    return dict(coarse_encoder=counters,localizer_calls_confirmed=localizers,
        window_video_encoding_requests_confirmed=video,window_text_encoding_requests_confirmed=text,
        failed_window_attempts_without_confirmed_result=unknown,
        scope='Distinct recorded request/forward units; not additive total model forwards')


def execute(prepared,instruction,hard_stop,qa_boot_identity='current'):
    prepared=permitted(prepared);m=manifest_at(prepared)
    if (prepared/'activation-consumed.json').exists():raise ValueError('Consumed activation cannot be replayed')
    if qa_boot_identity not in ['current','missing','mismatch'] or m['mode']=='live' and qa_boot_identity!='current':
        raise ValueError('Boot identity injection is synthetic-only')
    if (prepared/'STOP').exists():raise ValueError('Stop requested before activation')
    now=datetime.now(timezone.utc);cutoff=datetime.fromisoformat(hard_stop)
    if not instruction.strip() or cutoff.tzinfo is None or not now+timedelta(seconds=60)<cutoff<=now+timedelta(minutes=15):
        raise ValueError('Current instruction and bounded timezone-qualified cutoff required')
    mutex=COURSE/'outputs/phase2-pilots-20261015/compute.lock';mutex.parent.mkdir(parents=True,exist_ok=True)
    with mutex.open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        began=time.monotonic();owner=supervisor.identity(psutil.Process())
        epoch=boot_identity()
        if qa_boot_identity=='missing':epoch=dict(uuid=None,reason='Synthetic missing-identity fixture')
        if qa_boot_identity=='mismatch':epoch=dict(uuid='00000000-0000-0000-0000-000000000001',reason='Synthetic mismatched-identity fixture')
        activation=dict(manifest_sha256=sha(prepared/'manifest.json'),instruction=instruction,owner=owner,
                        hard_stop_at=cutoff.isoformat(),started_monotonic=began,started_at=now.isoformat(),boot_identity=epoch)
        write(prepared/'activation-consumed.json',activation)
        ending=dict(status='failed',phase_dispositions={p:'not_attempted' for p in PHASES},real_model_calls=0 if m['mode']=='synthetic' else None)
        previous={s:signal.getsignal(s) for s in [signal.SIGTERM,signal.SIGINT]}
        def stopped(*_):(prepared/'STOP').touch(exist_ok=True)
        for s in previous:signal.signal(s,stopped)
        try:
            ending['phase_dispositions']['coarse']='attempted';call_stage(prepared,m,'coarse');ending['phase_dispositions']['coarse']='complete'
            trace=index_and_plan(prepared,m);checked_index_plan(prepared,m)
            ending['phase_dispositions']['media']='attempted';media=call_stage(prepared,m,'media');ending['phase_dispositions']['media']='complete'
            manifest=checked_media(prepared,m,trace)
            for number,(request,window) in enumerate(zip(trace['state']['requests'],manifest['windows'],strict=True)):
                phase=f'retrieval-{number}'
                if any(request[k]!=window[k] for k in ['window_id','region','request_sha256']) or window['status']!='prepared' or sha(window['path'])!=window['sha256']:
                    raise ValueError('Prepared physical window differs from frozen request')
                trace=long_video.transition(trace,'claim',dict(window_id=request['window_id']))
                write(prepared/f'{phase}-claimed.json',trace)
                short=short_request(prepared,m,window)
                write(prepared/'requests'/f'{phase}.json',short)
                ending['phase_dispositions'][phase]='attempted';prediction=call_stage(prepared,m,phase);ending['phase_dispositions'][phase]='complete'
                got=prediction['prediction']
                if any(got[k]!=short[k] for k in ['backend','query','duration','video_sha256','checkpoint_sha256','region']):
                    raise ValueError('Short-window prediction provenance/coordinate system differs')
                trace=long_video.transition(trace,'result',dict(window_id=request['window_id'],request_sha256=request['request_sha256'],candidates=got['candidates']))
                write(prepared/f'{phase}-prediction-lock.json',dict(result_sha256=sha(prepared/'stages'/phase/'result.json'),
                      request_sha256=sha(prepared/'requests'/f'{phase}.json'),media_manifest_sha256=media['manifest_sha256'],coordinator=trace))
            write(prepared/'initial-prediction-lock.json',trace)
            reply=read(m['private_reply_path'])
            if reply!={'reply':'later','scripted':True}:raise ValueError('Fixed scripted reply differs')
            trace=long_video.transition(trace,'reply',dict(reply=reply['reply']));write(prepared/'final-trace.json',trace)
            ending['status']='complete'
        except Exception as error:
            ending['error']=dict(type=type(error).__name__,reason=str(error))
            ending['phase_dispositions']={p:('failed' if value=='attempted' else value) for p,value in ending['phase_dispositions'].items()}
        finally:
            for s,handler in previous.items():signal.signal(s,handler)
            state=read(prepared/'ledger/state.json');elapsed=time.monotonic()-began
            stages=sum(r['wall_seconds'] for r in state['stage_receipts'] if 'kind' not in r)
            state['stage_receipts'].append(dict(kind='outer_overhead',wall_seconds=max(0.,elapsed-stages)))
            state['heavy_process_wall_seconds_used']=420+elapsed
            supervisor.save(prepared/'ledger/state.json',state)
            ending.update(execution_seconds=elapsed,charged_seconds=420+elapsed,requested_windows=2,
                completed_windows=sum(ending['phase_dispositions'][f'retrieval-{i}']=='complete' for i in range(2)),
                source_sha256=m['source_sha256'],ledger_sha256=sha(prepared/'ledger/state.json'))
            ending['model_work']=model_work(prepared,m)
            if m['mode']=='live':ending['real_model_calls']=ending['model_work']
            ending['controller_watch_sha256']={str(p):sha(p) for p in (prepared/'controller-watch').glob('*/*.json')}
            if elapsed>m['qa_execution_seconds'] or time.time()>=cutoff.timestamp():ending['status']='failed';ending['resource_ending_valid']=False
            write(prepared/'ending.json',ending)
        return ending


def verify(prepared):
    prepared=permitted(prepared);m=manifest_at(prepared);ledger=read(prepared/'ledger/state.json')
    ending=read(prepared/'ending.json') if (prepared/'ending.json').exists() else None
    if ledger['active_stage'] is not None or ending is not None and ending['ledger_sha256']!=sha(prepared/'ledger/state.json'):
        raise ValueError('Unclosed ledger or ending hash differs')
    if ledger['plan_sha256']!=sha(prepared/'ledger/plan.json') or ledger['status'] not in ['idle','failed']:
        raise ValueError('Closed immutable plan/ledger required')
    if abs(sum(r['wall_seconds'] for r in ledger['stage_receipts'])-ledger['heavy_process_wall_seconds_used'])>1e-6:
        raise ValueError('Ledger receipt sum differs')
    if ending is not None and (abs(sum(r['wall_seconds'] for r in ledger['stage_receipts'])-ending['charged_seconds'])>1e-6 or ending['charged_seconds']>900):
        raise ValueError('Immutable aggregate accounting differs')
    activation=read(prepared/'activation-consumed.json');owner=activation['owner'];identities={(owner['pid'],owner['created']):owner};controls=[]
    if activation['manifest_sha256']!=sha(prepared/'manifest.json'):raise ValueError('Activation manifest binding differs')
    if ending is not None:runtime.check_bindings(ending['controller_watch_sha256'])
    for path in (prepared/'controller-watch').glob('*/owned-processes.json'):
        for item in read(path):identities[item['pid'],item['created']]=item
    for path in (prepared/'controllers').glob('*.json'):
        item=read(path);identities[item['pid'],item['created']]=item
    for path in (prepared/'stages').glob('*/control.json'):
        control=read(path);cfg=read(path.parent/'config.json')
        if (control not in ledger['stage_receipts'] or control['config_sha256']!=sha(path.parent/'config.json') or
            cfg['source_sha256']!=m['source_sha256'] or cfg['manifest_sha256']!=sha(prepared/'manifest.json') or
            cfg['activation_sha256']!=sha(prepared/'activation-consumed.json') or not control['cleanup']['clean'] or control['cleanup']['forced']):
            raise ValueError('Stage/source/cleanup provenance differs')
        if (cfg['phase']!=path.parent.name or cfg['phase'] not in PHASES or cfg['worker_script']!=str(Path(__file__).resolve()) or
            cfg['qa']!=(m['mode']=='synthetic') or control['peak_tree_rss_bytes']>m['memory_bytes'] or control['wall_seconds']<0 or
            control['limits']['memory_bytes']!=m['memory_bytes'] or control['limits']['cpu_threads']!=2 or
            not 0<control['limits']['window_seconds']<=CEILINGS[cfg['phase']]):
            raise ValueError('Canonical phase or sampled resource envelope differs')
        for input_path in cfg['input_sha256']:
            if not permitted(input_path).is_relative_to(prepared):raise ValueError('Phase input escaped its owned workspace')
        runtime.check_bindings(cfg['input_sha256'])
        launch=read(path.parent/'launch.json')
        identities[launch['supervisor_pid'],launch['supervisor_create_time']]=dict(pid=launch['supervisor_pid'],created=launch['supervisor_create_time'])
        controls.append(control)
        for item in read(path.parent/'owned-processes.json'):identities[item['pid'],item['created']]=item
    if any(supervisor.alive(item) for item in identities.values()):raise ValueError('An owned identity remains alive')
    for path,expected in m['source_sha256'].items():
        if sha(prepared/'source-archive'/Path(path).relative_to(ROOT))!=expected:raise ValueError('Archived source differs')
    if ending is None:
        lower=420+sum(c['wall_seconds'] for c in controls)
        observed={};unknown_seen=False;stopped=False
        for phase in PHASES:
            folder=prepared/'stages'/phase
            if (folder/'control.json').exists():
                observed[phase]=read(folder/'control.json')['status'];stopped=observed[phase]!='complete'
            elif stopped:observed[phase]='not_attempted'
            elif (folder/'launch.json').exists() or (prepared/'controllers'/f'{phase}.json').exists():observed[phase]='attempted_outcome_unknown'
            elif not unknown_seen:observed[phase]='unknown';unknown_seen=True
            else:observed[phase]='not_attempted'
        current_boot=boot_identity();recorded=activation.get('boot_identity',dict(uuid=None))
        matched=recorded['uuid'] is not None and recorded['uuid']==current_boot['uuid']
        checked=time.monotonic();upper=420+checked-activation['started_monotonic'] if matched else None
        if upper is not None and upper<lower:raise ValueError('Interrupted clock bounds are inconsistent')
        cap='exceeded' if lower>900 else 'bounded' if upper is not None and upper<=900 else 'unverified'
        return dict(status='verified',run_outcome='interrupted',owned_processes_alive=0,owned_processes_ended=len(identities),
            exact_execution_seconds=None,exact_outer_elapsed_known=False,charge_bounds_seconds=[lower,upper],
            boot_identity_matched=matched,cap_compliance=cap,observed_phase_dispositions=observed,
            confirmed_model_work_lower_bounds=model_work(prepared,m),exact_model_work_known=False,
            verification_monotonic=checked,verified_at=datetime.now(timezone.utc).isoformat(),
            claim='Read-only incomplete execution reconstruction; no retry, scoring or completed result promotion')
    if ending['status']=='complete':
        if len(controls)!=4 or any(c['status']!='complete' for c in controls):raise ValueError('Four completed stages required')
        if not 0<=ending['execution_seconds']<=m['qa_execution_seconds'] or abs(ending['charged_seconds']-420-ending['execution_seconds'])>1e-6:
            raise ValueError('Completed outer accounting exceeds its frozen envelope')
        trace=checked_index_plan(prepared,m);media=checked_media(prepared,m,trace)
        trace=replay_window_locks(prepared,m,trace,media,2)
        final=read(prepared/'final-trace.json');long_video.replay(final)
        initial=read(prepared/'initial-prediction-lock.json');long_video.replay(initial)
        if long_video._hash(trace)!=long_video._hash(initial):raise ValueError('Initial prediction lock differs from full reconstruction')
        expected=long_video.transition(initial,'reply',dict(reply=read(m['private_reply_path'])['reply']))
        if expected!=final:raise ValueError('Final scripted reply/selection differs')
        if m['mode']=='live':
            expected_work=dict(image_batches_issued=10,image_batches_confirmed=10,image_frames_issued=150,image_frames_confirmed=150,text_issued=1,text_confirmed=1)
            work=model_work(prepared,m);coarse=read(prepared/'stages/coarse/result.json')
            if (work['coarse_encoder']!=expected_work or coarse['encoder_requests']!=expected_work or
                coarse['real_encoder_calls_confirmed']!=11 or work['localizer_calls_confirmed']!=2 or
                work['window_video_encoding_requests_confirmed']!=2 or work['window_text_encoding_requests_confirmed']!=2 or
                work['failed_window_attempts_without_confirmed_result']!=0):
                raise ValueError('Completed live encoder/localizer request accounting differs')
    if model_work(prepared,m)!=ending['model_work']:raise ValueError('Distinct recorded model-work accounting differs')
    reported=0 if m['mode']=='synthetic' else ending['model_work']
    if long_video._hash(ending['real_model_calls'])!=long_video._hash(reported):
        raise ValueError('Reported model-work alias differs from reconstructed accounting')
    if m['mode']=='synthetic':
        work=ending['model_work']
        if any(work['coarse_encoder'].values()) or any(work[k] for k in ['localizer_calls_confirmed','window_video_encoding_requests_confirmed','window_text_encoding_requests_confirmed']):
            raise ValueError('Synthetic execution cannot claim neural/model forwards')
    return dict(status='verified',run_outcome=ending['status'],stages=len(controls),owned_processes_alive=0,
                owned_processes_ended=len(identities),charged_seconds=ending['charged_seconds'],real_model_calls=ending['real_model_calls'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    if '--worker' in sys.argv:
        parser.add_argument('--worker',action='store_true');parser.add_argument('--output',type=Path,required=True);parser.add_argument('--stop-at',type=float,required=True)
        args=parser.parse_args();worker(args.output,args.stop_at);return
    commands=parser.add_subparsers(dest='command',required=True)
    p=commands.add_parser('prepare');p.add_argument('--output',type=Path,required=True);p.add_argument('--mode',choices=['synthetic','live'],default='synthetic');p.add_argument('--readiness',type=Path);p.add_argument('--scenario',choices=['normal','fail-coarse','slow-coarse','probe-reply','stall-controller'],default='normal');p.add_argument('--qa-execution-seconds',type=float,default=480)
    for name in ['execute','verify','stage-controller']:
        p=commands.add_parser(name);p.add_argument('--prepared',type=Path,required=True)
        if name=='execute':p.add_argument('--instruction',required=True);p.add_argument('--hard-stop-at',required=True);p.add_argument('--qa-boot-identity',choices=['current','missing','mismatch'],default='current')
        if name=='stage-controller':p.add_argument('--phase',choices=PHASES,required=True)
    args=parser.parse_args()
    if args.command=='prepare':result=prepare(args.output,args.mode,args.readiness,args.scenario,args.qa_execution_seconds)
    elif args.command=='execute':result=execute(args.prepared,args.instruction,args.hard_stop_at,args.qa_boot_identity)
    elif args.command=='verify':result=verify(args.prepared)
    else:
        if not stage_controller(permitted(args.prepared),args.phase):raise SystemExit(1)
        return
    print(json.dumps(result,indent=2))
    if args.command=='execute' and result['status']!='complete':raise SystemExit(1)


if __name__=='__main__':main()
