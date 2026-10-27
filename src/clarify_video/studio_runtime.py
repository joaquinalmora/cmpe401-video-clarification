"""Owned studio workspaces and finite model workers, separate from research runs."""
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
COURSE = ROOT.parent
PROTOCOL = ROOT / 'docs/video-studio-runtime-20261026.md'
SYNTHETIC_SHA = hashlib.sha256(b'video-studio-synthetic-fixture-v1').hexdigest()


def digest(path):
    path = Path(path)
    if 'Confidential' in path.parts or 'Confidential' in path.resolve().parts:
        raise ValueError('Confidential path forbidden')
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(chunk)
    return value.hexdigest()


def strict_json(raw):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError('Duplicate JSON field: ' + key)
            out[key] = value
        return out
    def invalid(value):
        raise ValueError('Nonfinite JSON value: ' + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def read_json(path):
    return strict_json(Path(path).read_text())


def controller_versions():
    return dict(python=sys.version.split()[0], psutil=importlib.metadata.version('psutil'))


def write_new(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def permitted(path):
    path = Path(path)
    if 'Confidential' in path.parts:
        raise ValueError('Confidential path forbidden')
    result = path.resolve()
    if 'Confidential' in result.parts or not result.is_relative_to(ROOT / 'outputs'):
        raise ValueError('Studio artifacts must stay in implementation outputs')
    return result


def bindings():
    paths = [PROTOCOL, ROOT / 'scripts/video_studio.py',
             *[ROOT / 'src/clarify_video' / (name + '.py') for name in
               ['studio_runtime', 'studio_server', 'studio_model', 'studio_session',
                'feedback_protocol', 'metrics', 'scoped_supervision', 'review', 'data', '__init__']],
             ROOT / 'scripts/video_studio_model.py', ROOT / 'scripts/video_studio_session.py',
             ROOT / 'tests/e2e_video_studio.py', ROOT / 'tests/e2e_studio_session.py',
             ROOT / 'tests/e2e_studio_model.py', ROOT / 'tests/e2e_studio_lifecycle.py']
    paths += [ROOT / 'scripts/check_video_studio_browser.py', ROOT / 'tests/e2e_studio_view.mjs', ROOT / 'tests/e2e_studio_browser.mjs']
    paths += [ROOT / 'scripts/check_video_studio_pipeline.py', ROOT / 'tests/e2e_studio_pipeline.py']
    paths += [ROOT / 'requirements-studio-control.lock.txt']
    return {str(path): digest(path) for path in paths}


def check_bindings(values):
    for path, expected in values.items():
        if digest(path) != expected:
            raise ValueError('Frozen studio binding changed: ' + path)


def vendor_sources():
    paths = {}
    for directory, children, names in os.walk(ROOT / 'vendor/moment_detr'):
        children[:] = [name for name in children if name != 'Confidential' and not name.startswith('.')]
        for name in names:
            if name.endswith('.py'):
                path = Path(directory) / name
                paths[str(path)] = digest(path)
    return dict(sorted(paths.items()))


def generate_video(path):
    """A labelled fixture, not natural video or a localization benchmark."""
    command = ['ffmpeg', '-v', 'error', '-nostdin', '-f', 'lavfi', '-i',
               'color=c=0x161d25:s=640x360:r=12:d=12',
               '-vf', "drawbox=x=250:y=110:w=140:h=140:color=white:t=fill:enable='between(t,4,6)+between(t,8,10)'",
               '-an', '-c:v', 'libx264', '-threads', '1', '-filter_threads', '1',
               '-filter_complex_threads', '1', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(path)]
    subprocess.run(command, check=True, capture_output=True, timeout=20)
    return command


def prepare(output, mode='synthetic', video=None, fixture_scenario='normal', fixture_delay=.2):
    output = permitted(output)
    if output.exists():
        raise ValueError('Fresh studio workspace required')
    if mode not in ['synthetic', 'live'] or fixture_scenario not in ['normal', 'slow', 'failure', 'empty']:
        raise ValueError('Unknown studio mode or fixture scenario')
    if mode == 'live' and (fixture_scenario != 'normal' or fixture_delay != .2):
        raise ValueError('Failure injection is synthetic-only')
    if mode == 'synthetic' and video is not None:
        raise ValueError('Synthetic mode generates its labelled fixture; configured videos require live mode')
    if isinstance(fixture_delay, bool) or not 0 <= fixture_delay <= 10:
        raise ValueError('Fixture delay must be between zero and ten seconds')
    if shutil.disk_usage(output.parent if output.parent.exists() else ROOT).free < 5_000_000_000:
        raise ValueError('Studio requires a5GB disk reserve')
    versions = controller_versions()
    output.mkdir(parents=True)
    assets = output / 'assets'
    assets.mkdir()
    destination = assets / 'video.mp4'
    generation = None
    if video is None:
        generation = generate_video(destination)
        name = 'Generated flash sequence'
    else:
        original = Path(video)
        if 'Confidential' in original.parts:
            raise ValueError('Confidential path forbidden')
        original = original.resolve()
        if 'Confidential' in original.parts or not original.is_relative_to(ROOT):
            raise ValueError('Explicit source video must be under the implementation directory')
        if original.suffix.lower() not in ['.mp4', '.mov', '.mkv', '.webm']:
            raise ValueError('Supported local video required')
        if not 0 < original.stat().st_size <= 100_000_000:
            raise ValueError('Explicit demo video must be between zero and100MB')
        with original.open('rb') as source, destination.open('xb') as target:
            shutil.copyfileobj(source, target)
        name = original.name
    probe = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'json', str(destination)],
                           capture_output=True, text=True, check=True, timeout=10)
    duration = float(strict_json(probe.stdout)['format']['duration'])
    if not 0 < duration <= 150 or mode == 'synthetic' and duration != 12:
        raise ValueError('Supported duration required; synthetic fixture is12seconds')
    weights = ROOT / 'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt'
    checkpoint = digest(weights) if mode == 'live' else SYNTHETIC_SHA
    source = bindings()
    if mode == 'live':
        source.update(vendor_sources())
        source[str(ROOT / 'requirements.lock.txt')] = digest(ROOT / 'requirements.lock.txt')
        source[str(ROOT / '.cache/ViT-B-32.pt')] = digest(ROOT / '.cache/ViT-B-32.pt')
        source[str(weights)] = checkpoint
        source[str(ROOT / 'vendor/moment_detr/run_on_video/clip/bpe_simple_vocab_16e6.txt.gz')] = digest(ROOT / 'vendor/moment_detr/run_on_video/clip/bpe_simple_vocab_16e6.txt.gz')
        source.update({str(path): digest(path) for path in (ROOT / 'web/studio').glob('*') if path.is_file()})
    manifest = dict(scope='video-studio-workspace-v1', mode=mode, video_path=str(destination), video_name=name,
                    duration=duration, video_sha256=digest(destination), checkpoint_sha256=checkpoint,
                    source_sha256=source, fixture_scenario=fixture_scenario, fixture_delay=fixture_delay,
                    generation_command=generation, call_seconds=150 if mode == 'live' else 8,
                    seconds_cap=600, qa_debit_seconds=180, report_reserve_seconds=120,
                    worker_seconds_cap=300, memory_bytes=3_000_000_000, cpu_threads=2,
                    max_sessions=1 if mode == 'live' else 20, max_recovery_calls=1,
                    default_query='A light flashes in the center of the screen.', supervisor_versions=versions)
    write_new(output / 'manifest.json', manifest)
    write_new(output / 'source-freeze.json', dict(manifest_sha256=digest(output / 'manifest.json')))
    if mode == 'synthetic':
        activate(output, 'Synthetic functional QA only; no model calls', (datetime.now(timezone.utc) + timedelta(minutes=14)).isoformat())
    return dict(status='prepared', mode=mode, workspace=str(output), activated=mode == 'synthetic')


