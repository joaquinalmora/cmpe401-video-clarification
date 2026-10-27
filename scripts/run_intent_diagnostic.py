"""One fixed TRAIN-only learnability diagnosis; never selects on development outcomes."""
import argparse
from datetime import datetime, timezone
import fcntl
import importlib.metadata
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
COURSE = ROOT.parent
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
from preflight_intent_audit import digest, load_json, write_json

SCOPE = 'video-intent-train-capacity-diagnostic-v1'
PROTOCOL = 'docs/intent-train-diagnostic-20261023.md'
AUDIT = ROOT / 'outputs/intent-audit-terminal-20261023T205108480574Z'
PLAN = ROOT / 'outputs/intent-plan-20261020/manifest.json'
PLAN_SHA = '79a518711befe5d2c119b26e075eb422e0ce7959b6b68e392e3a85a558d781f1'
FIXED = dict(seconds_cap=600, setup_QA_debit_seconds=180, report_reserve_seconds=30,
             cpu_threads=2, sampled_memory_bytes=3000000000, min_free_disk_bytes=5000000000,
             epochs=200, seed=641, sources=4, primary_endpoint='train_fully_resolved_pairs')


def check_bindings(bindings):
    for path, expected in bindings.items():
        if digest(path) != expected:
            raise ValueError('Frozen diagnostic file changed: ' + path)


def dataset(prepared):
    from clarify_video.intent_diagnostic_analysis import validate_inputs
    inputs = load_json(prepared / 'method-inputs.json')
    labels = load_json(prepared / 'training-supervision.json')
    validate_inputs(inputs, labels)
    return inputs, labels


def input_paths(prepared, manifest):
    rows = manifest['cache_rows']
    sources = [row['source_video_id'] for row in rows]
    if len(sources) != 4 or len(set(sources)) != 4 or set(sources) != set(manifest['selected_sources']):
        raise ValueError('TRAIN worker input paths require exactly four unique selected sources')
    checkpoint = ROOT / 'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt'
    if manifest['baseline_checkpoint'] != str(checkpoint):
        raise ValueError('TRAIN worker input paths require the unchanged baseline')
    allowed = {checkpoint, prepared / 'method-inputs.json', prepared / 'training-supervision.json'}
    for row in rows:
        cache, prediction = Path(row['cache_path']), Path(row['prediction_path'])
        if (cache.parent != prediction.parent or cache.name != 'features.npz' or prediction.name != 'prediction.json'
                or cache.parent.parent != AUDIT / 'original' or not cache.parent.name.startswith('case-')
                or not cache.parent.name[5:].isdigit()):
            raise ValueError('TRAIN worker input paths must be individual selected audit cases')
        allowed.update([cache, prediction])
    if set(manifest['input_sha256']) != {str(path) for path in allowed}:
        raise ValueError('Unexpected TRAIN worker input paths; refuse before opening')
    return {path.resolve() for path in allowed}


def validate_manifest(prepared, manifest):
    if manifest['scope'] != SCOPE or manifest['project_root'] != str(ROOT):
        raise ValueError('Wrong diagnostic scope/root')
    if any(manifest[key] != value for key, value in FIXED.items()):
        raise ValueError('Fixed diagnostic recipe changed')
    input_paths(prepared, manifest)
    check_bindings({**manifest['source_sha256'], **manifest['input_sha256']})
    inputs, labels = dataset(prepared)
    if {item['source_video_id'] for item in inputs.values()} != set(manifest['selected_sources']):
        raise ValueError('Unexpected diagnostic source')
    if len(manifest['cache_rows']) != 4 or len(manifest['selected_sources']) != 4:
        raise ValueError('Four fixed TRAIN sources required')
    for row in manifest['cache_rows']:
        prediction = load_json(row['prediction_path'])
        if set(prediction) != {'source_video_id', 'vid', 'qid', 'candidates'}:
            raise ValueError('Privileged prediction input')
        if any(prediction[key] != row[key] for key in ['source_video_id', 'vid', 'qid']):
            raise ValueError('Prediction/source/clip/query identity differs')
        for item in inputs.values():
            if item['source_video_id'] == row['source_video_id']:
                if any(item[key] != row[key] for key in ['vid', 'qid', 'query', 'duration']):
                    raise ValueError('Method/cache identity differs')
                if item['candidates'] != prediction['candidates']:
                    raise ValueError('Frozen prediction differs')
                if Path(row['cache_path']).resolve() != Path(row['prediction_path']).resolve().parent / 'features.npz':
                    raise ValueError('Unexpected cache path')
    checkpoint = ROOT / 'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt'
    if manifest['baseline_checkpoint'] != str(checkpoint):
        raise ValueError('Only the unchanged original baseline is allowed')
    return inputs, labels


