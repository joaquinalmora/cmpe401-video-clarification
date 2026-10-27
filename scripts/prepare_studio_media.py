"""Freeze and supervise target-free canonical media preparation for all70 sources."""
import argparse
from collections import Counter
from datetime import datetime,timedelta,timezone
import fcntl
from fractions import Fraction
import hashlib
import json
import math
import os
import signal
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from clarify_video import studio_runtime as runtime,scoped_supervision as supervision
from clarify_video.studio_natural_selection import PARENT,PARENT_SHA
PROTOCOL=ROOT/'docs/studio-media-canonicalization-20261026.md'
NORMALIZATION=ROOT/'outputs/studio-fit-media-main-20261026/manifest.json'
ROW_FIELDS={'source_video_id','vid','qid','query','duration','case_index','media_path','media_sha256','media_bytes','prediction_path','prediction_sha256'}


def digest(path,check=lambda:None):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        while True:
            check();chunk=stream.read(1024*1024)
            if not chunk:return h.hexdigest()
            h.update(chunk)


def sources():
    paths=[Path(__file__).resolve(),PROTOCOL,ROOT/'tests/e2e_studio_media.py',ROOT/'src/clarify_video/studio_runtime.py',ROOT/'src/clarify_video/scoped_supervision.py',ROOT/'src/clarify_video/studio_fit_media.py',ROOT/'src/clarify_video/studio_natural_selection.py']
    return {str(path):digest(path) for path in paths}


def bindings(values,check=lambda:None):
    for name,expected in values.items():
        path=Path(name)
        if 'Confidential' in path.parts:raise ValueError('Confidential path forbidden')
        resolved=path.resolve()
        if 'Confidential' in resolved.parts or not resolved.is_relative_to(ROOT):raise ValueError('Binding outside implementation')
        if digest(resolved,check)!=expected:raise ValueError('Frozen binding changed: '+name)


def tool_info():
    result={}
    for name in ['ffmpeg','ffprobe']:
        path=Path(shutil.which(name)).resolve();version=subprocess.run([str(path),'-version'],capture_output=True,text=True,check=True,timeout=10).stdout.splitlines()[0]
        result[name]=dict(path=str(path),sha256=digest(path),version=version)
    return result


def check_tools(tools,check=lambda:None):
    for item in tools.values():
        if digest(item['path'],check)!=item['sha256']:raise ValueError('Frozen media tool changed')


def run_tool(command,seconds,check=lambda:None,log=None):
    with subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as process:
        until=time.monotonic()+seconds
        try:
            while True:
                check()
                if time.monotonic()>=until:raise TimeoutError('Media subprocess deadline')
                try:out,err=process.communicate(timeout=.1);break
                except subprocess.TimeoutExpired:pass
            if log is not None:runtime.write_new(log,dict(command=command,returncode=process.returncode,stderr=err.decode(errors='replace')))
            if process.returncode:raise RuntimeError('Media subprocess failed; inspect owned tool log')
            return out
        finally:
            if process.poll() is None:
                process.terminate()
                try:process.wait(timeout=2)
                except subprocess.TimeoutExpired:process.kill();process.wait(timeout=2)


def probe(path,tools,check=lambda:None):
    command=[tools['ffprobe']['path'],'-v','error','-threads','1','-protocol_whitelist','file,pipe','-show_streams','-show_format','-of','json',str(path)]
    return runtime.strict_json(run_tool(command,10,check).decode())