def manifest_at(prepared):
    prepared = permitted(prepared)
    manifest = read_json(prepared / 'manifest.json')
    if read_json(prepared / 'source-freeze.json') != dict(manifest_sha256=digest(prepared / 'manifest.json')):
        raise ValueError('Studio manifest freeze changed')
    if manifest['scope'] != 'video-studio-workspace-v1' or manifest['mode'] not in ['synthetic', 'live']:
        raise ValueError('Wrong studio scope')
    if manifest['video_path'] != str(prepared / 'assets/video.mp4') or any(manifest[key] != value for key, value in
            dict(seconds_cap=600, qa_debit_seconds=180, report_reserve_seconds=120, worker_seconds_cap=300,
                 memory_bytes=3_000_000_000, cpu_threads=2, max_recovery_calls=1).items()):
        raise ValueError('Fixed configured video and resource envelope required')
    if manifest['max_sessions'] != (1 if manifest['mode'] == 'live' else 20):
        raise ValueError('Fixed session envelope required')
    check_bindings(manifest['source_sha256'])
    if digest(manifest['video_path']) != manifest['video_sha256']:
        raise ValueError('Configured video changed')
    return manifest


def activate(prepared, instruction, hard_stop):
    from . import scoped_supervision as supervision
    prepared = permitted(prepared)
    manifest = manifest_at(prepared)
    now = datetime.now(timezone.utc)
    cutoff = datetime.fromisoformat(hard_stop)
    if not instruction.strip() or cutoff.tzinfo is None or not now + timedelta(seconds=180) < cutoff <= now + timedelta(minutes=15):
        raise ValueError('Fresh bounded cutoff and execution instruction required')
    if (prepared / 'activation-consumed.json').exists():
        raise ValueError('Consumed activation cannot be reset')
    import psutil
    supervision.child_identities(supervision.identity(psutil.Process()))
    write_new(prepared / 'activation-consumed.json', dict(manifest_sha256=digest(prepared / 'manifest.json'),
                                                       instruction=instruction, created_at=now.isoformat(), hard_stop_at=cutoff.isoformat()))
    ledger = prepared / 'ledger'
    ledger.mkdir()
    write_new(ledger / 'plan.json', dict(research_memo=str(PROTOCOL.relative_to(COURSE)), research_memo_sha256=digest(PROTOCOL),
                                       session_max_seconds=600, aggregate_heavy_process_wall_seconds=600,
                                       sampled_process_tree_memory_bytes=3_000_000_000, cpu_threads=2))
    supervision.save(ledger / 'state.json', dict(status='idle', active_stage=None, plan_sha256=digest(ledger / 'plan.json'),
                     heavy_process_wall_seconds_used=300., stage_receipts=[dict(kind='setup_QA', wall_seconds=180.),
                                                                         dict(kind='verification_report_reserve', wall_seconds=120.)]))
    return dict(status='activated', hard_stop_at=cutoff.isoformat(), worker_seconds_available=manifest['worker_seconds_cap'])


