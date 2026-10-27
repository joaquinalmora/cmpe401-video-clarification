"""Cached-only matched intended-occurrence learning; confirmation stays closed."""
import argparse
import copy
from datetime import datetime, timezone
import fcntl
import importlib.metadata
import json
import os
from pathlib import Path
import signal
import sys
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
COURSE = ROOT.parent
sys.path[:0] = [str(ROOT / 'src'), str(COURSE), str(COURSE / 'time-series-benchmark/scripts')]
from preflight_intent_audit import digest, load_json, write_json

SCOPE = 'video-intent-cached-matched-learning-v1'
PROTOCOL = 'docs/intent-learning-execution-20261023.md'
AUDIT = ROOT / 'outputs/intent-audit-terminal-20261023T205108480574Z'


def check_bindings(bindings):
    for path, expected in bindings.items():
        if digest(path) != expected:
            raise ValueError('Frozen learning source/input changed: ' + path)


def validate_manifest(m):
    if m['scope'] != SCOPE or m['project_root'] != str(ROOT) or m['audit'] != str(AUDIT):
        raise ValueError('Wrong frozen learning scope or audit identity')
    checkpoint = ROOT / 'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt'
    if m['baseline_checkpoint'] != str(checkpoint):
        raise ValueError('Only the original frozen localizer checkpoint is permitted')
    check_bindings({**m['source_sha256'], **m['input_sha256']})
    episodes = load_json(AUDIT / 'episodes/episodes.json')
    if m['episodes'] != episodes or m['cheap_controls'] != load_json(AUDIT / 'controls.json'):
        raise ValueError('Learning inputs/labels/controls differ from verified audit')
    selected = {item['source_video_id'] for item in episodes['method_inputs'].values()}
    expected = [{key: row[key] for key in ['source_video_id', 'vid', 'qid', 'cache_path', 'cache_sha256', 'frames', 'tokens', 'prediction_sha256']}
                for row in load_json(AUDIT / 'original/result.json')['rows'] if row['source_video_id'] in selected]
    if m['rows'] != expected or len(expected) != 132:
        raise ValueError('Learning cache/source/clip/query identity differs')


