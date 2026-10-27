"""One source-group nested study; real execution requires scientific activation."""
import argparse
import json
import os
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))


def fixture(args):
    os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2')
    import numpy as np
    from clarify_video.reranker_data import source_order
    from clarify_video.reranker_nested import run
    data=json.loads(args.input.read_text());assert data['synthetic'] is True
    groups=data['groups'];assert all(g['source'].startswith('synthetic-') for g in groups)
    ids=[g['source'] for g in groups];assert len(set(ids))==len(ids)
    for g in groups:
        for name in ['geometry','semantic','cosine','targets']:g[name]=np.asarray(g[name],dtype=np.float64)
    outer={s:i%4 for i,s in enumerate(source_order(ids,'outer'))}
    inner={str(f):{s:i%3 for i,s in enumerate(source_order([s for s in ids if outer[s]!=f],f'inner|{f}'))} for f in range(4)}
    args.output.mkdir(parents=True,exist_ok=False)
    run(groups,outer,inner,args.output,lambda:None,dict(mode='synthetic-fixture'))


def worker(output,stop_at):
    import signal,time
    from datetime import datetime
    from clarify_video.reranker_data import sha
    config=json.loads((output/'config.json').read_text());prepared=Path(config['prepared'])
    if sha(prepared/'manifest.json')!=config['manifest_sha256'] or sha(prepared/'activation-consumed.json')!=config['activation_sha256']:
        raise ValueError('Scientific worker authorization binding changed')
    manifest=json.loads((prepared/'manifest.json').read_text());consumed=json.loads((prepared/'activation-consumed.json').read_text())
    if consumed['authorized'] is not True or consumed['scope']!='video-reranker-nested-scientific':raise ValueError('Scientific activation required')
    for _ in range(20):
        if (output/'launch.json').exists():break
        time.sleep(.05)
    launch=json.loads((output/'launch.json').read_text())
    if launch['worker_pid']!=os.getpid() or launch['supervisor_pid']!=os.getppid():raise ValueError('Scientific worker is not owned by supervisor')
    for path,expected in {**manifest['source_sha256'],**manifest['input_sha256']}.items():
        if sha(path)!=expected:raise ValueError('Scientific frozen binding changed: '+path)
    original=json.loads(Path(manifest['pilot_manifest']).read_text())
    allowed_cache={Path(p).resolve() for p in original['cache_sha256']}|{Path(original['clip_checkpoint']).resolve()}
    allowed_reports={Path(p).resolve() for p in manifest['input_sha256']}
    pilot_manifest=Path(manifest['pilot_manifest']).resolve()
    def audit(event,args):
        if event in ('socket.connect','socket.bind'):raise PermissionError('No network in nested cached study')
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if path.is_relative_to(ROOT/'.cache') and path not in allowed_cache:raise PermissionError('Cache outside frozen399 sources')
            if path.is_relative_to(ROOT/'reports') and path not in allowed_reports:raise PermissionError('Historical final/study outcomes are closed')
            if path.is_relative_to(ROOT/'data'):raise PermissionError('Raw/final/participant data are closed')
            if path.is_relative_to(ROOT/'outputs') and not path.is_relative_to(prepared) and path!=pilot_manifest:raise PermissionError('Historical outputs are closed')
    sys.addaudithook(audit)
    os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2',CUDA_VISIBLE_DEVICES='-1')
    stopped=False
    def stop(*unused):
        nonlocal stopped
        stopped=True
    for signum in [signal.SIGTERM,signal.SIGINT]:signal.signal(signum,stop)
    absolute=datetime.fromisoformat(manifest['hard_stop_at']).timestamp()-45
    def check_stop():
        if stopped or time.time()>=min(stop_at,absolute):raise InterruptedError('signal_or_original_window')
    from clarify_video.reranker_nested import run,save
    try:
        check_stop()
        import numpy as np
        import torch
        import importlib.metadata as metadata
        torch.set_num_threads(2);torch.set_num_interop_threads(2)
        save(output/'runtime.json',dict(numpy=metadata.version('numpy'),torch=metadata.version('torch'),cpu_threads=2))
        checkpoint=Path(original['clip_checkpoint'])
        if sha(checkpoint)!=original['clip_checkpoint_expected_sha256']:raise ValueError('Pinned CLIP checkpoint mismatch')
        archive=torch.jit.load(str(checkpoint),map_location='cpu')
        projection=archive.text_projection.detach().float().cpu().numpy().copy();del archive
        if projection.shape!=(512,512) or not np.isfinite(projection).all():raise ValueError('Invalid text projection')
        from clarify_video.reranker import candidate_features,candidate_targets
        raw={}
        for path in manifest['input_sha256']:
            for row in json.loads(Path(path).read_text())['rows']:
                source=row['source_video_id']
                if source in raw:raise ValueError('Duplicate input source')
                raw[source]=row
        if len(raw)!=399 or set(raw)!={r['source_video_id'] for r in original['rows']}:raise ValueError('Scientific sources differ')
        groups=[];identities=[]
        for row in original['rows']:
            check_stop();source=row['source_video_id'];actual=raw[source]
            for key in ['qid','vid','query','duration','video_sha256','checkpoint_sha256','candidates']:
                if row[key]!=actual[key]:raise ValueError('Changed frozen source identity: '+key)
            path=Path(row['cache_path'])
            if sha(path)!=original['cache_sha256'][str(path)]:raise ValueError('Frozen cache hash mismatch')
            with np.load(path,allow_pickle=False) as cache:video,text=cache['video'].copy(),cache['text'].copy()
            if video.ndim!=2 or text.ndim!=2 or video.shape[1]!=512 or text.shape[1]!=512 or not 0<len(video)<=75 or not 0<len(text)<=77 or not np.isfinite(text).all():raise ValueError('Invalid production cached feature dimensions')
            features=candidate_features(row['candidates'],row['duration'],video,text,projection)
            targets=candidate_targets(row['candidates'],actual['references'])
            groups.append(dict(source=source,candidates=row['candidates'],**features,targets=targets))
            identities.append(dict(source=source,qid=row['qid'],vid=row['vid'],video_sha256=row['video_sha256'],cache_sha256=original['cache_sha256'][str(path)],references=actual['references']))
            save(output/'feature-progress.json',dict(completed=len(groups),planned=399))
        np.savez_compressed(output/'development-features.npz',geometry=np.stack([g['geometry'] for g in groups]),semantic=np.stack([g['semantic'] for g in groups]),cosine=np.stack([g['cosine'] for g in groups]),targets=np.stack([g['targets'] for g in groups]))
        save(output/'development-identities.json',identities)
        run(groups,original['outer_folds'],original['inner_folds'],output,check_stop,dict(manifest_sha256=config['manifest_sha256'],input_sha256=manifest['input_sha256'],frozen_source_sha256=manifest['source_sha256'],mode='exploratory_development'))
    except InterruptedError as error:
        save(output/'result.json',dict(status='partial',reason=str(error),automatic_resume=False,official_finals_scored=False))
    except Exception as error:
        save(output/'result.json',dict(status='failed',error_type=type(error).__name__,reason=str(error),automatic_retry=False,official_finals_scored=False))
        raise