def summary(metadata):
    videos=[s for s in metadata['streams'] if s['codec_type']=='video']
    if len(videos)!=1:raise ValueError('Exactly one video stream required')
    video=videos[0];base=Fraction(video['time_base']);fps=Fraction(video['avg_frame_rate']);nominal=Fraction(video['r_frame_rate'])
    if base<=0 or fps<=0 or fps!=nominal or type(video['width']) is not int or type(video['height']) is not int or min(video['width'],video['height'])<=0:raise ValueError('Supported dimensions/timebase/matching frame rates required')
    origin=Fraction(video['start_pts'])*base if 'start_pts' in video else Fraction(video['start_time'])
    if origin!=0 or Fraction(metadata['format']['start_time'])!=0:raise ValueError('Zero video and container origin required')
    extent=Fraction(video['duration_ts'])*base if 'duration_ts' in video else Fraction(video['duration'])
    container=Fraction(metadata['format']['duration'])
    if extent<=0 or container<=0:raise ValueError('Positive finite media extent required')
    return dict(video_extent=str(extent),container_extent=str(container),fps=str(fps),time_base=str(base),origin='0',width=video['width'],height=video['height'],frames=int(video['nb_frames']) if 'nb_frames' in video else None)


def classify(metadata,declared):
    s=summary(metadata);t=Fraction(s['video_extent']);container=Fraction(s['container_extent']);d=Fraction(str(declared));fps=Fraction(s['fps'])
    if not 0<d<=150:raise ValueError('Declared extent must be in(0,150]')
    if t<=150 and container<=150 and abs(t-d)<=Fraction(15,100) and abs(container-d)<=Fraction(15,100):kind='identity'
    elif 0<t-d<=1/fps:kind='overhang'
    elif 0<d-t<2 and d.denominator==1 and d%2==0 and d==2*math.ceil(t/2):kind='padding'
    else:raise ValueError('Unsupported media extent; full cohort refused')
    if kind!='identity' and (30*d).denominator!=1:raise ValueError('Declared endpoint does not have an exact30fps frame count')
    return kind,s


def verify_output(metadata,row):
    s=summary(metadata);d=Fraction(str(row['duration']));tick=Fraction(s['time_base'])
    if Fraction(s['fps'])!=30 or s['frames']!=30*d or any(abs(Fraction(s[k])-d)>tick or Fraction(s[k])>150 or abs(Fraction(s[k])-d)>Fraction(15,100) for k in ['video_extent','container_extent']) or any(s[k]!=row['pre_summary'][k] for k in ['width','height']):raise ValueError('Canonical output endpoint/frame/dimension verification failed')
    return s


def presentation(path,tools,s,declared,check=lambda:None):
    command=[tools['ffprobe']['path'],'-v','error','-threads','1','-protocol_whitelist','file,pipe','-select_streams','v:0','-show_packets','-show_entries','packet=pts,duration','-of','json',str(path)]
    data=runtime.strict_json(run_tool(command,10,check).decode());packets=data['packets'];tick=Fraction(s['time_base']);d=Fraction(str(declared));times=sorted((Fraction(packet['pts'])*tick,Fraction(packet['duration'])*tick) for packet in packets)
    if len(times)!=30*d or len({start for start,_ in times})!=len(times) or times[0][0]!=0 or any(abs(start-Fraction(index,30))>tick or abs(duration-Fraction(1,30))>tick for index,(start,duration) in enumerate(times)) or abs(times[-1][0]+times[-1][1]-d)>tick:raise ValueError('Canonical presentation timestamps/durations differ from exact30fps timeline')
    return dict(packet_count=len(times),unique_pts=True,first_pts=str(times[0][0]),last_end=str(times[-1][0]+times[-1][1]),time_base=s['time_base'],packet_sha256=hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest(),command=command)


