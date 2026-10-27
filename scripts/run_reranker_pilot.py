"""Prepare metadata without activating compute; pilot is explicitly gated."""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))


def write_new(path, value):
    with Path(path).open('x') as out:
        json.dump(value, out, indent=2, allow_nan=False)
        out.write('\n')


def fixture(args):
    os.environ.update(OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2', VECLIB_MAXIMUM_THREADS='2')
    import numpy as np
    from clarify_video.reranker import candidate_features, candidate_targets, fit_ridge, predict, pool_window, rerank, offered_choices
    data = json.loads(args.input.read_text())
    assert data['synthetic'] is True
    train_ids = {r['source'] for r in data['train']}
    assert not train_ids & {r['source'] for r in data['heldout']}, 'Source overlap'
    assert all(r['source'].startswith('synthetic-') for r in data['train']+data['heldout'])
    groups = [dict(source=r['source'], **candidate_features(r['candidates'], r['duration'], r['video'], r['text'], data['projection']), targets=candidate_targets(r['candidates'], r['references'])) for r in data['train']]
    model = fit_ridge(groups, .001, 'semantic')
    args.output.mkdir(parents=True, exist_ok=False)
    write_new(args.output/'model.json', model)
    loaded = json.loads((args.output/'model.json').read_text())
    first, nms = [], []
    for row in data['heldout']:
        x = candidate_features(row['candidates'], row['duration'], row['video'], row['text'], data['projection'])['semantic']
        score = predict(model, x)
        np.testing.assert_array_equal(score, predict(loaded, x))
        ranked = rerank(row['candidates'], score)
        assert sorted((c['start'], c['end']) for c in ranked) == sorted((c['start'], c['end']) for c in row['candidates'])
        first.append(ranked[0]['rank'])
        nms.append([c['rank'] for c in offered_choices(row['candidates'], score)])
    dims = {family:groups[0][family].shape[1] for family in ('geometry', 'semantic')}
    from clarify_video.clip_fallback import project_query
    probe=project_query([[0.,10.],[1.,0.]],[[0.,1.],[1.,0.]])
    ties=[c['rank'] for c in rerank(data['heldout'][0]['candidates'],np.zeros(len(data['heldout'][0]['candidates'])))]
    write_new(args.output/'result.json', dict(status='synthetic_pass', eot_projection_probe=probe.tolist(), tie_original_ranks=ties, first_original_ranks=first, nms_original_ranks=nms, reload_exact=True, source_weight_totals=model['source_weight_totals'], feature_dimensions=dims, fractional_pool=pool_window([[1.,0.],[1.,0.],[0.,1.],[0.,1.]],1.,3.,4.).tolist()))


def timing_fixture(args):
    os.environ.update(OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2', VECLIB_MAXIMUM_THREADS='2')
    import numpy as np
    from clarify_video.reranker_timing import measure
    data=json.loads(args.input.read_text())
    assert data['synthetic'] is True
    rows=[dict(r,source_video_id=r['source']) for r in data['train']]
    assert all(r['source_video_id'].startswith('synthetic-') for r in rows)
    args.output.mkdir(parents=True,exist_ok=False)
    measure(rows,lambda:np.asarray(data['projection']),lambda r:(np.asarray(r['video']),np.asarray(r['text'])),args.output,lambda:None,synthetic=True)


def prepare(args):
    from clarify_video.reranker_data import freeze
    if args.output.exists():
        raise ValueError('Preparation evidence already exists')
    manifest = freeze(ROOT)
    args.output.mkdir(parents=True, exist_ok=False)
    write_new(args.output/'manifest.json', manifest)
    write_new(args.output/'activation-template.json', dict(authorized=False, scope='video-reranker-feasibility-only', seconds_cap=1800, cpu_threads=2, sampled_memory_bytes=3000000000, ledger=str(args.output.resolve()/'ledger'), manifest_sha256=None, authorized_at=None, expires_at=None, user_instruction='Fill only after the user says the laptop is free.'))
    print(json.dumps(dict(status=manifest['status'],source_count=manifest['source_count'],timing_sources=len(manifest['timing_sources']),activation_created=False)))


def pilot(args):
    from clarify_video.reranker_data import validate_activation
    validate_activation(args.prepared,args.activation,ROOT)
    if args.command=='check-activation':
        print(json.dumps(dict(status='activation_validated_only',worker_started=False)))
        return
    supervisor=ROOT.parent/'time-series-benchmark/.venv/bin/python'
    command=[str(supervisor),'-B',str(ROOT/'scripts/supervise_reranker_pilot.py'),'--prepared',str(args.prepared),'--activation',str(args.activation)]
    os.execv(command[0],command)


def worker(output, stop_at):
    import signal
    import time
    from clarify_video.reranker_data import sha
    from clarify_video.reranker_timing import measure, save
    config=json.loads((output/'config.json').read_text())
    prepared=Path(config['prepared'])
    # A worker is reachable only through the consumed, hash-bound owned supervisor.
    if sha(prepared/'manifest.json')!=config['manifest_sha256'] or sha(prepared/'activation-consumed.json')!=config['activation_sha256']:
        raise ValueError('Worker authorization binding changed')
    consumed=json.loads((prepared/'activation-consumed.json').read_text())
    if consumed['authorized'] is not True or consumed['scope']!='video-reranker-feasibility-only':
        raise ValueError('Worker lacks feasibility activation')
    for _ in range(20):
        if (output/'launch.json').exists():break
        time.sleep(.05)
    launch=json.loads((output/'launch.json').read_text())
    if launch['worker_pid']!=os.getpid() or launch['supervisor_pid']!=os.getppid():
        raise ValueError('Worker is not the supervisor-owned child')
    manifest=json.loads((prepared/'manifest.json').read_text())
    for path,expected in config['source_sha256'].items():
        if sha(path)!=expected:raise ValueError('Frozen implementation changed')
    byid={r['source_video_id']:r for r in manifest['rows']}
    rows=[byid[source] for source in manifest['timing_sources']]
    allowed={Path(r['cache_path']).resolve() for r in rows}|{Path(manifest['clip_checkpoint']).resolve()}
    def audit(event,args):
        if event in ('socket.connect','socket.bind'):
            raise PermissionError('No network in the cache-only pilot')
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if path.is_relative_to(ROOT/'.cache') and path not in allowed:
                raise PermissionError('Cache outside fixed timing subset')
            if path.is_relative_to(ROOT/'data') or path.is_relative_to(ROOT/'reports'):
                raise PermissionError('No annotations, historical outcomes or study records in timing')
            if path.is_relative_to(ROOT/'outputs') and not path.is_relative_to(prepared):
                raise PermissionError('Historical output access is closed')
    sys.addaudithook(audit)
    os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2',CUDA_VISIBLE_DEVICES='-1')
    stopped=False
    def signal_stop(*unused):
        nonlocal stopped
        stopped=True
    for signum in (signal.SIGTERM,signal.SIGINT):signal.signal(signum,signal_stop)
    def check_stop():
        if stopped or time.time()>=stop_at:
            raise InterruptedError('signal' if stopped else 'session_window')
    def projection_loader():
        import torch
        torch.set_num_threads(2)
        torch.set_num_interop_threads(2)
        path=Path(manifest['clip_checkpoint'])
        if sha(path)!=manifest['clip_checkpoint_expected_sha256']:
            raise ValueError('Pinned CLIP checkpoint hash mismatch')
        archive=torch.jit.load(str(path),map_location='cpu')
        projection=archive.text_projection.detach().float().cpu().numpy().copy()
        del archive
        return projection
    def feature_loader(row):
        import numpy as np
        path=Path(row['cache_path'])
        if sha(path)!=manifest['cache_sha256'][str(path)]:
            raise ValueError('Frozen feature cache changed')
        with np.load(path,allow_pickle=False) as cache:
            return cache['video'].copy(),cache['text'].copy()
    try:
        measure(rows,projection_loader,feature_loader,output,check_stop)
    except InterruptedError as error:
        save(output/'result.json',dict(status='partial',reason=str(error),scientific_run_authorized=False,automatic_resume=False))
    except Exception as error:
        save(output/'result.json',dict(status='failed',error_type=type(error).__name__,reason=str(error),scientific_run_authorized=False,automatic_retry=False))
        raise


def main():
    if len(sys.argv)>1 and sys.argv[1]=='--worker':
        worker_parser=argparse.ArgumentParser();worker_parser.add_argument('--worker',action='store_true');worker_parser.add_argument('--output',type=Path,required=True);worker_parser.add_argument('--stop-at',type=float,required=True)
        args=worker_parser.parse_args();worker(args.output,args.stop_at);return
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    qa=sub.add_parser('fixture');qa.add_argument('--input',type=Path,required=True);qa.add_argument('--output',type=Path,required=True)
    real=sub.add_parser('pilot');real.add_argument('--prepared',type=Path,required=True);real.add_argument('--activation',type=Path)
    timing=sub.add_parser('timing-fixture');timing.add_argument('--input',type=Path,required=True);timing.add_argument('--output',type=Path,required=True)
    prep=sub.add_parser('prepare');prep.add_argument('--output',type=Path,required=True)
    check=sub.add_parser('check-activation');check.add_argument('--prepared',type=Path,required=True);check.add_argument('--activation',type=Path,required=True)
    args=parser.parse_args()
    if args.command=='fixture':fixture(args)
    elif args.command=='timing-fixture':timing_fixture(args)
    elif args.command=='prepare':prepare(args)
    else:pilot(args)


if __name__=='__main__':
    main()