def prepare(output, hard_stop):
    from clarify_video.feedback_protocol import relation
    from clarify_video.intent_diagnostic_analysis import validate_inputs
    from prepare_intent_study import key
    if output.exists() or not output.is_relative_to(ROOT / 'outputs'):
        raise ValueError('Fresh implementation output required')
    cutoff = datetime.fromisoformat(hard_stop)
    if cutoff.tzinfo is None or cutoff <= datetime.now(timezone.utc):
        raise ValueError('Current timezone-aware cutoff required')
    if digest(PLAN) != PLAN_SHA:
        raise ValueError('Original400-source plan changed')
    plan, audit, ending = load_json(PLAN), load_json(AUDIT / 'manifest.json'), load_json(AUDIT / 'ending.json')
    if ending['status'] != 'complete' or not ending['confirmation_outcomes_closed']:
        raise ValueError('Completed closed-confirmation audit required')
    # Select by original order and already-frozen informative membership only.
    informative = {row['source_video_id'] for row in ending['dispositions']
                   if row['split'] == 'train' and row['reason'] == 'eligible_sources'}
    selected = [row for row in plan['rows'] if row['split'] == 'train' and row['source_video_id'] in informative][:4]
    if len(selected) != 4:
        raise ValueError('Four original informative TRAIN sources required; no replacement')
    original_path = AUDIT / 'original/result.json'
    check_bindings({str(original_path): ending['artifact_sha256'][str(original_path)]})
    # Parent-only provenance normalization: no metric computation or development selection.
    chosen_ids = {row['source_video_id'] for row in selected}
    originals = {row['source_video_id']: row for row in load_json(original_path)['rows']
                 if row['source_video_id'] in chosen_ids}
    inputs, labels, cache_rows, bindings = {}, {}, [], {}
    for row in selected:
        original = originals[row['source_video_id']]
        for name in ['prediction', 'cache']:
            bindings[original[name + '_path']] = original[name + '_sha256']
        prediction = load_json(original['prediction_path'])
        if prediction != original['prediction'] or original['status'] != 'complete':
            raise ValueError('TRAIN prediction differs from completed audit')
        if any(original[k] != row[k] for k in ['source_video_id', 'vid', 'qid']):
            raise ValueError('Original fixed TRAIN identity differs')
        shown = [prediction['candidates'][0]['start'], prediction['candidates'][0]['end']]
        for target in row['intended_pair']:
            episode = key('episode', row['source_video_id'], row['vid'], row['qid'], target)
            inputs[episode] = {k: row[k] for k in ['source_video_id', 'vid', 'qid', 'query', 'duration']}
            inputs[episode].update(shown=shown, candidates=prediction['candidates'], response=relation(target, shown))
            labels[episode] = dict(source_video_id=row['source_video_id'], split='train', target=target)
        cache_rows.append({**{k: row[k] for k in ['source_video_id', 'vid', 'qid', 'query', 'duration']},
                           **{k: original[k] for k in ['cache_path', 'cache_sha256', 'prediction_path', 'prediction_sha256', 'frames', 'tokens']}})
    validate_inputs(inputs, labels)
    checkpoint = ROOT / 'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt'
    bindings[str(checkpoint)] = audit['input_sha256'][str(checkpoint)]
    check_bindings(bindings)
    output.mkdir(parents=True)
    write_json(output / 'method-inputs.json', inputs)
    write_json(output / 'training-supervision.json', labels)
    for path in [output / 'method-inputs.json', output / 'training-supervision.json']:
        bindings[str(path)] = digest(path)
    paths = [Path(__file__), ROOT / PROTOCOL, ROOT / 'tests/e2e_intent_diagnostic.py',
             ROOT / 'scripts/run_intent_learning.py', ROOT / 'scripts/run_intent_audit.py',
             ROOT / 'scripts/preflight_intent_audit.py', ROOT / 'requirements.lock.txt',
             *sorted((ROOT / 'src/clarify_video').glob('*.py')),
             *sorted((ROOT / 'vendor/moment_detr').rglob('*.py'))]
    import psutil
    write_json(output / 'manifest.json', dict(scope=SCOPE, project_root=str(ROOT), **FIXED,
               selected_sources=[row['source_video_id'] for row in selected], cache_rows=cache_rows,
               source_sha256={str(p): digest(p) for p in paths}, input_sha256=bindings,
               parent_provenance_sha256={str(p): digest(p) for p in [PLAN, AUDIT / 'manifest.json', AUDIT / 'ending.json', original_path]},
               baseline_checkpoint=str(checkpoint), versions=audit['versions'],
               supervisor_versions=dict(python=sys.version.split()[0], psutil=psutil.__version__),
               hard_stop_at=hard_stop, confirmation_outcomes_closed=True, development_evaluated=False,
               protocol_relative='video-clarification/' + PROTOCOL, automatic_retry=False))