def normalized_at(path,synthetic,check=lambda:None):
    path=runtime.permitted(path)
    if not synthetic and path!=NORMALIZATION:raise ValueError('Production requires the fixed original normalization')
    m=runtime.read_json(path);freeze=path.with_name('manifest-freeze.json')
    if runtime.read_json(freeze)!={'sha256':digest(path)} or m['scope']!='fixed-fit70-media-provenance-v1' or m['status']!='complete' or m['synthetic'] is not synthetic or len(m['rows'])!=70 or any(set(row)!=ROW_FIELDS for row in m['rows']) or len({r['source_video_id'] for r in m['rows']})!=70 or m['annotation_targets_read'] is not False or m['quality_scoring'] is not False or m['no_redraw'] is not True or m['model_calls']!=0:raise ValueError('Successful exact70 target-free original normalization required')
    inputs={str(path):digest(path),str(freeze):digest(freeze)}|m['input_sha256']
    if not synthetic:
        if inputs.get(str(PARENT/'manifest.json'))!=PARENT_SHA:raise ValueError('Fixed parent lineage required')
        parent=runtime.read_json(PARENT/'manifest.json')
        if digest(PARENT/'manifest.json')!=PARENT_SHA or [r['source_video_id'] for r in m['rows']]!=parent['fit_sources']:raise ValueError('Fixed70 fitting-source order differs')
    for row in m['rows']:
        media=runtime.permitted(row['media_path'])
        if inputs.get(str(media))!=row['media_sha256'] or media.stat().st_size!=row['media_bytes']:raise ValueError('Original normalization media provenance differs')
    bindings(inputs,check);return m,inputs


def prepare(normalized,output,synthetic=False,readiness=None):
    began=time.monotonic()
    def check():
        if time.monotonic()-began>=300:raise TimeoutError('Media preflight exceeded fixed300second QA debit')
    output=runtime.permitted(output)
    if output.exists():raise ValueError('Fresh preparation directory required')
    source=sources()
    if not synthetic:
        if readiness is None:raise ValueError('Current source-bound canonicalizer QA required')
        readiness=runtime.permitted(readiness);ready=runtime.read_json(readiness)
        if ready['status']!='passed' or ready['synthetic_only'] is not True or ready['source_sha256']!=source:raise ValueError('Current source-bound synthetic QA required')
    m,inputs=normalized_at(normalized,synthetic,check);check();tools=tool_info();check()
    if shutil.disk_usage(ROOT).free<5_000_000_000:raise ValueError('5GB disk reserve required')
    rows=m['rows']
    if readiness is not None:inputs[str(readiness)]=digest(readiness)
    check();plan=dict(scope='studio-media-plan-v1',prepare_seconds=time.monotonic()-began,prepare_accounting='Measured preflight within fixed300second QA debit',synthetic=synthetic,normalization_path=str(Path(normalized).resolve()),normalization_sha256=digest(normalized),rows=rows,source_sha256=source,input_sha256=inputs,tools=tools,seconds_cap=1800,qa_debit_seconds=300,report_reserve_seconds=120,worker_seconds_cap=1380,render_seconds_cap=60,cpu_threads=2,memory_bytes=3000000000,annotation_targets_read=False,quality_scoring=False,no_redraw=True)
    output.mkdir(parents=True);runtime.write_new(output/'plan.json',plan);runtime.write_new(output/'plan-freeze.json',dict(sha256=digest(output/'plan.json')))
    return dict(status='prepared',classified=False,sources=70,prepared=str(output))


def plan_at(prepared,check=lambda:None):
    prepared=runtime.permitted(prepared);p=runtime.read_json(prepared/'plan.json')
    if runtime.read_json(prepared/'plan-freeze.json')!={'sha256':digest(prepared/'plan.json')} or p['scope']!='studio-media-plan-v1' or len(p['rows'])!=70 or any(p[k]!=v for k,v in dict(seconds_cap=1800,qa_debit_seconds=300,report_reserve_seconds=120,worker_seconds_cap=1380,render_seconds_cap=60,cpu_threads=2,memory_bytes=3000000000).items()):raise ValueError('Frozen media plan/envelope differs')
    bindings(p['source_sha256'],check);bindings(p['input_sha256'],check);check_tools(p['tools'],check);return p


def transformed_row(row,metadata,index,prepared):
    kind,s=classify(metadata,row['duration']);t=Fraction(s['video_extent']);d=Fraction(str(row['duration']))
    return dict(row,transform=kind,pre_metadata=metadata,pre_summary=s,synthetic_tail=[float(t),float(d)] if kind=='padding' else None,source_overhang=float(t-d) if kind=='overhang' else None,derivative_path=str(prepared/'derivatives'/f'{index:04}.mp4') if kind!='identity' else row['media_path'])