def prepare(output, hard_stop):
    import psutil
    from run_intent_audit import verify_run
    if output.exists() or not output.is_relative_to(ROOT / 'outputs'):
        raise ValueError('Fresh implementation output path required')
    verify_run(AUDIT)
    ending = load_json(AUDIT / 'ending.json')
    if ending['status'] != 'complete' or ending['support_gate_status'] != 'support_passed_pending_resource_and_protocol_review':
        raise ValueError('Verified complete support/headroom audit required')
    episodes = load_json(AUDIT / 'episodes/episodes.json')
    if {label['split'] for label in episodes['labels'].values()} != {'train', 'development'}:
        raise ValueError('Confirmation outcomes remain closed')
    selected = {item['source_video_id']: item for item in episodes['method_inputs'].values()}
    rows = []
    for row in load_json(AUDIT / 'original/result.json')['rows']:
        source = row['source_video_id']
        if source in selected:
            item = selected[source]
            if row['vid'] != item['vid'] or row['qid'] != item['qid']:
                raise ValueError('Cache/query identity differs')
            rows.append({key: row[key] for key in ['source_video_id', 'vid', 'qid', 'cache_path', 'cache_sha256', 'frames', 'tokens', 'prediction_sha256']})
    if len(rows) != 132 or ending['counts'] != dict(train=94, development=38):
        raise ValueError('Frozen informative cohort differs')
    deadline = datetime.fromisoformat(hard_stop)
    if deadline.tzinfo is None or deadline <= datetime.now(timezone.utc):
        raise ValueError('Current timezone-aware cutoff required')
    audit_manifest = load_json(AUDIT / 'manifest.json')
    checkpoint = ROOT / 'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt'
    paths = [Path(__file__), ROOT / PROTOCOL, ROOT / 'docs/intent-study-20261020.md',
             ROOT / 'tests/e2e_intent_learning.py', ROOT / 'scripts/run_feedback_pilot.py',
             ROOT / 'scripts/run_intent_audit.py', ROOT / 'scripts/preflight_intent_audit.py',
             ROOT / 'requirements.lock.txt', COURSE / 'time-series-benchmark/requirements.lock.txt',
             *sorted((ROOT / 'src/clarify_video').glob('*.py')),
             *sorted((ROOT / 'vendor/moment_detr').rglob('*.py'))]
    inputs = {str(path): digest(path) for path in [AUDIT / 'manifest.json', AUDIT / 'ending.json',
              AUDIT / 'episodes/episodes.json', AUDIT / 'controls.json', AUDIT / 'original/result.json',
              AUDIT / 'preflight/feasibility.json']}
    inputs[str(checkpoint)] = audit_manifest['input_sha256'][str(checkpoint)]
    inputs.update({row['cache_path']: row['cache_sha256'] for row in rows})
    check_bindings(inputs)
    output.mkdir(parents=True)
    write_json(output / 'manifest.json', dict(scope=SCOPE, project_root=str(ROOT), audit=str(AUDIT),
               rows=rows, episodes=episodes, cheap_controls=load_json(AUDIT / 'controls.json'),
               source_sha256={str(path): digest(path) for path in paths}, input_sha256=inputs,
               versions=audit_manifest['versions'], baseline_checkpoint=str(checkpoint),
               supervisor_versions=dict(python=sys.version.split()[0], psutil=psutil.__version__),
               seconds_cap=1800, setup_QA_debit_seconds=300, report_reserve_seconds=45,
               sampled_memory_bytes=3000000000, cpu_threads=2, min_free_disk_bytes=5000000000,
               epochs=12, seeds=[551, 552, 553], hard_stop_at=hard_stop,
               protocol_relative='video-clarification/' + PROTOCOL,
               primary='feedback_raw', confirmation_outcomes_closed=True, automatic_retry=False))


def base_model(path):
    import torch
    sys.path.insert(0, str(ROOT / 'vendor/moment_detr'))
    from moment_detr.model import build_model
    with torch.serialization.safe_globals([argparse.Namespace]):
        checkpoint = torch.load(path, map_location='cpu', weights_only=True)
    args = checkpoint['opt']
    args.device = 'cpu'
    base, _ = build_model(args)
    base.load_state_dict(checkpoint['model'])
    return base.eval()


def worker(output, stop_at):
    cfg = load_json(output / 'config.json')
    prepared = Path(cfg['prepared'])
    if digest(prepared / 'manifest.json') != cfg['manifest_sha256'] or digest(prepared / 'activation-consumed.json') != cfg['activation_sha256']:
        raise ValueError('Learning activation/manifest binding differs')
    m = load_json(prepared / 'manifest.json')
    if m['scope'] != SCOPE or m['primary'] != 'feedback_raw' or not m['confirmation_outcomes_closed']:
        raise ValueError('Wrong study or open confirmation scope')
    validate_manifest(m)
    for name, expected in m['versions'].items():
        if importlib.metadata.version(name) != expected:
            raise ValueError('Video training runtime differs: ' + name)
    for _ in range(40):
        if (output / 'launch.json').exists():
            break
        time.sleep(.025)
    launch = load_json(output / 'launch.json')
    if launch['worker_pid'] != os.getpid() or launch['supervisor_pid'] != os.getppid():
        raise ValueError('Learning worker ownership differs')
    stopped = False
    def stop(*unused):
        nonlocal stopped
        stopped = True
    for signum in [signal.SIGTERM, signal.SIGINT]:
        signal.signal(signum, stop)
    def check():
        import shutil
        if stopped or time.time() >= stop_at:
            raise InterruptedError('learning_stop_or_window')
        if shutil.disk_usage(output).free < m['min_free_disk_bytes']:
            raise RuntimeError('disk_reserve')
    def deny_network(event, args):
        if event in ['socket.connect', 'socket.bind']:
            raise PermissionError('Cached learning has no network operations')
    sys.addaudithook(deny_network)
    check()
    import torch
    torch.set_num_threads(2)
    torch.set_num_interop_threads(2)
    from clarify_video.intent_learning import run_study, validate
    from run_intent_audit import tensors
    validate(m['episodes'])
    base = base_model(m['baseline_checkpoint'])
    features = {}
    for row in m['rows']:
        check()
        if digest(row['cache_path']) != row['cache_sha256']:
            raise ValueError('Cached feature provenance differs')
        data = tensors(row['cache_path'])
        if data['src_vid'].shape[1] != row['frames'] or data['src_txt'].shape[1] != row['tokens']:
            raise ValueError('Cached feature frame/token identity differs')
        features[row['source_video_id']] = data
    run_study(m['episodes'], features, base, m['cheap_controls'], output, check,
              epochs=m['epochs'], seeds=tuple(m['seeds']))


