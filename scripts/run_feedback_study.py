"""Frozen cached feedback study; real fitting requires a separate activation."""
import argparse
import json
import os
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'vendor/moment_detr')]


def fixture(args):
    import torch
    from run_feedback_pilot import tiny_base
    from clarify_video.feedback_study import run
    args.output.mkdir(parents=True,exist_ok=False)
    def audit(event,values):
        if event=='open' and isinstance(values[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(values[0])).resolve()
            if any(path.is_relative_to(ROOT/name) for name in ['.cache','data','outputs','reports']):raise PermissionError('Synthetic fixture cannot access project evidence')
    sys.addaudithook(audit)
    torch.set_num_threads(2);torch.manual_seed(540);base=tiny_base();rows=[];inputs={}
    for i in range(24):
        source=f'synthetic-{i:02}';refs=[[.5,2.]] if i%2==0 else [[9.5,11.]]
        if args.flip_dev and i>=12:refs=[[4.,8.]]
        candidates=[dict(start=4.,end=8.,score=.9-j*.05,rank=j+1) for j in range(10)]
        candidates[4].update(start=0.,end=3.);candidates[9].update(start=9.,end=12.)
        rows.append(dict(source_video_id=source,split='train' if i<12 else 'dev',references=refs,duration=12.,candidates=candidates))
        inputs[source]=dict(src_vid=torch.randn(1,6,6),src_vid_mask=torch.ones(1,6),src_txt=torch.randn(1,3,4),src_txt_mask=torch.ones(1,3))
    run(rows,base,inputs,args.output,lambda:None,epochs=2,seeds=(541,),tiny=True)



def worker(output,stop_at):
    import signal,time
    from datetime import datetime
    from clarify_video.reranker_data import sha
    from clarify_video.feedback_study import run,save,proposals
    config=json.loads((output/'config.json').read_text());prepared=Path(config['prepared'])
    if sha(prepared/'manifest.json')!=config['manifest_sha256'] or sha(prepared/'activation-consumed.json')!=config['activation_sha256']:raise ValueError('Scientific authorization binding changed')
    m=json.loads((prepared/'manifest.json').read_text());request=json.loads((prepared/'activation-consumed.json').read_text())
    if request['authorized'] is not True or request['scope']!='video-feedback-cached-scientific':raise ValueError('Wrong scientific activation')
    for _ in range(20):
        if (output/'launch.json').exists():break
        time.sleep(.05)
    launch=json.loads((output/'launch.json').read_text())
    if launch['worker_pid']!=os.getpid() or launch['supervisor_pid']!=os.getppid():raise ValueError('Scientific worker is not supervisor-owned')
    for path,h in {**m['source_sha256'],**m['input_sha256']}.items():
        if sha(path)!=h:raise ValueError('Scientific binding changed: '+path)
    allowed={Path(r['cache_path']).resolve() for r in m['rows']}|{Path(m['baseline_checkpoint']).resolve()};allowed_inputs={Path(path).resolve() for path in m['input_sha256']}
    def audit(event,values):
        if event in ('socket.connect','socket.bind'):raise PermissionError('No network in cached feedback study')
        if event=='open' and isinstance(values[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(values[0])).resolve()
            if path.is_relative_to(ROOT/'.cache') and path not in allowed:raise PermissionError('Cache outside frozen development sources')
            if path.is_relative_to(ROOT/'data'):raise PermissionError('No raw/final/participant data')
            if path.is_relative_to(ROOT/'reports') and path not in allowed_inputs:raise PermissionError('Historical outcomes are closed')
            if path.is_relative_to(ROOT/'outputs') and not path.is_relative_to(prepared) and path not in allowed_inputs:raise PermissionError('Historical output outside binding')
            checkpoint_root=ROOT/'vendor/moment_detr/run_on_video/moment_detr_ckpt'
            if path.is_relative_to(checkpoint_root) and path not in allowed:raise PermissionError('Checkpoint outside baseline')
    sys.addaudithook(audit);stopped=False
    def stop(*unused):
        nonlocal stopped
        stopped=True
    for signum in [signal.SIGTERM,signal.SIGINT]:signal.signal(signum,stop)
    deadline=datetime.fromisoformat(m['hard_stop_at']).timestamp()-45
    def check_stop():
        if stopped or time.time()>=min(stop_at,deadline):raise InterruptedError('signal_or_authorized_window')
    try:
        import torch
        import numpy as np
        import importlib.metadata as metadata
        torch.set_num_threads(2);torch.set_num_interop_threads(2)
        save(output/'runtime.json',dict(torch=metadata.version('torch'),numpy=metadata.version('numpy'),cpu_threads=2))
        checkpoint=Path(m['baseline_checkpoint'])
        if sha(checkpoint)!=m['baseline_checkpoint_expected_sha256']:raise ValueError('Pinned original checkpoint changed')
        with torch.serialization.safe_globals([argparse.Namespace]):payload=torch.load(checkpoint,map_location='cpu',weights_only=True)
        from moment_detr.model import build_model
        options=payload['opt'];options.device='cpu';base,_=build_model(options);base.load_state_dict(payload['model']);base.eval();del payload
        if base.num_queries!=10 or base.input_vid_proj[0].LayerNorm.normalized_shape!=(514,) or base.input_txt_proj[0].LayerNorm.normalized_shape!=(512,):raise ValueError('Unexpected production architecture')
        raw={}
        for path in m['reference_files']:
            for row in json.loads(Path(path).read_text())['rows']:
                source=row['source_video_id']
                if source in raw:raise ValueError('Duplicate development source')
                raw[source]=row
        if len(raw)!=399 or set(raw)!={r['source_video_id'] for r in m['rows']}:raise ValueError('Scientific source membership changed')
        rows=[];inputs={};audit_rows=[]
        for row in m['rows']:
            check_stop();source=row['source_video_id'];actual=raw[source]
            for key in ['qid','vid','query','duration','video_sha256','checkpoint_sha256','candidates']:
                if actual[key]!=row[key]:raise ValueError('Frozen identity mismatch: '+key)
            path=Path(row['cache_path'])
            if sha(path)!=row['cache_sha256']:raise ValueError('Frozen cache changed')
            with np.load(path,allow_pickle=False) as cache:video,text=cache['video'].copy(),cache['text'].copy()
            if video.ndim!=2 or text.ndim!=2 or video.shape[1]!=512 or text.shape[1]!=512 or not 0<len(video)<=75 or not 0<len(text)<=77 or not np.isfinite(video).all() or not np.isfinite(text).all():raise ValueError('Invalid cached features')
            vf=torch.from_numpy(video).float();tf=torch.from_numpy(text).float();starts=torch.arange(len(vf))/len(vf)
            data=dict(src_vid=torch.cat([vf,torch.stack([starts,starts+1/len(vf)],-1)],-1).unsqueeze(0),src_vid_mask=torch.ones(1,len(vf)),src_txt=tf.unsqueeze(0),src_txt_mask=torch.ones(1,len(tf)))
            with torch.no_grad():regenerated=proposals(base(**data),len(vf),row['duration'],[])
            if len(regenerated)!=len(row['candidates']) or any(abs(a[key]-b[key])>1e-4 for a,b in zip(regenerated,row['candidates']) for key in ['start','end','score']):raise ValueError('Original prediction drift against frozen candidates')
            rows.append(dict(row,references=actual['references']));inputs[source]=data
            audit_rows.append(dict(source=source,split=row['split'],references=actual['references'],cache_sha256=row['cache_sha256'],original_regeneration_verified=True))
            save(output/'cache-progress.json',dict(completed=len(rows),planned=399))
        save(output/'source-audit.json',audit_rows)
        result=run(rows,base,inputs,output,check_stop,epochs=m['epochs'],seeds=m['seeds'])
        if result['updates_completed']>m['maximum_updates']:raise ValueError('Immutable update cap exceeded')
    except InterruptedError as error:save(output/'result.json',dict(status='partial',reason=str(error),automatic_resume=False))
    except Exception as error:
        save(output/'result.json',dict(status='failed',reason=str(error),error_type=type(error).__name__,automatic_retry=False));raise


def main():
    if len(sys.argv)>1 and sys.argv[1]=='--worker':
        parser=argparse.ArgumentParser();parser.add_argument('--worker',action='store_true');parser.add_argument('--output',type=Path,required=True);parser.add_argument('--stop-at',type=float,required=True)
        args=parser.parse_args();worker(args.output,args.stop_at);return
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('fixture');p.add_argument('--output',type=Path,required=True);p.add_argument('--flip-dev',action='store_true')
    for name in ['run','check-activation']:
        p=sub.add_parser(name);p.add_argument('--prepared',type=Path,required=True);p.add_argument('--activation',type=Path)
    p=sub.add_parser('prepare');p.add_argument('--pilot',type=Path,required=True);p.add_argument('--original-manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--hard-stop',required=True)
    args=parser.parse_args()
    if args.command=='fixture':fixture(args)
    elif args.command=='prepare':
        from clarify_video.feedback_study_control import prepare
        if args.output.exists():raise ValueError('Scientific preparation already exists')
        m=prepare(ROOT,args.pilot,args.original_manifest,args.hard_stop);args.output.mkdir(parents=True,exist_ok=False)
        with (args.output/'manifest.json').open('x') as out:json.dump(m,out,indent=2);out.write('\n')
    else:
        if args.activation is None:raise ValueError('Fresh scientific activation required')
        from clarify_video.feedback_study_control import validate
        validate(ROOT,args.prepared,args.activation)
        if args.command=='run':
            command=[str(ROOT.parent/'time-series-benchmark/.venv/bin/python'),'-B',str(ROOT/'scripts/supervise_feedback_study.py'),'--prepared',str(args.prepared),'--activation',str(args.activation)]
            os.execv(command[0],command)
        else:print('Scientific activation verified; no worker started')

if __name__=='__main__':main()