def worker(stage,stop_at):
    import psutil
    stage=runtime.permitted(stage);config=runtime.read_json(stage/'config.json');prepared=runtime.permitted(config['prepared']);activation=runtime.read_json(prepared/'activation-consumed.json');owner=activation['owner'];interrupted=False
    def request_stop(*unused):
        nonlocal interrupted
        interrupted=True
    for signum in [signal.SIGTERM,signal.SIGINT]:signal.signal(signum,request_stop)
    def check():
        if interrupted:raise InterruptedError('Media preparation interrupted')
        if time.time()>=stop_at:raise TimeoutError('Media preparation cutoff')
        if os.getppid()!=owner['pid'] or not supervision.alive(owner):raise InterruptedError('Media controller ended')
    check();p=plan_at(prepared,check)
    if digest(prepared/'plan.json')!=config['plan_sha256'] or digest(prepared/'activation-consumed.json')!=config['activation_sha256']:raise ValueError('Worker activation/plan binding differs')
    allowed={Path(name).resolve() for name in p['source_sha256']|p['input_sha256']};allowed.update(Path(t['path']) for t in p['tools'].values())
    def boundary(event,args):
        if event in ['socket.connect','socket.bind']:raise PermissionError('No network in media worker')
        if event=='subprocess.Popen' and args[0] not in [t['path'] for t in p['tools'].values()]:raise PermissionError('Only frozen media tools allowed')
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0]))
            if 'Confidential' in path.parts:raise PermissionError('Confidential forbidden')
            path=path.resolve()
            if 'Confidential' in path.parts or path.is_relative_to(ROOT) and not path.is_relative_to(prepared) and path not in allowed:raise PermissionError('Media worker read outside exact frozen inputs')
    sys.addaudithook(boundary);(prepared/'derivatives').mkdir();(stage/'tools').mkdir();rows=[];classified=[];dispositions=runtime.read_json(prepared/'dispositions.json');active=None
    def status(index,value,phase):
        item=dispositions[index]
        if value=='planned':item.update(status='not_attempted',phase='render',classification_status='complete')
        else:item.update(status=value,phase=phase,**{phase+'_status':value})
        supervision.save(prepared/'dispositions.json',dispositions)
    runtime.write_new(stage/'worker-started.json',dict(owner=owner,worker=supervision.identity(psutil.Process())))
    try:
        # Freeze every exact metadata decision before the first encoder launch.
        for index,row in enumerate(p['rows']):
            active=index;status(index,'started','classification');check();metadata=probe(row['media_path'],p['tools'],check)
            classified.append(transformed_row(row,metadata,index,prepared));status(index,'planned','render')
        transform=dict(scope='studio-media-transform-plan-v1',plan_sha256=digest(prepared/'plan.json'),rows=classified,class_counts=dict(Counter(r['transform'] for r in classified)))
        runtime.write_new(prepared/'transform-plan.json',transform);runtime.write_new(prepared/'transform-plan-freeze.json',dict(sha256=digest(prepared/'transform-plan.json')))
        for index,row in enumerate(classified):
            active=index;status(index,'started','render');check()
            if digest(row['media_path'],check)!=row['media_sha256']:raise ValueError('Original media changed after transform lock')
            target=Path(row['derivative_path']);command=None
            if row['transform']!='identity':
                d=Fraction(str(row['duration']));frames=int(30*d)
                filters=f'fps=30:start_time=0,tpad=stop_mode=clone:stop_duration={float(d):.9f},trim=end_frame={frames},setpts=PTS-STARTPTS'
                command=[p['tools']['ffmpeg']['path'],'-v','error','-nostdin','-threads','1','-filter_threads','1','-filter_complex_threads','1','-protocol_whitelist','file,pipe','-i',row['media_path'],'-map','0:v:0','-vf',filters,'-frames:v',str(frames),'-an','-c:v','libx264','-preset','medium','-crf','18','-pix_fmt','yuv420p','-threads','1','-movflags','+faststart','-n',str(target)]
                run_tool(command,min(60,max(.01,stop_at-time.time())),check,stage/'tools'/f'{index:04}-render.json')
                post=probe(target,p['tools'],check);s=verify_output(post,row);timing=presentation(target,p['tools'],s,row['duration'],check)
            else:post=row['pre_metadata'];s=row['pre_summary'];timing=None
            result={k:row[k] for k in ROW_FIELDS-{'media_path','media_sha256','media_bytes'}}
            result.update(original_media_path=row['media_path'],original_media_sha256=row['media_sha256'],original_media_bytes=row['media_bytes'],media_path=str(target),media_sha256=digest(target,check),media_bytes=target.stat().st_size,transform=row['transform'],synthetic_tail=row['synthetic_tail'],source_overhang=row['source_overhang'],pre_metadata=row['pre_metadata'],pre_summary=row['pre_summary'],post_metadata=post,post_summary=s,post_presentation=timing,ffmpeg_command=command)
            rows.append(result);status(index,'complete','render')
        active=None;bindings(p['input_sha256'],check);runtime.write_new(stage/'result.json',dict(status='complete',rows=rows,transform_plan_sha256=digest(prepared/'transform-plan.json'),model_calls=0))
    except BaseException as error:
        if active is not None:
            status(active,'interrupted' if isinstance(error,(InterruptedError,KeyboardInterrupt)) else 'failed',dispositions[active]['phase'])
        runtime.write_new(stage/'failure.json',dict(type=type(error).__name__,reason=str(error),active_index=active))
        raise


