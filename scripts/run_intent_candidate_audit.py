"""Frozen TRAIN-only top-ten proposal headroom; no model or feature imports."""
import argparse
from datetime import datetime, timedelta, timezone
import fcntl
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
COURSE = ROOT.parent
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
from preflight_intent_audit import digest, load_json, write_json
from clarify_video.intent_candidate_audit import audit, validate

SCOPE = 'video-intent-train-candidate-headroom-v1'
PROTOCOL = ROOT / 'docs/intent-candidate-headroom-20261025.md'
PLAN = ROOT / 'outputs/intent-plan-20261020/manifest.json'
PLAN_SHA = '79a518711befe5d2c119b26e075eb422e0ce7959b6b68e392e3a85a558d781f1'
AUDIT = ROOT / 'outputs/intent-audit-terminal-20261023T205108480574Z'
FIXED = dict(seconds_cap=120, setup_QA_debit_seconds=60, report_reserve_seconds=30,
             worker_seconds_cap=30, cpu_threads=2, sampled_memory_bytes=3000000000,
             min_free_disk_bytes=5000000000)


def check_bindings(bindings):
    for path, expected in bindings.items():
        if 'Confidential' in Path(path).parts or digest(path) != expected:
            raise ValueError('Frozen candidate-audit binding differs: ' + path)


def permitted_output(path):
    if not path.is_relative_to(ROOT / 'outputs') or 'Confidential' in path.parts:
        raise ValueError('Implementation output required')


def source_bindings():
    paths = [Path(__file__).resolve(), PROTOCOL, ROOT / 'tests/e2e_intent_candidate_audit.py',
             ROOT / 'scripts/preflight_intent_audit.py', ROOT / 'scripts/prepare_intent_study.py',
             ROOT / 'requirements.lock.txt', ROOT / 'src/clarify_video/__init__.py',
             *[ROOT / 'src/clarify_video' / (name + '.py') for name in
               ['intent_candidate_audit', 'intent_diagnostic_analysis', 'feedback_protocol', 'metrics', 'scoped_supervision']]]
    return {str(path): digest(path) for path in paths}


def freeze(output, inputs, labels, sources, screening, provenance, hard_stop, synthetic):
    permitted_output(output)
    if output.exists():
        raise ValueError('Fresh output required; preserve existing evidence')
    deadline = datetime.fromisoformat(hard_stop)
    if deadline.tzinfo is None:
        raise ValueError('Timezone-aware cutoff required')
    validate(inputs, labels, sources)
    output.mkdir(parents=True)
    write_json(output / 'method-inputs.json', inputs)
    write_json(output / 'training-supervision.json', labels)
    import psutil
    manifest = dict(scope=SCOPE, project_root=str(ROOT), synthetic=synthetic, **FIXED,
                    source_count=len(sources), source_order=sources, screening=screening,
                    source_sha256=source_bindings(), parent_provenance_sha256=provenance,
                    input_sha256={str(output / name): digest(output / name)
                                  for name in ['method-inputs.json', 'training-supervision.json']},
                    hard_stop_at=hard_stop, model_calls=0, fitting_calls=0,
                    development_scored=False, confirmation_outcomes_closed=True,
                    supervisor_versions=dict(python=sys.version.split()[0], psutil=psutil.__version__),
                    automatic_retry=False)
    write_json(output / 'manifest.json', manifest)
    write_json(output / 'source-freeze.json', dict(manifest_sha256=digest(output / 'manifest.json')))
    return manifest