def main():
    if len(sys.argv)>1 and sys.argv[1]=='--worker':
        parser=argparse.ArgumentParser();parser.add_argument('--worker',action='store_true');parser.add_argument('--output',type=Path,required=True);parser.add_argument('--stop-at',type=float,required=True)
        args=parser.parse_args();worker(args.output,args.stop_at);return
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    qa=sub.add_parser('fixture');qa.add_argument('--input',type=Path,required=True);qa.add_argument('--output',type=Path,required=True)
    real=sub.add_parser('run');real.add_argument('--prepared',type=Path,required=True);real.add_argument('--activation',type=Path)
    check=sub.add_parser('check-activation');check.add_argument('--prepared',type=Path,required=True);check.add_argument('--activation',type=Path,required=True)
    prep=sub.add_parser('prepare');prep.add_argument('--output',type=Path,required=True);prep.add_argument('--pilot',type=Path,required=True);prep.add_argument('--deadline',required=True)
    args=parser.parse_args()
    if args.command=='fixture':fixture(args)
    elif args.command=='prepare':
        from clarify_video.reranker_nested_control import prepare
        manifest=prepare(ROOT,args.pilot.resolve(),args.deadline)
        args.output.mkdir(parents=True,exist_ok=False)
        with (args.output/'manifest.json').open('x') as out:json.dump(manifest,out,indent=2);out.write('\n')
    else:
        from clarify_video.reranker_nested_control import validate
        validate(ROOT,args.prepared,args.activation)
        if args.command=='check-activation':print('Scientific activation verified; no worker started')
        else:
            command=[str(ROOT.parent/'time-series-benchmark/.venv/bin/python'),'-B',str(ROOT/'scripts/supervise_reranker_nested.py'),'--prepared',str(args.prepared),'--activation',str(args.activation)]
            os.execv(command[0],command)

if __name__=='__main__':main()