def closed(prepared,p,current_controller=False):
    state=runtime.read_json(prepared/'ledger/state.json');ledger=runtime.read_json(prepared/'ledger/plan.json');control=runtime.read_json(prepared/'stage/control.json')
    if state['status']!='idle' or state['active_stage'] is not None or state['plan_sha256']!=digest(prepared/'ledger/plan.json') or ledger['research_memo_sha256']!=p['source_sha256'][str(PROTOCOL)] or any(ledger[k]!=v for k,v in dict(session_max_seconds=1800,aggregate_heavy_process_wall_seconds=1800,sampled_process_tree_memory_bytes=3000000000,cpu_threads=2).items()) or not 420<=state['heavy_process_wall_seconds_used']<=1800 or abs(sum(r['wall_seconds'] for r in state['stage_receipts'])-state['heavy_process_wall_seconds_used'])>1e-6:raise ValueError('Canonical resource ledger is not closed/consistent')
    if control['status']!='complete' or not control['cleanup']['clean'] or control['cleanup']['forced'] or control['cleanup']['remaining_pids'] or control['peak_tree_rss_bytes']>3000000000 or control not in state['stage_receipts']:raise ValueError('Canonical worker did not close cleanly')
    dispositions=runtime.read_json(prepared/'dispositions.json')
    if len(dispositions)!=70 or [r['source_video_id'] for r in dispositions]!=[r['source_video_id'] for r in p['rows']] or any(r['status']!='complete' or r['classification_status']!='complete' or r['render_status']!='complete' or r['phase']!='render' for r in dispositions):raise ValueError('Canonical dispositions do not complete the fixed70-source plan')
    config=runtime.read_json(prepared/'stage/config.json');launch=runtime.read_json(prepared/'stage/launch.json')
    if digest(prepared/'stage/config.json')!=control['config_sha256'] or control['config_sha256']!=launch['config_sha256'] or config['plan_sha256']!=digest(prepared/'plan.json') or config['activation_sha256']!=digest(prepared/'activation-consumed.json') or config['source_sha256']!=p['source_sha256'] or config['prepared']!=str(prepared) or config['worker_script']!=str(Path(__file__).resolve()) or config['qa'] is not p['synthetic']:raise ValueError('Worker config/control/launch provenance differs')
    activation=runtime.read_json(prepared/'activation-consumed.json')
    if activation['plan_sha256']!=digest(prepared/'plan.json') or activation['owner']['pid']!=launch['supervisor_pid'] or abs(activation['owner']['created']-launch['supervisor_create_time'])>=.01 or control['limits']['window_seconds']>1380 or control['limits']['cpu_threads']!=2 or control['limits']['memory_bytes']!=3000000000:raise ValueError('Canonical ownership/resource bound differs')
    ids=runtime.read_json(prepared/'stage/owned-processes.json');ids.append(dict(pid=launch['supervisor_pid'],created=launch['supervisor_create_time']))
    if any(supervision.alive(item) for item in ids if not(current_controller and item['pid']==os.getpid())):raise ValueError('Canonical owned process still alive')
    return dict(status='verified',owned_processes_ended=sum(not supervision.alive(i) for i in ids),charged_seconds=state['heavy_process_wall_seconds_used'],peak_tree_rss_bytes=control['peak_tree_rss_bytes'])