def worker(output, stop_at):
    cfg = load_json(output / 'config.json')
    prepared = Path(cfg['prepared'])
    check_bindings({str(prepared / 'manifest.json'): cfg['manifest_sha256'],
                    str(prepared / 'activation-consumed.json'): cfg['activation_sha256']})
    m = load_json(prepared / 'manifest.json')
    allowed = input_paths(prepared, m)
    def boundary(event, args):
        if event in ['socket.connect', 'socket.bind']:
            raise PermissionError('Cached TRAIN-only diagnosis forbids network')
        if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):
            path = Path(os.fsdecode(args[0])).resolve()
            if path.is_relative_to(ROOT / 'outputs') and not path.is_relative_to(prepared) and path not in allowed:
                raise PermissionError('Worker may open only selected TRAIN inputs and its own output')
            if any(path.is_relative_to(ROOT / name) for name in ['data', '.cache']):
                raise PermissionError('Worker has no raw-data or encoder-cache access')
    sys.addaudithook(boundary)
    inputs, labels = validate_manifest(prepared, m)
    for name, version in m['versions'].items():
        if importlib.metadata.version(name) != version:
            raise ValueError('Frozen worker runtime differs: ' + name)
    for _ in range(40):
        if (output / 'launch.json').exists():
            break
        time.sleep(.025)
    launch = load_json(output / 'launch.json')
    if launch['worker_pid'] != os.getpid() or launch['supervisor_pid'] != os.getppid():
        raise ValueError('Worker ownership differs')
    stopped = False
    def stop(*unused):
        nonlocal stopped
        stopped = True
    for signum in [signal.SIGTERM, signal.SIGINT]:
        signal.signal(signum, stop)
    def check():
        import shutil
        if stopped or time.time() >= stop_at:
            raise InterruptedError('diagnostic_stop_or_cutoff')
        if shutil.disk_usage(output).free < m['min_free_disk_bytes']:
            raise RuntimeError('disk_reserve')
    check()
    import torch
    torch.set_num_threads(2)
    torch.set_num_interop_threads(2)
    from run_intent_learning import base_model
    from run_intent_audit import tensors
    from clarify_video.intent_diagnostic import run_diagnostic
    features = {}
    for row in m['cache_rows']:
        check()
        features[row['source_video_id']] = data = tensors(row['cache_path'])
        if data['src_vid'].shape[1] != row['frames'] or data['src_txt'].shape[1] != row['tokens']:
            raise ValueError('TRAIN cache frame/token identity differs')
    run_diagnostic(inputs, labels, features, base_model(m['baseline_checkpoint']), output, check)