def prepare(output, hard_stop):
    from clarify_video.feedback_protocol import relation
    from prepare_intent_study import key
    now = datetime.now(timezone.utc)
    deadline = datetime.fromisoformat(hard_stop)
    if deadline.tzinfo is None or not now < deadline <= now + timedelta(minutes=10):
        raise ValueError('Current cutoff within ten minutes required')
    if digest(PLAN) != PLAN_SHA:
        raise ValueError('Original 400-source plan changed')
    plan, ending = load_json(PLAN), load_json(AUDIT / 'ending.json')
    if ending['status'] != 'complete' or not ending['confirmation_outcomes_closed']:
        raise ValueError('Completed audit with closed confirmation required')
    informative = {row['source_video_id'] for row in ending['dispositions']
                   if row['split'] == 'train' and row['reason'] == 'eligible_sources'}
    selected = [row for row in plan['rows'] if row['split'] == 'train' and row['source_video_id'] in informative]
    if len(selected) != 94 or len([r for r in plan['rows'] if r['split'] == 'train']) != 200:
        raise ValueError('All 94 informative TRAIN sources required; no replacements')
    original_path = AUDIT / 'original/result.json'
    check_bindings({str(original_path): ending['artifact_sha256'][str(original_path)]})
    originals = {row['source_video_id']: row for row in load_json(original_path)['rows']
                 if row['source_video_id'] in informative}
    inputs, labels = {}, {}
    provenance = {str(p): digest(p) for p in [PLAN, AUDIT / 'ending.json', AUDIT / 'manifest.json', original_path]}
    for row in selected:
        original = originals[row['source_video_id']]
        path = Path(original['prediction_path'])
        if (path.parent.parent != AUDIT / 'original' or path.name != 'prediction.json'
                or not path.parent.name.startswith('case-') or not path.parent.name[5:].isdigit()):
            raise ValueError('Individual TRAIN prediction path required')
        check_bindings({str(path): original['prediction_sha256']})
        prediction = load_json(path)
        if (original['status'] != 'complete' or prediction != original['prediction']
                or set(prediction) != {'source_video_id', 'vid', 'qid', 'candidates'}
                or any(prediction[k] != row[k] for k in ['source_video_id', 'vid', 'qid'])):
            raise ValueError('Original TRAIN prediction/source/clip/query identity differs')
        provenance[str(path)] = original['prediction_sha256']
        first = prediction['candidates'][0]
        shown = [first['start'], first['end']]
        for target in row['intended_pair']:
            episode = key('episode', row['source_video_id'], row['vid'], row['qid'], target)
            inputs[episode] = {k: row[k] for k in ['source_video_id', 'vid', 'qid', 'query', 'duration']}
            inputs[episode].update(shown=shown, candidates=prediction['candidates'], response=relation(target, shown))
            labels[episode] = dict(source_video_id=row['source_video_id'], split='train', target=target)
    screening = dict(original_pool=400, split_counts=plan['split_counts'],
                     original_dispositions=ending['dispositions'], informative_train=94)
    return freeze(output, inputs, labels, [r['source_video_id'] for r in selected],
                  screening, provenance, hard_stop, False)


def dataset(prepared, manifest):
    expected = {str(prepared / name) for name in ['method-inputs.json', 'training-supervision.json']}
    if set(manifest['input_sha256']) != expected:
        raise ValueError('Only separate normalized TRAIN worker inputs permitted')
    check_bindings({**manifest['source_sha256'], **manifest['input_sha256']})
    inputs = load_json(prepared / 'method-inputs.json')
    labels = load_json(prepared / 'training-supervision.json')
    validate(inputs, labels, manifest['source_order'])
    if (manifest['source_count'] != len(manifest['source_order'])
            or manifest['source_count'] != (2 if manifest['synthetic'] else 94)):
        raise ValueError('Fixed source count differs')
    return inputs, labels


def manifest_at(prepared):
    permitted_output(prepared)
    if load_json(prepared / 'source-freeze.json')['manifest_sha256'] != digest(prepared / 'manifest.json'):
        raise ValueError('Frozen manifest differs')
    manifest = load_json(prepared / 'manifest.json')
    if (manifest['scope'] != SCOPE or manifest['project_root'] != str(ROOT)
            or any(manifest[k] != v for k, v in FIXED.items())):
        raise ValueError('Fixed candidate-audit scope/budget differs')
    return manifest


def verify(prepared):
    m = manifest_at(prepared)
    inputs, labels = dataset(prepared, m)
    expected = audit(inputs, labels, m['source_order'])
    result_path = prepared / 'experiment/result.json'
    if load_json(result_path) != expected:
        raise ValueError('Cached candidate ceiling reconstruction differs')
    ending = load_json(prepared / 'ending.json')
    state = load_json(prepared / 'ledger/state.json')
    charged = sum(row['wall_seconds'] for row in state['stage_receipts'])
    if (ending['status'] != 'complete' or ending['result_sha256'] != digest(result_path)
            or ending['ledger_sha256'] != digest(prepared / 'ledger/state.json')
            or state['active_stage'] is not None or state['status'] != 'idle'
            or abs(charged - state['heavy_process_wall_seconds_used']) > 1e-6
            or abs(charged - ending['charged_seconds']) > 1e-6 or charged > 120):
        raise ValueError('Closed audit artifact/ledger differs')
    check_bindings(m['parent_provenance_sha256'])
    return dict(status='verified', source_count=len(m['source_order']),
                episode_count=len(inputs), model_calls=0, fitting_calls=0)