def check_activation(prepared):
    activation = read_json(prepared / 'activation-consumed.json')
    if activation['manifest_sha256'] != digest(prepared / 'manifest.json'):
        raise ValueError('Activation manifest differs')
    if datetime.now(timezone.utc) >= datetime.fromisoformat(activation['hard_stop_at']):
        raise ValueError('Studio activation expired')
    state = read_json(prepared / 'ledger/state.json')
    if state['status'] != 'idle' or state['active_stage'] is not None or state['heavy_process_wall_seconds_used'] >= 600:
        raise ValueError('Studio resource family is stopped or exhausted')
    return activation, state


def run_stage(prepared, stage, request_path):
    from . import scoped_supervision as supervision
    from .studio_session import replay
    prepared, stage = permitted(prepared), permitted(stage)
    request_path = permitted(request_path)
    request = read_json(request_path)
    operation = request['operation']
    folder = stage.parent
    if operation not in ['initial', 'recovery'] or folder.parent != prepared / 'sessions' or stage.name != operation or request_path != folder / (operation + '-request.json'):
        raise ValueError('Canonical owned operation path required')
    claim = read_json(prepared / 'session-claims' / (folder.name + '.json'))
    if claim['id'] != folder.name or os.getppid() != claim['owner']['pid'] or not supervision.alive(claim['owner']):
        raise ValueError('Stage must belong to its live studio parent')
    manifest = manifest_at(prepared)
    if manifest['supervisor_versions'] != controller_versions():
        raise ValueError('Studio controller runtime changed')
    activation, state = check_activation(prepared)
    if claim['manifest_sha256'] != digest(prepared / 'manifest.json'):
        raise ValueError('Session claim belongs to another manifest')
    if len(list((prepared / 'session-claims').glob('*.json'))) > manifest['max_sessions']:
        raise ValueError('Session allowance exceeded')
    if operation == 'initial':
        region = [0., manifest['duration']]
    else:
        traces = sorted(folder.glob('trace-*.json'))
        locked = replay(read_json(traces[-1]))
        if locked['status'] != 'pending_recovery' or locked['recovery_attempts'] != 1:
            raise ValueError('One locked pending recovery required')
        region = locked['region']
    expected = dict(backend='synthetic' if manifest['mode'] == 'synthetic' else 'moment_detr', operation=operation,
                    query=claim['query'], duration=manifest['duration'], media_path=manifest['video_path'],
                    video_sha256=manifest['video_sha256'], checkpoint_sha256=manifest['checkpoint_sha256'], region=region,
                    cache_directory=str(prepared / 'feature-cache'), fixture_scenario=manifest['fixture_scenario'], fixture_delay=manifest['fixture_delay'])
    if request != expected or set(request) != set(expected):
        raise ValueError('Stage request differs from frozen workspace/session')
    if shutil.disk_usage(prepared).free < 5_000_000_000:
        raise ValueError('Disk reserve')
    cutoff = datetime.fromisoformat(activation['hard_stop_at']).timestamp()
    seconds = min(manifest['call_seconds'], 600 - state['heavy_process_wall_seconds_used'], cutoff - time.time())
    if seconds <= 1:
        raise ValueError('No worker time remains')
    os.environ.update(PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2',
                      MKL_NUM_THREADS='2', VECLIB_MAXIMUM_THREADS='2')
    recipe = dict(worker_script=str(ROOT / 'scripts/video_studio.py'), qa=manifest['mode'] == 'synthetic',
                  source_sha256=manifest['source_sha256'], prepared=str(prepared), manifest_sha256=digest(prepared / 'manifest.json'),
                  activation_sha256=digest(prepared / 'activation-consumed.json'), request=request,
                  session_claim_sha256=digest(prepared / 'session-claims' / (folder.name + '.json')), studio_owner=claim['owner'])
    mutex = COURSE / 'outputs/phase2-pilots-20261015/compute.lock'
    mutex.parent.mkdir(parents=True, exist_ok=True)
    with mutex.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        write_new(folder / ('operation-claimed-' + operation + '.json'),
                  dict(request_sha256=digest(request_path), manifest_sha256=digest(prepared / 'manifest.json'), owner=claim['owner']))
        worker_python = Path(sys.executable) if manifest['mode'] == 'synthetic' else ROOT / '.venv/bin/python'
        return supervision.run_stage(stage, recipe, seconds, worker_python, COURSE, prepared / 'ledger',
                                     stop_check=lambda: None if supervision.alive(claim['owner']) else 'studio_parent_ended')


