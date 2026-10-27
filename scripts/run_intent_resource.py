"""Fresh eight-source resource pilot; never fit models or score targets."""
import argparse,fcntl,hashlib,importlib.metadata,json,os,shutil,signal,subprocess,sys,tempfile,threading,time,urllib.request
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];COURSE=ROOT.parent
sys.path[:0]=[str(ROOT/'src'),str(COURSE),str(COURSE/'time-series-benchmark/scripts')]
FIELDS={'source_video_id','vid','qid','query','duration','split','media_url'}
PROTOCOL='docs/intent-resource-pilot-20261020.md'

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def save(path,value):
    path=Path(path);temporary=path.with_suffix(path.suffix+'.tmp')
    with temporary.open('w') as out:json.dump(value,out,indent=2,allow_nan=False);out.flush();os.fsync(out.fileno())
    temporary.replace(path)

def selected_rows(plan,files,synthetic=False):
    result=[]
    for split in ['train','development']:
        rows=[r for r in plan['rows'] if r['split']==split and r['status']=='metadata_eligible'][:4]
        if len(rows)!=4:raise ValueError('Insufficient frozen eligible sources')
        for row in rows:
            location=files.get(row['vid']+'.mp4')
            url=location if synthetic else 'https://huggingface.co/datasets/ayushsdev/qvhighlights-videos/resolve/085b603a6b9fdf3db7508398614307c24ba5600d/'+location if location else None
            result.append({**{k:row[k] for k in ['source_video_id','vid','qid','query','duration','split']},'media_url':url})
    if len({r['source_video_id'] for r in result})!=8 or any(set(r)!=FIELDS for r in result):raise ValueError('Invalid resource-only allowlist')
    return result

def prepare(intent_plan,output,hard_stop):
    if output.exists():raise ValueError('Resource preparation already exists')
    p=intent_plan/'manifest.json';m=json.loads(p.read_text())
    if m['scope']!='video-intent-metadata-only' or m['preparation_source_sha256']!=sha(ROOT/'scripts/prepare_intent_study.py'):raise ValueError('Wrong intent source freeze')
    exclusions=json.loads(Path(m['exclusions_path']).read_text())
    if not exclusions['independently_verified'] or sha(m['exclusions_path'])!=m['exclusions_sha256'] or sha(m['annotation_path'])!=m['annotation_sha256']:raise ValueError('Reviewed metadata inputs changed')
    for path,h in exclusions['input_sha256'].items():
        if sha(path)!=h:raise ValueError('Exclusion provenance changed')
    mirror=ROOT/'provenance/video_mirror.json';files={Path(r['rfilename']).name:r['rfilename'] for r in json.loads(mirror.read_text())['siblings']}
    original=json.loads((ROOT/'outputs/feedback-study-20261019/manifest.json').read_text());checkpoint=Path(original['baseline_checkpoint']);clip=ROOT/'.cache/ViT-B-32.pt'
    if sha(checkpoint)!=original['baseline_checkpoint_expected_sha256'] or sha(clip)!='40d365715913c9da98579312b702a82c18be219cc2a73407c4526f58eba950af':raise ValueError('Pinned weights missing or changed')
    sources=[Path(__file__).resolve(),ROOT/'tests/e2e_intent_resource.py',ROOT/'tests/e2e_intent_decode.py',ROOT/PROTOCOL,ROOT/'scripts/run_clip_fallback.py',ROOT/'src/clarify_video/inference.py',ROOT/'src/clarify_video/data.py',ROOT/'src/clarify_video/metrics.py',ROOT/'requirements.lock.txt',COURSE/'research_stage.py',COURSE/'time-series-benchmark/scripts/run_weather.py',COURSE/'time-series-benchmark/scripts/run_forda_study_queue.py',*sorted((ROOT/'vendor/moment_detr').rglob('*.py'))]
    versions={}
    for line in (ROOT/'requirements.lock.txt').read_text().splitlines():
        if line and not line.startswith('#'):
            name,version=line.split('==');actual=importlib.metadata.version(name)
            if actual!=version:raise ValueError('Current video runtime differs: '+name)
            versions[name]=actual
    value=dict(scope='video-intent-eight-resource-only',project_root=str(ROOT),protocol_relative='video-clarification/'+PROTOCOL,rows=selected_rows(m,files),source_sha256={str(path):sha(path) for path in sources},input_sha256={str(path):sha(path) for path in [p,mirror,checkpoint,clip,Path(m['exclusions_path'])]},versions=versions,seconds_cap=600,report_reserve_seconds=30,setup_QA_debit_seconds=60,source_seconds_cap=120,per_source_payload_bytes=45000000,total_payload_bytes=360000000,min_free_disk_bytes=5000000000,cpu_threads=2,sampled_memory_bytes=3000000000,hard_stop_at=hard_stop,baseline_checkpoint=str(checkpoint),clip_checkpoint=str(clip),scientific_fitting=False,quality_scoring=False,confirmation_outcomes_closed=True,automatic_retry=False)
    output.mkdir(parents=True);save(output/'manifest.json',value)