def worker(output, stop_at):
    permitted_output(output)
    config = load_json(output / 'config.json')
    prepared = Path(config['prepared'])
    permitted_output(prepared)
    check_bindings({str(prepared / 'manifest.json'): config['manifest_sha256'],
                    str(prepared / 'activation-consumed.json'): config['activation_sha256']})
    m = manifest_at(prepared)
    allowed = {prepared / name for name in ['manifest.json', 'source-freeze.json',
                                             'activation-consumed.json', 'method-inputs.json', 'training-supervision.json']}
    def boundary(event, args):
        if event in ['socket.connect', 'socket.bind']:
            raise PermissionError('TRAIN candidate audit forbids network')
        if event == 'import' and args[0].split('.')[0] in ['torch', 'numpy', 'clip', 'ultralytics']:
            raise PermissionError('TRAIN candidate audit forbids model/feature imports')
        if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):
            path = Path(os.fsdecode(args[0])).resolve()
            if 'Confidential' in path.parts:
                raise PermissionError('Restricted path')
            if path.is_relative_to(ROOT / 'outputs') and path not in allowed and not path.is_relative_to(output):
                raise PermissionError('TRAIN worker refuses mixed/unselected outcomes')
            if any(path.is_relative_to(ROOT / name) for name in ['data', '.cache', 'vendor']):
                raise PermissionError('TRAIN candidate audit has no raw media/feature/model access')
    sys.addaudithook(boundary)
    inputs, labels = dataset(prepared, m)
    def check():
        if time.time() >= stop_at:
            raise InterruptedError('Candidate audit cutoff')
    result = audit(inputs, labels, m['source_order'], check)
    write_json(output / 'result.json', result)


def execute(prepared, instruction):
    import psutil
    import shutil
    from clarify_video import scoped_supervision as supervisor
    m = manifest_at(prepared)
    if (prepared / 'activation-consumed.json').exists():
        raise ValueError('Candidate audit activation consumed; no replay')
    now = datetime.now(timezone.utc)
    cutoff = datetime.fromisoformat(m['hard_stop_at'])
    if not instruction.strip() or not now + timedelta(seconds=60) < cutoff <= now + timedelta(minutes=10):
        raise ValueError('Current bounded cutoff and continuation instruction required')
    if shutil.disk_usage(prepared).free < m['min_free_disk_bytes']:
        raise ValueError('Five GB free disk reserve required')
    dataset(prepared, m)
    check_bindings(m['parent_provenance_sha256'])
    if m['supervisor_versions'] != dict(python=sys.version.split()[0], psutil=psutil.__version__):
        raise ValueError('Frozen supervisor runtime differs')
    supervisor.child_identities(supervisor.identity(psutil.Process()))
    with (COURSE / 'outputs/phase2-pilots-20261015/compute.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        write_json(prepared / 'activation-consumed.json', dict(scope=SCOPE, manifest_sha256=digest(prepared / 'manifest.json'),
                   authorized_at=now.isoformat(), expires_at=cutoff.isoformat(), instruction=instruction, **FIXED))
        ledger = prepared / 'ledger'
        ledger.mkdir()
        write_json(ledger / 'plan.json', dict(research_memo='video-clarification/' + str(PROTOCOL.relative_to(ROOT)),
                   research_memo_sha256=digest(PROTOCOL), session_max_seconds=120,
                   aggregate_heavy_process_wall_seconds=120, sampled_process_tree_memory_bytes=3000000000, cpu_threads=2))
        supervisor.save(ledger / 'state.json', dict(status='idle', active_stage=None,
                        plan_sha256=digest(ledger / 'plan.json'), heavy_process_wall_seconds_used=60.,
                        stage_receipts=[dict(kind='conservative_setup_QA', wall_seconds=60.)]))
        os.environ.update(OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2',
                          VECLIB_MAXIMUM_THREADS='2', PYTHONDONTWRITEBYTECODE='1')
        started = time.monotonic()
        ending = dict(status='execution_incomplete', synthetic=m['synthetic'], model_calls=0,
                      fitting_calls=0, development_scored=False, confirmation_scored=False, automatic_retry=False)
        try:
            receipt = supervisor.run_stage(prepared / 'experiment', dict(worker_script=str(Path(__file__).resolve()),
                       qa=m['synthetic'], source_sha256=m['source_sha256'], prepared=str(prepared),
                       manifest_sha256=digest(prepared / 'manifest.json'),
                       activation_sha256=digest(prepared / 'activation-consumed.json')),
                       min(30., cutoff.timestamp() - time.time() - 30.), ROOT / '.venv/bin/python', COURSE, ledger)
            ending['control'] = receipt
            check_bindings({**m['source_sha256'], **m['input_sha256'], **m['parent_provenance_sha256']})
            if receipt['status'] == 'complete':
                inputs, labels = dataset(prepared, m)
                if load_json(prepared / 'experiment/result.json') != audit(inputs, labels, m['source_order']):
                    raise ValueError('Cached TRAIN result reconstruction differs')
                ending.update(status='complete', result_sha256=digest(prepared / 'experiment/result.json'))
        except Exception as error:
            ending.update(status='execution_incomplete', error=dict(type=type(error).__name__, reason=str(error)))
        finally:
            state = load_json(ledger / 'state.json')
            worker_charge = state['heavy_process_wall_seconds_used'] - 60.
            overhead = max(30., time.monotonic() - started - worker_charge)
            state['stage_receipts'].append(dict(kind='controller_and_reporting', wall_seconds=overhead))
            state['heavy_process_wall_seconds_used'] += overhead
            supervisor.save(ledger / 'state.json', state)
        ending.update(charged_seconds=state['heavy_process_wall_seconds_used'], ledger_sha256=digest(ledger / 'state.json'))
        if ending['charged_seconds'] > 120 or time.time() >= cutoff.timestamp():
            ending['status'] = 'execution_incomplete'
        write_json(prepared / 'ending.json', ending)
        return ending