def run(prepared, activation):
    import psutil
    from clarify_video import scoped_supervision as supervisor
    m, a = load_json(prepared / 'manifest.json'), load_json(activation)
    now = datetime.now(timezone.utc)
    if not prepared.is_relative_to(ROOT / 'outputs') or a['scope'] != SCOPE or a['authorized'] is not True:
        raise ValueError('Fresh diagnostic activation required')
    if (a['manifest_sha256'] != digest(prepared / 'manifest.json')
            or not 0 <= (now-datetime.fromisoformat(a['authorized_at'])).total_seconds() <= 3600
            or not now < datetime.fromisoformat(a['expires_at']) <= datetime.fromisoformat(m['hard_stop_at'])
            or any(a[key] != FIXED[key] for key in ['seconds_cap', 'cpu_threads', 'sampled_memory_bytes'])
            or not a['user_instruction'].strip()):
        raise ValueError('Current fixed diagnostic activation required')
    if (prepared / 'activation-consumed.json').exists():
        raise ValueError('Diagnostic activation consumed; no restart')
    inputs, labels = validate_manifest(prepared, m)
    check_bindings(m['parent_provenance_sha256'])
    if m['supervisor_versions'] != dict(python=sys.version.split()[0], psutil=psutil.__version__):
        raise ValueError('Supervisor runtime differs')
    supervisor.child_identities(supervisor.identity(psutil.Process()))
    lock_path = COURSE / 'outputs/phase2-pilots-20261015/compute.lock'
    with lock_path.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        write_json(prepared / 'activation-consumed.json', a)
        ledger = prepared / 'ledger'
        ledger.mkdir()
        write_json(ledger / 'plan.json', dict(research_memo=m['protocol_relative'],
                   research_memo_sha256=digest(ROOT / PROTOCOL), session_max_seconds=600,
                   aggregate_heavy_process_wall_seconds=600, sampled_process_tree_memory_bytes=3000000000, cpu_threads=2))
        supervisor.save(ledger / 'state.json', dict(status='idle', plan_sha256=digest(ledger / 'plan.json'),
                        active_stage=None, heavy_process_wall_seconds_used=180.,
                        stage_receipts=[dict(kind='conservative_setup_QA_debit', wall_seconds=180.)]))
        write_json(prepared / 'supervisor.json', dict(pid=os.getpid(), create_time=psutil.Process().create_time()))
        os.environ.update(OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2',
                          VECLIB_MAXIMUM_THREADS='2', PYTHONDONTWRITEBYTECODE='1', CUDA_VISIBLE_DEVICES='-1')
        guard = None
        began = time.monotonic()
        ending = dict(status='execution_incomplete', capacity=None, development_evaluated=False,
                      confirmation_outcomes_closed=True, automatic_retry=False)
        try:
            guard = subprocess.Popen(['/usr/bin/caffeinate', '-i', '-w', str(os.getpid())])
            created = psutil.Process(guard.pid).create_time()
            write_json(prepared / 'sleep-guard.json', dict(pid=guard.pid, create_time=created))
            available = min(390., datetime.fromisoformat(a['expires_at']).timestamp()-time.time()-30)
            if available <= 30:
                raise ValueError('No remaining diagnostic window')
            receipt = supervisor.run_stage(prepared / 'experiment', dict(worker_script=str(Path(__file__).resolve()),
                       qa=False, source_sha256=m['source_sha256'], prepared=str(prepared),
                       manifest_sha256=digest(prepared / 'manifest.json'), activation_sha256=digest(prepared / 'activation-consumed.json')),
                       available, ROOT / '.venv/bin/python', COURSE, ledger)
            check_bindings({**m['source_sha256'], **m['input_sha256'], **m['parent_provenance_sha256']})
            if receipt['status'] == 'complete':
                from clarify_video.intent_diagnostic_analysis import verify_diagnostic
                verified = verify_diagnostic(inputs, labels, prepared / 'experiment', 200, 641)
                write_json(prepared / 'cached-verification.json', verified)
                result = load_json(prepared / 'experiment/result.json')
                ending.update(status='complete', capacity=result['capacity'])
            ending['control'] = receipt
        except Exception as error:
            ending.update(status='execution_incomplete', capacity=None,
                          failure=dict(type=type(error).__name__, reason=str(error)))
        finally:
            state = load_json(ledger / 'state.json')
            charged = sum(row['wall_seconds'] for row in state['stage_receipts'][1:])
            overhead = max(30., time.monotonic()-began-charged)
            state['stage_receipts'].append(dict(kind='controller_and_reporting', wall_seconds=overhead))
            state['heavy_process_wall_seconds_used'] += overhead
            supervisor.save(ledger / 'state.json', state)
            if guard is not None and guard.poll() is None:
                if abs(psutil.Process(guard.pid).create_time()-created) >= .01:
                    raise RuntimeError('Sleep guard identity differs; do not signal')
                guard.terminate()
                guard.wait(timeout=3)
        ending.update(charged_seconds=state['heavy_process_wall_seconds_used'], ledger_sha256=digest(ledger / 'state.json'))
        if ending['charged_seconds'] > 600 or time.time() > datetime.fromisoformat(a['expires_at']).timestamp():
            ending.update(status='execution_incomplete', capacity=None, resource_limit_exceeded=True)
        ending['artifact_sha256'] = {str(p): digest(p) for p in (prepared / 'experiment').rglob('*')
                                     if p.is_file() and p.suffix in ['.json', '.pt']}
        write_json(prepared / 'ending.json', ending)
        return ending