def worker(stage, stop_at):
    stage = permitted(stage)
    config = read_json(stage / 'config.json')
    prepared = permitted(config['prepared'])
    check_bindings({str(prepared / 'manifest.json'): config['manifest_sha256'],
                    str(prepared / 'activation-consumed.json'): config['activation_sha256']})
    # The hook protects accidental reads in trusted worker code; it is not an adversarial sandbox.
    allowed_weight = ROOT / '.cache/ViT-B-32.pt'
    def boundary(event, args):
        if event in ['socket.connect', 'socket.bind']:
            raise PermissionError('Studio worker has no network')
        if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):
            path = Path(os.fsdecode(args[0]))
            if 'Confidential' in path.parts:
                raise PermissionError('Confidential forbidden')
            path = path.resolve()
            if 'Confidential' in path.parts:
                raise PermissionError('Confidential forbidden')
            if any(path.is_relative_to(ROOT / name) for name in ['reports', 'protocols', 'data']):
                raise PermissionError('No study data, participant material or outcomes in studio worker')
            if path.is_relative_to(ROOT / 'outputs') and not path.is_relative_to(prepared):
                raise PermissionError('Only owned studio artifacts allowed')
            if path.is_relative_to(ROOT / '.cache') and path != allowed_weight:
                raise PermissionError('No historical feature caches')
    sys.addaudithook(boundary)
    check_bindings(config['source_sha256'])
    from .studio_model import run_request
    return run_request(config['request'], stage, stop_at)