def fixture(output, scenario, hard_stop):
    from clarify_video.feedback_protocol import relation
    inputs, labels, sources = {}, {}, ['synthetic-a', 'synthetic-b']
    for source, targets, windows in [
            ('synthetic-a', [[0., 2.], [8., 10.]], [[4., 6.], [2., 4.], [0., 2.], [6., 8.], [8., 10.]]),
            ('synthetic-b', [[2., 4.], [8., 10.]], [[4., 6.], [2., 5.], [6., 8.]])]:
        windows += [[4., 6.]] * (10-len(windows))
        candidates = [dict(start=a, end=b, score=.95-i*.04, rank=i+1) for i, (a, b) in enumerate(windows)]
        for i, target in enumerate(targets):
            episode = source + ':' + str(i)
            inputs[episode] = dict(source_video_id=source, vid=source+'_0_12', qid=1, query='synthetic query',
                                   duration=12., shown=[4., 6.], candidates=candidates, response=relation(target, [4., 6.]))
            labels[episode] = dict(source_video_id=source, split='train', target=target)
    ids = list(inputs)
    if scenario in ['development', 'confirmation']:
        labels[ids[0]]['split'] = scenario
    elif scenario == 'target_input': inputs[ids[0]]['target'] = [0., 2.]
    elif scenario == 'candidate_target': inputs[ids[0]]['candidates'][0]['target'] = [0., 2.]
    elif scenario == 'wrong_query': inputs[ids[0]]['query'] = 'different'
    elif scenario == 'wrong_clip': inputs[ids[0]]['vid'] = 'different_0_12'
    elif scenario == 'missing_episode': inputs.pop(ids[0]); labels.pop(ids[0])
    elif scenario == 'wrong_answer': inputs[ids[0]]['response'] = 'overlap'
    elif scenario == 'unordered': inputs[ids[0]]['candidates'][0]['score'] = .1
    elif scenario == 'wrong_count': inputs[ids[0]]['candidates'].pop()
    elif scenario == 'nonfinite': inputs[ids[0]]['candidates'][0]['score'] = float('nan')
    return freeze(output, inputs, labels, sources, dict(original_pool=2, informative_train=2), {}, hard_stop, True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    if '--worker' in sys.argv:
        parser.add_argument('--worker', action='store_true')
        parser.add_argument('--output', required=True, type=Path)
        parser.add_argument('--stop-at', required=True, type=float)
        args = parser.parse_args()
        worker(args.output.resolve(), args.stop_at)
        return
    sub = parser.add_subparsers(dest='command', required=True)
    for command in ['prepare', 'fixture']:
        p = sub.add_parser(command)
        p.add_argument('--output', required=True, type=Path)
        p.add_argument('--hard-stop', default=(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat())
        if command == 'fixture':
            p.add_argument('--scenario', default='valid', choices=['valid', 'development', 'confirmation',
                           'target_input', 'candidate_target', 'wrong_query', 'wrong_clip', 'missing_episode',
                           'wrong_answer', 'unordered', 'wrong_count', 'nonfinite'])
    for command in ['execute', 'verify']:
        p = sub.add_parser(command)
        p.add_argument('--prepared', required=True, type=Path)
        if command == 'execute': p.add_argument('--instruction', required=True)
    args = parser.parse_args()
    if args.command == 'prepare': result = prepare(args.output.resolve(), args.hard_stop)
    elif args.command == 'fixture': result = fixture(args.output.resolve(), args.scenario, args.hard_stop)
    elif args.command == 'execute': result = execute(args.prepared.resolve(), args.instruction)
    else: result = verify(args.prepared.resolve())
    print(json.dumps(result, indent=2))
    if args.command == 'execute' and result['status'] != 'complete':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