def execute(prepared,instruction,hard_stop_at,fixture_seconds=None):
    import psutil
    prepared=runtime.permitted(prepared);p=plan_at(prepared);now=datetime.now(timezone.utc);cutoff=datetime.fromisoformat(hard_stop_at)
    if (prepared/'activation-consumed.json').exists():raise ValueError('Consumed media activation; no retry/reset')
    if not instruction.strip() or cutoff.tzinfo is None or not now+timedelta(seconds=3)<cutoff<=now+timedelta(minutes=30):raise ValueError('Fresh instruction and bounded30minute cutoff required')
    if fixture_seconds is not None and (not p['synthetic'] or not .1<=fixture_seconds<=1380):raise ValueError('Reduced timeout fixture is synthetic-only')
    supervision.child_identities(supervision.identity(psutil.Process()))
    if shutil.disk_usage(prepared).free<5_000_000_000:raise ValueError('5GB disk reserve required')
    mutex=ROOT.parent/'outputs/phase2-pilots-20261015/compute.lock';mutex.parent.mkdir(parents=True,exist_ok=True)
    os.environ.update(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2')
    with mutex.open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        runtime.write_new(prepared/'activation-consumed.json',dict(plan_sha256=digest(prepared/'plan.json'),instruction=instruction,created_at=now.isoformat(),hard_stop_at=cutoff.isoformat(),owner=supervision.identity(psutil.Process())))
        (prepared/'ledger').mkdir();runtime.write_new(prepared/'ledger/plan.json',dict(research_memo=str(PROTOCOL.relative_to(ROOT.parent)),research_memo_sha256=digest(PROTOCOL),session_max_seconds=1800,aggregate_heavy_process_wall_seconds=1800,sampled_process_tree_memory_bytes=3000000000,cpu_threads=2))
        supervision.save(prepared/'ledger/state.json',dict(status='idle',active_stage=None,plan_sha256=digest(prepared/'ledger/plan.json'),heavy_process_wall_seconds_used=420.,stage_receipts=[dict(kind='setup_QA',wall_seconds=300.),dict(kind='report_reserve',wall_seconds=120.)]))
        runtime.write_new(prepared/'dispositions.json',[dict(source_video_id=row['source_video_id'],status='not_attempted',phase='classification',classification_status='not_attempted',render_status='not_attempted') for row in p['rows']])
        seconds=min(1380,cutoff.timestamp()-time.time(),fixture_seconds if fixture_seconds is not None else 1380)
        recipe=dict(worker_script=str(Path(__file__).resolve()),qa=p['synthetic'],source_sha256=p['source_sha256'],prepared=str(prepared),plan_sha256=digest(prepared/'plan.json'),activation_sha256=digest(prepared/'activation-consumed.json'))
        control=supervision.run_stage(prepared/'stage',recipe,seconds,Path(sys.executable),ROOT.parent,prepared/'ledger',stop_check=lambda: 'hard_stop' if time.time()>=cutoff.timestamp() else None)
    dispositions=runtime.read_json(prepared/'dispositions.json')
    for item in dispositions:
        if item['status']=='started':item.update(status='interrupted',**{item['phase']+'_status':'interrupted'})
    supervision.save(prepared/'dispositions.json',dispositions)
    ending=dict(status='failed',dispositions_sha256=digest(prepared/'dispositions.json'),stage_result_sha256=digest(prepared/'stage/result.json') if (prepared/'stage/result.json').exists() else None,transform_plan_sha256=digest(prepared/'transform-plan.json') if (prepared/'transform-plan.json').exists() else None,plan_sha256=digest(prepared/'plan.json'),activation_sha256=digest(prepared/'activation-consumed.json'),control_sha256=digest(prepared/'stage/control.json'),ledger_state_sha256=digest(prepared/'ledger/state.json'),clean=bool(control['cleanup'] and control['cleanup']['clean']),unforced_cleanup=bool(control['cleanup'] and not control['cleanup']['forced']))
    if control['status']=='complete':
        proof=closed(prepared,p,True);candidate=runtime.read_json(prepared/'stage/result.json');transform=runtime.read_json(prepared/'transform-plan.json')
        ending['status']='complete';runtime.write_new(prepared/'ending.json',ending)
        manifest=dict(scope='studio-media-canonical-v1',status='complete',synthetic=p['synthetic'],rows=candidate['rows'],class_counts=transform['class_counts'],transform_plan_sha256=ending['transform_plan_sha256'],stage_result_sha256=ending['stage_result_sha256'],dispositions_sha256=ending['dispositions_sha256'],normalization_path=p['normalization_path'],normalization_sha256=p['normalization_sha256'],plan_sha256=digest(prepared/'plan.json'),source_sha256=p['source_sha256'],input_sha256=p['input_sha256'],tools=p['tools'],annotation_targets_read=False,quality_scoring=False,no_redraw=True,model_calls=0)
        runtime.write_new(prepared/'manifest.json',manifest);runtime.write_new(prepared/'manifest-freeze.json',dict(sha256=digest(prepared/'manifest.json')))
        return dict(status='complete',class_counts=transform['class_counts'],closure=proof)
    runtime.write_new(prepared/'ending.json',ending);return dict(status='failed',termination_reason=control['termination_reason'],clean=ending['clean'])


def verify(prepared):
    began=time.monotonic();deadline=began+115
    def check():
        if time.monotonic()>=deadline:raise TimeoutError('Canonical verification120second reserve (including cleanup) exhausted')
    prepared=runtime.permitted(prepared);p=plan_at(prepared,check);proof=closed(prepared,p);check();m=runtime.read_json(prepared/'manifest.json');ending=runtime.read_json(prepared/'ending.json')
    if runtime.read_json(prepared/'manifest-freeze.json')!={'sha256':digest(prepared/'manifest.json')}:raise ValueError('Canonical manifest freeze changed')
    if type(p['synthetic']) is not bool or m['synthetic'] is not p['synthetic'] or m['tools']!=p['tools'] or type(m['model_calls']) is not int or m['model_calls']!=0:raise ValueError('Canonical semantic claims differ from frozen plan/fixed contract')
    for key,expected in dict(annotation_targets_read=False,quality_scoring=False,no_redraw=True).items():
        if p[key] is not expected or m[key] is not expected:raise ValueError('Canonical target/quality/no-redraw claim differs from fixed contract')
    transform=runtime.read_json(prepared/'transform-plan.json')
    if runtime.read_json(prepared/'transform-plan-freeze.json')!={'sha256':digest(prepared/'transform-plan.json')} or transform['plan_sha256']!=digest(prepared/'plan.json') or len(transform['rows'])!=70 or transform['class_counts']!=dict(Counter(r['transform'] for r in transform['rows'])):raise ValueError('Transform plan freeze/coverage differs')
    for index,(row,original) in enumerate(zip(transform['rows'],p['rows'],strict=True)):
        if row!=transformed_row(original,row['pre_metadata'],index,prepared):raise ValueError('Locked transformation differs from exact eligibility')
    if m['scope']!='studio-media-canonical-v1' or m['status']!='complete' or len(m['rows'])!=70 or m['source_sha256']!=p['source_sha256'] or m['input_sha256']!=p['input_sha256'] or m['plan_sha256']!=digest(prepared/'plan.json') or m['normalization_path']!=p['normalization_path'] or m['normalization_sha256']!=p['normalization_sha256'] or m['class_counts']!=transform['class_counts'] or m['transform_plan_sha256']!=digest(prepared/'transform-plan.json') or m['stage_result_sha256']!=digest(prepared/'stage/result.json') or m['dispositions_sha256']!=digest(prepared/'dispositions.json') or ending!=dict(status='complete',dispositions_sha256=digest(prepared/'dispositions.json'),stage_result_sha256=digest(prepared/'stage/result.json'),transform_plan_sha256=digest(prepared/'transform-plan.json'),plan_sha256=digest(prepared/'plan.json'),activation_sha256=digest(prepared/'activation-consumed.json'),control_sha256=digest(prepared/'stage/control.json'),ledger_state_sha256=digest(prepared/'ledger/state.json'),clean=True,unforced_cleanup=True):raise ValueError('Canonical ending/manifest provenance differs')
    candidate=runtime.read_json(prepared/'stage/result.json')
    if m['rows']!=candidate['rows'] or candidate['transform_plan_sha256']!=digest(prepared/'transform-plan.json') or candidate['status']!='complete' or candidate['model_calls']!=0:raise ValueError('Worker derivative rows differ')
    for row,original in zip(m['rows'],transform['rows'],strict=True):
        if any(row[k]!=original[k] for k in ROW_FIELDS-{'media_path','media_sha256','media_bytes'}) or row['original_media_path']!=original['media_path'] or row['original_media_sha256']!=original['media_sha256'] or row['original_media_bytes']!=original['media_bytes'] or row['media_path']!=original['derivative_path'] or any(row[k]!=original[k] for k in ['transform','synthetic_tail','source_overhang','pre_metadata','pre_summary']):raise ValueError('Canonical identity/derivative provenance differs')
        path=runtime.permitted(row['media_path'])
        check()
        if digest(path,check)!=row['media_sha256'] or path.stat().st_size!=row['media_bytes']:raise ValueError('Canonical media hash/bytes changed')
        post=probe(path,p['tools'],check)
        if post!=row['post_metadata'] or (verify_output(post,original) if row['transform']!='identity' else summary(post))!=row['post_summary']:raise ValueError('Canonical post metadata differs')
        if (presentation(path,p['tools'],row['post_summary'],row['duration'],check) if row['transform']!='identity' else None)!=row['post_presentation']:raise ValueError('Canonical presentation proof differs')
    check();return proof|dict(verification_seconds=time.monotonic()-began,verification_seconds_cap=120,sources=70,class_counts=transform['class_counts'],model_calls=0,quality_scoring=False)


def main():
    if '--worker' in sys.argv:
        p=argparse.ArgumentParser();p.add_argument('--worker',action='store_true');p.add_argument('--output',type=Path,required=True);p.add_argument('--stop-at',type=float,required=True);a=p.parse_args();worker(a.output,a.stop_at);return
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    q=sub.add_parser('prepare');q.add_argument('--normalized',type=Path,required=True);q.add_argument('--output',type=Path,required=True);q.add_argument('--synthetic',action='store_true');q.add_argument('--readiness',type=Path)
    q=sub.add_parser('execute');q.add_argument('--prepared',type=Path,required=True);q.add_argument('--instruction',required=True);q.add_argument('--hard-stop-at',required=True);q.add_argument('--fixture-seconds',type=float)
    q=sub.add_parser('verify');q.add_argument('--prepared',type=Path,required=True);a=p.parse_args()
    result=prepare(a.normalized,a.output,a.synthetic,a.readiness) if a.command=='prepare' else execute(a.prepared,a.instruction,a.hard_stop_at,a.fixture_seconds) if a.command=='execute' else verify(a.prepared)
    print(json.dumps(result,indent=2,allow_nan=False))
    if result['status']=='failed':raise SystemExit(1)


if __name__=='__main__':main()