def verify(prepared):
    from . import scoped_supervision as supervision
    from .studio_session import replay
    prepared = permitted(prepared)
    manifest = manifest_at(prepared)
    check_activation_manifest = read_json(prepared / 'activation-consumed.json')
    if check_activation_manifest['manifest_sha256'] != digest(prepared / 'manifest.json'):
        raise ValueError('Activation differs')
    ledger = read_json(prepared / 'ledger/state.json')
    if ledger['active_stage'] is not None or ledger['heavy_process_wall_seconds_used'] > 600:
        raise ValueError('Unclosed or over-budget studio family')
    if abs(sum(r['wall_seconds'] for r in ledger['stage_receipts']) - ledger['heavy_process_wall_seconds_used']) > 1e-6:
        raise ValueError('Studio ledger arithmetic differs')
    identities = {}
    controls = 0
    for control in sorted((prepared / 'sessions').glob('*/*/control.json')):
        phase = control.parent
        receipt = read_json(control)
        if not receipt['cleanup']['clean'] or receipt['peak_tree_rss_bytes'] > manifest['memory_bytes']:
            raise ValueError('Unclean or over-memory stage')
        for item in read_json(phase / 'owned-processes.json'):
            identities[item['pid'], item['created']] = item
        launch = read_json(phase / 'launch.json')
        item = dict(pid=launch['supervisor_pid'], created=launch['supervisor_create_time'])
        identities[item['pid'], item['created']] = item
        config = read_json(phase / 'config.json')
        if digest(phase / 'config.json') != receipt['config_sha256'] or config['manifest_sha256'] != digest(prepared / 'manifest.json'):
            raise ValueError('Stage config bindings differ')
        if receipt['status'] == 'complete':
            result = read_json(phase / 'result.json')
            if result['status'] != 'complete':
                raise ValueError('Missing complete worker result')
            resources = result['resources']
            if manifest['mode'] == 'live':
                cache = permitted(resources['cache_path'])
                if not cache.is_relative_to(prepared / 'feature-cache'):
                    raise ValueError('Foreign feature cache')
                check_bindings({str(cache / 'features.npz'): resources['cache_sha256'],
                                str(cache / 'manifest.json'): resources['cache_manifest_sha256']})
        controls += 1
    if any(supervision.alive(item) for item in identities.values()):
        raise ValueError('Owned worker/controller has not ended')
    traces = 0
    for trace in sorted((prepared / 'sessions').glob('*/trace-*.json')):
        replay(read_json(trace))
        traces += 1
    receipts = 0
    for receipt in sorted((prepared / 'sessions').glob('*/receipt-*.json')):
        check_bindings(read_json(receipt)['artifact_sha256'])
        receipts += 1
    return dict(status='verified', mode=manifest['mode'], controls=controls, trace_versions=traces,
                owned_processes_ended=len(identities), charged_seconds=ledger['heavy_process_wall_seconds_used'],
                sealed_receipts=receipts, cap_seconds=600, quality_scoring=False, participant_storage_access=False)