def download(url,destination,limit,payload,check):
    if destination.exists() or destination.with_suffix('.partial').exists():raise ValueError('No media retry or overwrite')
    if url is None:raise ValueError('Frozen clip absent from pinned mirror; no replacement')
    start=payload['bytes'];size=0
    with urllib.request.urlopen(url,timeout=30) as response:
        length=int(response.headers.get('Content-Length','0'))
        if length>limit:raise ValueError('Source exceeds payload limit')
        with destination.with_suffix('.partial').open('xb') as stream:
            while not length or size<length:
                check();remaining=limit-size
                if remaining<=0:raise ValueError('Source payload exhausted')
                allowance=min(1024*1024,remaining);payload['bytes']+=allowance;save(destination.parent/'payload.json',payload)
                chunk=response.read(allowance)
                payload['bytes']-=allowance-len(chunk);save(destination.parent/'payload.json',payload)
                if not chunk:break
                stream.write(chunk);size+=len(chunk)
        if not size or length and size!=length:raise ValueError('Incomplete media; preserve partial')
    destination.with_suffix('.partial').replace(destination)
    return payload['bytes']-start

def read_video_limited(loader,path):
    import numpy as np
    import torch
    import ffmpeg
    info=loader._get_video_info(path);height,width=loader._get_output_dim(info['height'],info['width']);duration=info['duration'];fps=loader.framerate
    if 0<duration<1/fps+.1:fps=2/max(int(duration),1)
    command=ffmpeg.input(path,threads=1).filter('fps',fps=fps).filter('scale',width,height)
    if loader.centercrop:command=command.crop(int((width-loader.size)/2),int((height-loader.size)/2),loader.size,loader.size)
    command=command.output('pipe:',format='rawvideo',pix_fmt='rgb24',threads=1).global_args('-filter_threads','1','-filter_complex_threads','1')
    raw,_=command.run(capture_stdout=True,quiet=True)
    if loader.centercrop and isinstance(loader.size,int):height=width=loader.size
    return torch.from_numpy(np.frombuffer(raw,np.uint8).reshape([-1,height,width,3]).astype('float32')).permute(0,3,1,2)

def make_localizer():
    import numpy as np
    import torch
    import ffmpeg
    torch.set_num_threads(2);torch.set_num_interop_threads(2)
    from run_clip_fallback import localizer
    model=localizer()
    import types
    model.encoder.video_loader.read_video_from_file=types.MethodType(read_video_limited,model.encoder.video_loader)
    return model