def fixture(output, scenario):
    output.mkdir(parents=True, exist_ok=False)
    import torch
    from run_feedback_pilot import tiny_base
    from clarify_video.feedback_protocol import relation
    from clarify_video.intent_diagnostic import run_diagnostic
    torch.set_num_threads(2)
    torch.set_num_interop_threads(2)
    torch.manual_seed(640)
    inputs, labels, features = {}, {}, {}
    for i in range(4):
        source = 'synthetic-train-' + str(i)
        visual = torch.nn.functional.normalize(torch.randn(1, 6, 4), dim=-1)
        start = torch.arange(6)/6
        features[source] = dict(src_vid=torch.cat([visual, torch.stack([start, start+1/6], dim=1).unsqueeze(0)], dim=-1),
                                src_vid_mask=torch.ones(1, 6), src_txt=torch.randn(1, 3, 4), src_txt_mask=torch.ones(1, 3))
        shown = [4., 6.]
        for j, target in enumerate([[0., 2.], [8., 10.]]):
            episode = source + ':' + str(j)
            inputs[episode] = dict(source_video_id=source, vid=source+'_0_12', qid=i, query='synthetic query',
                                   duration=12., shown=shown, response=relation(target, shown),
                                   candidates=[dict(start=4., end=6., score=.9-rank*.01, rank=rank+1) for rank in range(10)])
            labels[episode] = dict(source_video_id=source, split='train', target=target)
    ids = list(inputs)
    if scenario in ['development', 'confirmation']:
        labels[ids[0]]['split'] = scenario
    elif scenario == 'target_input':
        inputs[ids[0]]['target'] = [0., 2.]
    elif scenario == 'candidate_target':
        inputs[ids[0]]['candidates'][0]['target'] = [0., 2.]
        inputs[ids[1]]['candidates'][0]['target'] = [0., 2.]
    elif scenario == 'wrong_query':
        inputs[ids[0]]['query'] = 'different query'
    elif scenario == 'missing_episode':
        inputs.pop(ids[0]); labels.pop(ids[0])
    elif scenario == 'wrong_answer':
        inputs[ids[0]]['response'] = 'overlap'
    write_json(output / 'method-inputs.json', inputs)
    write_json(output / 'training-supervision.json', labels)
    calls = 0
    def check():
        nonlocal calls
        calls += 1
        if scenario == 'interrupted' and (output / 'training-progress.json').exists():
            raise InterruptedError('synthetic stop')
    run_diagnostic(inputs, labels, features, tiny_base(), output, check, epochs=2, seed=641, tiny=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    if '--worker' in sys.argv:
        parser.add_argument('--worker', action='store_true')
        parser.add_argument('--output', type=Path, required=True)
        parser.add_argument('--stop-at', type=float, required=True)
        args = parser.parse_args(); worker(args.output.resolve(), args.stop_at); return
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('prepare'); p.add_argument('--output', type=Path, required=True); p.add_argument('--hard-stop', required=True)
    p = sub.add_parser('run'); p.add_argument('--prepared', type=Path, required=True); p.add_argument('--activation', type=Path, required=True)
    p = sub.add_parser('verify'); p.add_argument('--output', type=Path, required=True)
    p = sub.add_parser('fixture'); p.add_argument('--output', type=Path, required=True)
    p.add_argument('--scenario', choices=['valid', 'development', 'confirmation', 'target_input', 'candidate_target', 'wrong_query', 'missing_episode', 'wrong_answer', 'interrupted'], default='valid')
    args = parser.parse_args()
    if args.command == 'prepare': prepare(args.output.resolve(), args.hard_stop)
    elif args.command == 'run': print(json.dumps(run(args.prepared.resolve(), args.activation.resolve()), indent=2))
    elif args.command == 'fixture': fixture(args.output.resolve(), args.scenario)
    else:
        from clarify_video.intent_diagnostic_analysis import verify_diagnostic
        inputs, labels = dataset(args.output.resolve())
        result = load_json(args.output / 'result.json')
        print(json.dumps(verify_diagnostic(inputs, labels, args.output, result['epochs'], result['seed'], tiny=result['tiny']), indent=2))


if __name__ == '__main__': main()