def run(prepared, activation):
    import psutil
    from clarify_video import scoped_supervision as supervisor
    m = load_json(prepared / 'manifest.json')
    a = load_json(activation)
    now = datetime.now(timezone.utc)
    if not prepared.is_relative_to(ROOT / 'outputs'):
        raise ValueError('Learning execution must stay beneath implementation outputs')
    if (m['scope'] != SCOPE or m['project_root'] != str(ROOT) or a['authorized'] is not True
            or a['scope'] != SCOPE or a['manifest_sha256'] != digest(prepared / 'manifest.json')
            or not 0 <= (now-datetime.fromisoformat(a['authorized_at'])).total_seconds() <= 3600
            or not now < datetime.fromisoformat(a['expires_at']) <= datetime.fromisoformat(m['hard_stop_at'])
            or a['seconds_cap'] != 1800 or a['cpu_threads'] != 2 or a['sampled_memory_bytes'] != 3000000000
            or not a['user_instruction'].strip()):
        raise ValueError('Current learning activation required')
    if (prepared / 'activation-consumed.json').exists():
        raise ValueError('Learning activation consumed; no restart')
    fixed = dict(seconds_cap=1800, setup_QA_debit_seconds=300, report_reserve_seconds=45,
                 sampled_memory_bytes=3000000000, cpu_threads=2, min_free_disk_bytes=5000000000,
                 epochs=12, seeds=[551, 552, 553], primary='feedback_raw', confirmation_outcomes_closed=True)
    if any(m[key] != value for key, value in fixed.items()):
        raise ValueError('Immutable learned comparison differs')
    validate_manifest(m)
    if m['supervisor_versions'] != dict(python=sys.version.split()[0], psutil=psutil.__version__):
        raise ValueError('Frozen supervisor runtime differs')
    supervisor.child_identities(supervisor.identity(psutil.Process()))
    lock_path = COURSE / 'outputs/phase2-pilots-20261015/compute.lock'
    with lock_path.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        write_json(prepared / 'activation-consumed.json', a)
        ledger = prepared / 'ledger'
        ledger.mkdir()
        write_json(ledger / 'plan.json', dict(research_memo=m['protocol_relative'],
                   research_memo_sha256=digest(ROOT / PROTOCOL), session_max_seconds=1800,
                   aggregate_heavy_process_wall_seconds=1800, sampled_process_tree_memory_bytes=3000000000, cpu_threads=2))
        supervisor.save(ledger / 'state.json', dict(status='idle', plan_sha256=digest(ledger / 'plan.json'),
                        active_stage=None, heavy_process_wall_seconds_used=300.,
                        stage_receipts=[dict(kind='conservative_setup_QA_debit', wall_seconds=300.)]))
        write_json(prepared / 'supervisor.json', dict(pid=os.getpid(), create_time=psutil.Process().create_time()))
        os.environ.update(OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2',
                          VECLIB_MAXIMUM_THREADS='2', PYTHONDONTWRITEBYTECODE='1', CUDA_VISIBLE_DEVICES='-1')
        guard = subprocess.Popen(['/usr/bin/caffeinate', '-i', '-w', str(os.getpid())])
        created = psutil.Process(guard.pid).create_time()
        write_json(prepared / 'sleep-guard.json', dict(pid=guard.pid, create_time=created))
        began = time.monotonic()
        ending = dict(status='execution_incomplete', primary='feedback_raw', fitting_performed=False,
                      gate=None, gate_admissible=False,
                      confirmation_outcomes_closed=True, automatic_retry=False)
        try:
            available = min(1800-300-45, datetime.fromisoformat(a['expires_at']).timestamp()-time.time()-45)
            if available <= 30:
                raise ValueError('No remaining learning window')
            receipt = supervisor.run_stage(prepared / 'experiment', dict(worker_script=str(Path(__file__).resolve()),
                       qa=False, source_sha256=m['source_sha256'], prepared=str(prepared),
                       manifest_sha256=digest(prepared / 'manifest.json'), activation_sha256=digest(prepared / 'activation-consumed.json')),
                       available, ROOT / '.venv/bin/python', COURSE, ledger)
            result_path = prepared / 'experiment/result.json'
            result = load_json(result_path) if result_path.exists() else None
            complete = receipt['status'] == 'complete' and result is not None and result['status'] == 'complete'
            check_bindings({**m['source_sha256'], **m['input_sha256']})
            if complete:
                from clarify_video.intent_analysis import verify_result
                verified = verify_result(m['episodes'], m['cheap_controls'], prepared / 'experiment', m['epochs'], m['seeds'])
                write_json(prepared / 'cached-verification.json', verified)
            ending = dict(status='complete' if complete else 'execution_incomplete',
                          control=receipt, gate=result['gate'] if complete else None, gate_admissible=complete,
                          primary='feedback_raw', fitting_performed=True, confirmation_outcomes_closed=True,
                          automatic_retry=False, result_sha256=digest(result_path) if result_path.exists() else None)
        except Exception as error:
            ending['failure'] = dict(type=type(error).__name__, reason=str(error))
        finally:
            state = load_json(ledger / 'state.json')
            charged_stage = sum(r['wall_seconds'] for r in state['stage_receipts'][1:])
            overhead = max(45., time.monotonic()-began-charged_stage)
            state['stage_receipts'].append(dict(kind='controller_and_reporting', wall_seconds=overhead))
            state['heavy_process_wall_seconds_used'] += overhead
            supervisor.save(ledger / 'state.json', state)
            if guard.poll() is None:
                if abs(psutil.Process(guard.pid).create_time()-created) >= .01:
                    raise RuntimeError('Sleep guard identity differs; do not signal')
                guard.terminate()
                guard.wait(timeout=3)
        ending.update(charged_seconds=state['heavy_process_wall_seconds_used'], ledger_sha256=digest(ledger / 'state.json'))
        if ending['charged_seconds'] > 1800 or time.time() > datetime.fromisoformat(a['expires_at']).timestamp():
            ending.update(status='execution_incomplete', resource_limit_exceeded=True, gate=None, gate_admissible=False)
        ending['artifact_sha256'] = {str(path): digest(path) for path in (prepared / 'experiment').rglob('*')
                                     if path.is_file() and path.suffix in ['.json', '.pt']}
        write_json(prepared / 'ending.json', ending)
        return ending