def worker(output,stop_at):
    cfg=json.loads((output/'config.json').read_text());prepared=Path(cfg['prepared']);m=json.loads((prepared/'manifest.json').read_text());synthetic=cfg['synthetic'];stopped=False;source_started=None;rows=[];attempts=[];failure=None;payload={'bytes':0};initializations=0
    def stop(*unused):
        nonlocal stopped
        stopped=True
    for signum in [signal.SIGTERM,signal.SIGINT]:signal.signal(signum,stop)
    def check():
        if stopped or time.time()>=stop_at:raise InterruptedError('owned_stop_or_window')
        if source_started is not None and time.monotonic()-source_started>=m['source_seconds_cap']-min(25,m['source_seconds_cap']/3):raise TimeoutError('per_source_timeout')
        if shutil.disk_usage(output).free<m['min_free_disk_bytes']:raise RuntimeError('disk_reserve')
    def progress(phase,source=None):save(output/'pilot-progress.json',dict(phase=phase,active_source=source,source_started_monotonic=source_started,completed=len(rows),attempted=attempts,payload_bytes=payload['bytes']))
    try:
        for _ in range(20):
            if (output/'launch.json').exists():break
            time.sleep(.05)
        launch=json.loads((output/'launch.json').read_text())
        if launch['worker_pid']!=os.getpid() or launch['supervisor_pid']!=os.getppid():raise ValueError('Worker not owned by recorded supervisor')
        if sha(prepared/'manifest.json')!=cfg['manifest_sha256']:raise ValueError('Resource manifest changed')
        if len(m['rows'])!=8 or len({r['source_video_id'] for r in m['rows']})!=8 or any(set(r)!=FIELDS or r['split'] not in ['train','development'] for r in m['rows']):raise ValueError('Privileged or nonallowlisted worker input')
        for path,h in {**m['source_sha256'],**m['input_sha256']}.items():
            if sha(path)!=h:raise ValueError('Frozen resource input/source changed')
        if synthetic and output.is_relative_to(ROOT):raise ValueError('Synthetic worker must be isolated from real project')
        for name,expected in m['versions'].items():
            if importlib.metadata.version(name)!=expected:raise ValueError('Frozen runtime version changed: '+name)
        check();progress('initializing');began=time.monotonic()
        model=None if synthetic else make_localizer();initializations=1;init_seconds=time.monotonic()-began
        for index,row in enumerate(m['rows']):
            check();source_started=time.monotonic();source=row['source_video_id'];attempts.append(source);progress('media',source);case=output/f'case-{index:02}';case.mkdir();before=payload['bytes'];download_started=time.monotonic()
            download(row['media_url'],case/'video.mp4',min(m['per_source_payload_bytes'],m['total_payload_bytes']-before),payload,check);download_seconds=time.monotonic()-download_started
            if synthetic:
                if m['scenario']=='failure' and index==1:raise RuntimeError('synthetic_decode_failure')
                if m['scenario']=='hard_exit' and index==1:os._exit(9)
                if m['scenario']=='source_timeout':
                    subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'])
                    while True:check();time.sleep(.02)
                cache=case/'features.npz';cache.write_bytes(b'synthetic-cache');prediction=dict(source_video_id=source,vid=row['vid'],qid=row['qid'],duration=row['duration'],candidates=[dict(start=0.,end=2.,score=.9-i*.01,rank=i+1) for i in range(10)]);feature_seconds=localizer_seconds=0.;frames,tokens=10,5
            else:
                check();progress('encoding',source)
                from clarify_video import inference
                cache=case/'features.npz';inference.feature_cache_path=lambda video_sha,query:cache
                prediction=model.predict(case/'video.mp4',row['query'],row['duration']);check()
                if prediction['feature_cache_hit']:raise ValueError('Cold resource pilot unexpectedly reused features')
                import numpy as np
                with np.load(cache,allow_pickle=False) as arrays:frames,tokens=len(arrays['video']),len(arrays['text'])
                if not 0<frames<=75 or not 0<tokens<=77:raise ValueError('Preprocessing feature count mismatch')
                feature_seconds=prediction['feature_seconds'];localizer_seconds=prediction['localizer_seconds'];prediction={**{k:row[k] for k in ['source_video_id','vid','qid','duration']},'candidates':prediction['candidates']}
            prediction_path=case/'original-prediction.json';save(prediction_path,prediction)
            rows.append(dict(source_video_id=source,vid=row['vid'],qid=row['qid'],split=row['split'],duration=row['duration'],download_seconds=download_seconds,feature_seconds=feature_seconds,localizer_seconds=localizer_seconds,total_seconds=time.monotonic()-source_started,payload_bytes=payload['bytes']-before,media_bytes=(case/'video.mp4').stat().st_size,media_sha256=sha(case/'video.mp4'),frames=frames,tokens=tokens,cache_path=str(cache),cache_bytes=cache.stat().st_size,cache_sha256=sha(cache),prediction_path=str(prediction_path),prediction_sha256=sha(prediction_path)))
            source_started=None;progress('between_sources');save(output/'completed-sources.json',rows)
    except Exception as error:
        failure=dict(reason=str(error),type=type(error).__name__,source=attempts[-1] if attempts else None)
    save(output/'result.json',dict(status='complete' if len(rows)==8 and failure is None else 'partial',planned=8,completed=len(rows),attempted=len(attempts),rows=rows,failure=failure,initializations=initializations,initialization_seconds=init_seconds if initializations else None,payload_bytes=payload['bytes'],automatic_retry=False,quality_metrics=False,model_fitting=False))