def fixture(output, scenario='valid'):
    output.mkdir(parents=True, exist_ok=False)
    os.environ.update(OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2',
                      VECLIB_MAXIMUM_THREADS='2', PYTHONDONTWRITEBYTECODE='1')
    import torch
    from run_feedback_pilot import tiny_base
    from clarify_video.intent_learning import run_study
    from clarify_video.feedback_protocol import relation, filter_candidate
    torch.set_num_threads(2)
    torch.set_num_interop_threads(2)
    torch.manual_seed(550)
    inputs, labels, features = {}, {}, {}
    for split in ['train', 'development']:
        for i in range(3):
            source = f'tiny-{split}-{i}'
            visual = torch.nn.functional.normalize(torch.randn(1, 6, 4), dim=-1)
            start = torch.arange(6)/6
            features[source] = dict(src_vid=torch.cat([visual, torch.stack([start, start+1/6], dim=1).unsqueeze(0)], dim=-1),
                                    src_vid_mask=torch.ones(1, 6), src_txt=torch.randn(1, 3, 4), src_txt_mask=torch.ones(1, 3))
            shown = [0., 2.] if i == 1 else [4., 6.]
            candidates = [dict(start=shown[0], end=shown[1], score=.9-rank*.01, rank=rank+1) for rank in range(10)]
            for j, target in enumerate([[0., 2.], [8., 10.]]):
                episode = source + ':' + str(j)
                inputs[episode] = dict(source_video_id=source, vid=source+'_0_12', qid=i,
                                       query='synthetic', duration=12., shown=shown, candidates=candidates,
                                       response=relation(target, shown))
                labels[episode] = dict(source_video_id=source, split=split, target=target)
    controls = {name: {} for name in ['original', 'same_feedback_filter', 'frozen_crop']}
    for episode, item in inputs.items():
        for name in controls:
            selected = item['candidates'][0] if name == 'original' else filter_candidate(item['candidates'], item['shown'], item['response'])
            controls[name][episode] = {key: selected[key] for key in ['start', 'end', 'score']}
    first = next(iter(inputs))
    if scenario == 'privileged':
        inputs[first]['target'] = [0., 2.]
    elif scenario == 'confirmation':
        labels[first]['split'] = 'confirmation'
    elif scenario == 'wrong_source':
        inputs[first]['source_video_id'] = 'other-source'
    elif scenario == 'wrong_answer':
        inputs[first]['response'] = 'overlap'
    write_json(output / 'fixture-data.json', dict(episodes=dict(method_inputs=inputs, labels=labels), controls=controls))
    run_study(dict(method_inputs=inputs, labels=labels), features, tiny_base(), controls,
              output, lambda: None, epochs=2, seeds=(551, 552, 553), tiny=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    if len(sys.argv) > 1 and sys.argv[1] == '--worker':
        parser.add_argument('--worker', action='store_true')
        parser.add_argument('--output', type=Path, required=True)
        parser.add_argument('--stop-at', type=float, required=True)
        args = parser.parse_args()
        worker(args.output, args.stop_at)
        return
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('fixture')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--scenario', choices=['valid', 'privileged', 'confirmation', 'wrong_source', 'wrong_answer'], default='valid')
    p = sub.add_parser('gate-fixture')
    p.add_argument('--output', type=Path, required=True)
    p = sub.add_parser('verify-fixture')
    p.add_argument('--output', type=Path, required=True)
    p = sub.add_parser('prepare')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--hard-stop', required=True)
    p = sub.add_parser('run')
    p.add_argument('--prepared', type=Path, required=True)
    p.add_argument('--activation', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'fixture':
        fixture(args.output.resolve(), args.scenario)
    elif args.command == 'gate-fixture':
        from clarify_video.intent_learning import gate
        args.output.mkdir(parents=True, exist_ok=False)
        def check(f=161, c=144, swap=149, mi=.6, paired=(5, 6, 6)):
            return gate(f, c, 228, mi, .59, swap, paired)['passed']
        write_json(args.output / 'result.json', dict(**{'161_passes': check(), '160_fails': check(f=160),
                   '11_swap_hits_fails': check(swap=150), 'stronger_control_raises_target': check(c=162),
                   'mean_iou_decline_fails': check(mi=.58), 'negative_seed_fails': check(paired=(-1, 10, 8)),
                   'ceiling_stops': check(f=228, c=228, swap=200)}))
    elif args.command == 'prepare':
        prepare(args.output.resolve(), args.hard_stop)
    elif args.command == 'verify-fixture':
        from clarify_video.intent_analysis import verify_result
        data = load_json(args.output / 'fixture-data.json')
        print(json.dumps(verify_result(data['episodes'], data['controls'], args.output, 2, [551, 552, 553]), indent=2))
    else:
        print(json.dumps(run(args.prepared.resolve(), args.activation.resolve()), indent=2))


if __name__ == '__main__':
    main()