def run(prepared,activation=None,fixture=False):
    import psutil
    import research_stage as stage
    m=json.loads((prepared/'manifest.json').read_text());deadline=datetime.fromisoformat(m['hard_stop_at']).timestamp();stopped=False;watch_reason=None;done=threading.Event();guard=None
    def stop(*unused):
        nonlocal stopped
        stopped=True
    previous={s:signal.getsignal(s) for s in [signal.SIGTERM,signal.SIGINT]}
    for signum in previous:signal.signal(signum,stop)
    if not fixture:
        a=json.loads(activation.read_text());now=datetime.now(timezone.utc)
        if a['authorized'] is not True or a['scope']!=m['scope'] or a['manifest_sha256']!=sha(prepared/'manifest.json') or not 0<=(now-datetime.fromisoformat(a['authorized_at'])).total_seconds()<=3600 or not now<datetime.fromisoformat(a['expires_at'])<=datetime.fromisoformat(m['hard_stop_at']):raise ValueError('Invalid resource activation')
        if a['seconds_cap']!=600 or a['cpu_threads']!=2 or a['sampled_memory_bytes']!=3000000000 or not a['user_instruction'].strip():raise ValueError('Resource authority differs')
        if (prepared/'activation-consumed.json').exists():raise ValueError('Resource activation consumed')
        if m['scope']!='video-intent-eight-resource-only' or m['project_root']!=str(ROOT) or not prepared.is_relative_to(ROOT/'outputs'):raise ValueError('Wrong production preparation')
        if m['seconds_cap']!=600 or m['setup_QA_debit_seconds']!=60 or m['report_reserve_seconds']!=30 or m['source_seconds_cap']!=120 or m['total_payload_bytes']!=360000000 or m['per_source_payload_bytes']!=45000000 or m['min_free_disk_bytes']!=5000000000 or m['cpu_threads']!=2 or m['sampled_memory_bytes']!=3000000000:raise ValueError('Immutable resource controls changed')
    else:a={'authorized':True,'scope':'synthetic-only'}
    for path,h in {**m['source_sha256'],**m['input_sha256']}.items():
        if sha(path)!=h:raise ValueError('Resource preparation changed')
    lock_path=stage.ROOT/'outputs/phase2-pilots-20261015/compute.lock';lock_path.parent.mkdir(parents=True,exist_ok=True)
    with lock_path.open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (prepared/'activation-consumed.json').open('x') as f:json.dump(a,f,indent=2)
        ledger=prepared/'ledger';ledger.mkdir();plan=dict(research_memo=m['protocol_relative'],research_memo_sha256=sha(stage.ROOT/m['protocol_relative']),session_max_seconds=600,aggregate_heavy_process_wall_seconds=600,sampled_process_tree_memory_bytes=3000000000,cpu_threads=2)
        save(ledger/'plan.json',plan);save(ledger/'state.json',dict(status='idle',plan_sha256=sha(ledger/'plan.json'),active_stage=None,heavy_process_wall_seconds_used=float(m['setup_QA_debit_seconds']),stage_receipts=[dict(kind='conservative_setup_and_synthetic_QA_debit',status='complete',wall_seconds=float(m['setup_QA_debit_seconds']))]));stage.BATCH=ledger
        save(prepared/'launch.json',dict(pid=os.getpid(),create_time=psutil.Process().create_time(),manifest_sha256=sha(prepared/'manifest.json')))
        os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2',CUDA_VISIBLE_DEVICES='-1',PYTHONDONTWRITEBYTECODE='1')
        output=prepared/'pilot'
        def watch():
            nonlocal watch_reason
            while not done.wait(.05):
                p=output/'pilot-progress.json'
                if p.exists():
                    progress=json.loads(p.read_text());started=progress['source_started_monotonic']
                    if started is not None and time.monotonic()-started>=m['source_seconds_cap']-min(20,m['source_seconds_cap']/4):watch_reason='per_source_timeout'
                if shutil.disk_usage(prepared).free<m['min_free_disk_bytes']:watch_reason='disk_reserve'
                if watch_reason:os.kill(os.getpid(),signal.SIGTERM);return
        monitor=threading.Thread(target=watch);monitor.start()
        try:
            if not fixture:
                guard=subprocess.Popen(['/usr/bin/caffeinate','-i','-w',str(os.getpid())],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);save(prepared/'sleep-guard.json',dict(pid=guard.pid,create_time=psutil.Process(guard.pid).create_time(),bound_to_supervisor=os.getpid()))
            recipe=dict(worker_script=str(Path(__file__).resolve()),qa=fixture,source_sha256=m['source_sha256'],prepared=str(prepared),manifest_sha256=sha(prepared/'manifest.json'),synthetic=fixture)
            window=min(600-m['setup_QA_debit_seconds']-m['report_reserve_seconds'],deadline-time.time()-m['report_reserve_seconds'])
            if window<=30:raise ValueError('Insufficient overnight resource window')
            if fixture and m['scenario']=='prelaunch_stop':stop()
            if stopped:
                watch_reason=watch_reason or 'user_stop_prelaunch';control=dict(status='not_started',wall_seconds=0.,cleanup=None,termination_reason=watch_reason)
            else:control=stage.run_stage(output,recipe,window,sys.executable if fixture else ROOT/'.venv/bin/python',on_stop=stop)
            began=time.monotonic()
            if (output/'result.json').exists():result=json.loads((output/'result.json').read_text())
            else:
                committed=json.loads((output/'completed-sources.json').read_text()) if (output/'completed-sources.json').exists() else []
                progress=json.loads((output/'pilot-progress.json').read_text()) if (output/'pilot-progress.json').exists() else {'attempted':[]}
                highwater=max([json.loads(p.read_text())['bytes'] for p in output.glob('case-*/payload.json')],default=0)
                result=dict(status='partial',completed=len(committed),attempted=len(progress['attempted']),rows=committed,payload_bytes=highwater,failure={'reason':'worker_ended_without_result'})
            ending=dict(status=result['status'],completed=result['completed'],attempted=result['attempted'],stop_reason=watch_reason or result['failure']['reason'] if result['failure'] else watch_reason,control=control,resource_result=result,no_automatic_continuation=True,quality_scored=False)
            if control['status']!='complete':ending['status']='partial'
            save(prepared/'ending.json',ending);state=json.loads((ledger/'state.json').read_text());debit=time.monotonic()-began;state['stage_receipts'].append(dict(kind='cached_resource_reporting',status='complete',wall_seconds=debit));state['heavy_process_wall_seconds_used']+=debit;save(ledger/'state.json',state)
        finally:
            done.set();monitor.join()
            if guard is not None and guard.poll() is None:guard.terminate();guard.wait(timeout=3)
            for signum,handler in previous.items():signal.signal(signum,handler)

def fixture(output,scenario):
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    import research_stage as stage
    import psutil
    if output.exists():raise ValueError('Fixture output exists')
    output.mkdir(parents=True)
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            payload=b'x'*(131072 if scenario=='payload' else 1000);self.send_response(200);self.send_header('Content-Length',str(len(payload)));self.end_headers();self.wfile.write(payload)
        def log_message(self,*args):pass
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever);thread.start()
    try:
        with tempfile.TemporaryDirectory(prefix='resource-fixture-course-') as tmp:
            course=Path(tmp);prepared=course/'video-clarification/outputs/pilot';prepared.mkdir(parents=True);memo=course/'protocol.md';memo.write_text('Synthetic owned resource enforcement only')
            for name in ['forda-study-training.lock','forda-pooling-training.lock']:
                path=course/'time-series-benchmark/outputs'/name;path.parent.mkdir(parents=True,exist_ok=True);path.touch()
            planned=dict(rows=[dict(source_video_id=f'fixture-{i}',vid=f'fixture-{i}_0_20',qid=i,query='synthetic',duration=20.,split='train' if i<4 else 'development',status='metadata_eligible',intended_pair=[[0,2],[18,20]],all_references=[[0,2],[18,20]]) for i in range(8)])
            files={r['vid']+'.mp4':f'http://127.0.0.1:{server.server_port}/{i}' for i,r in enumerate(planned['rows'])};rows=selected_rows(planned,files,True)
            m=dict(scope='synthetic-only',rows=rows,source_sha256={str(Path(__file__).resolve()):sha(__file__)},input_sha256={},seconds_cap=600,setup_QA_debit_seconds=60,report_reserve_seconds=30,source_seconds_cap=1.5 if scenario=='source_timeout' else 120,per_source_payload_bytes=65536,total_payload_bytes=524288,min_free_disk_bytes=0,hard_stop_at=datetime.fromtimestamp(time.time()+120,timezone.utc).isoformat(),scenario=scenario,protocol_relative='protocol.md',versions={'pip':'0.invalid'} if scenario=='runtime_refusal' else {})
            save(prepared/'manifest.json',m);stage.ROOT=course;run(prepared,fixture=True);ending=json.loads((prepared/'ending.json').read_text());state=json.loads((prepared/'ledger/state.json').read_text());result=ending['resource_result'];alive=False
            if (prepared/'pilot/launch.json').exists():
                launch=json.loads((prepared/'pilot/launch.json').read_text())
                try:p=psutil.Process(launch['worker_pid']);alive=abs(p.create_time()-launch['worker_create_time'])<.01 and p.is_running() and p.status()!=psutil.STATUS_ZOMBIE
                except psutil.NoSuchProcess:alive=False
            verified=all(sha(r['cache_path'])==r['cache_sha256'] and sha(r['prediction_path'])==r['prediction_sha256'] for r in result['rows'])
            save(output/'fixture-summary.json',dict(scenario=scenario,status=ending['status'],completed=result['completed'],attempted=result['attempted'],stop_reason=ending['stop_reason'],allowlisted_sources=8,train_sources=4,development_sources=4,confirmation_sources=0,privileged_input_fields=sorted(set().union(*(set(r)-FIELDS for r in rows))),same_frozen_sample=[r['source_video_id'] for r in rows]==[r['source_video_id'] for r in planned['rows']],no_model_or_quality_metrics=not result.get('model_fitting',False) and not result.get('quality_metrics',False),owned_children_ended=not alive and (ending['control']['cleanup'] is None or ending['control']['cleanup']['clean']),ledger_reconciled=abs(state['heavy_process_wall_seconds_used']-sum(r['wall_seconds'] for r in state['stage_receipts']))<1e-6,charged_seconds=state['heavy_process_wall_seconds_used'],payload_bytes=result['payload_bytes'],payload_cap=m['total_payload_bytes'],all_cache_and_prediction_hashes_verified=verified,automatic_retry=False))
    finally:server.shutdown();thread.join();server.server_close()

def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command')
    if len(sys.argv)>1 and sys.argv[1]=='--worker':
        parser=argparse.ArgumentParser();parser.add_argument('--worker',action='store_true');parser.add_argument('--output',type=Path,required=True);parser.add_argument('--stop-at',type=float,required=True);a=parser.parse_args();worker(a.output,a.stop_at);return
    p=sub.add_parser('prepare');p.add_argument('--intent-plan',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--hard-stop',required=True)
    p=sub.add_parser('run');p.add_argument('--prepared',type=Path,required=True);p.add_argument('--activation',type=Path,required=True)
    p=sub.add_parser('fixture');p.add_argument('--output',type=Path,required=True);p.add_argument('--scenario',choices=['complete','failure','payload','source_timeout','hard_exit','runtime_refusal','prelaunch_stop'],required=True)
    a=parser.parse_args()
    if a.command=='prepare':prepare(a.intent_plan.resolve(),a.output.resolve(),a.hard_stop)
    elif a.command=='run':run(a.prepared.resolve(),a.activation.resolve())
    elif a.command=='fixture':fixture(a.output.resolve(),a.scenario)
    else:parser.error('Command required')

if __name__=='__main__':main()
