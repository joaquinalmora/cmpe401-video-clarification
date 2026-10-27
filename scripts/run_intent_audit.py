"""Freeze/supervise the fixed TRAIN/development cheap-control audit; never fit."""
import argparse
from datetime import datetime, timezone
import fcntl
import importlib.metadata
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
COURSE = ROOT.parent
sys.path[:0] = [str(ROOT / 'src'), str(COURSE), str(COURSE / 'time-series-benchmark/scripts')]
from preflight_intent_audit import digest, load_json, write_json, verify
from run_intent_resource import download, make_localizer, save
from clarify_video.feedback_protocol import crop_plan, map_crop_candidates, pool_candidate, filter_candidate

PROTOCOL = 'docs/intent-audit-scoped-execution-20261023.md'
PLAN_HASH = '79a518711befe5d2c119b26e075eb422e0ce7959b6b68e392e3a85a558d781f1'
FIELDS = {'source_video_id', 'vid', 'qid', 'query', 'duration', 'split', 'media_url'}
METHOD_FIELDS = {'source_video_id', 'vid', 'qid', 'query', 'duration', 'shown', 'candidates', 'response'}
SCOPE = 'video-intent-train-development-cheap-audit-v1'
MEDIA_PREFIX = 'https://huggingface.co/datasets/ayushsdev/qvhighlights-videos/resolve/085b603a6b9fdf3db7508398614307c24ba5600d/'


def frozen_module(root=ROOT):
    spec = importlib.util.spec_from_file_location('_intent_frozen', root / 'scripts/prepare_intent_study.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_bindings(bindings):
    for path, expected in bindings.items():
        if digest(path) != expected:
            raise ValueError('Frozen input/source changed: ' + str(path))


def selected_rows(manifest, files):
    rows = []
    for row in manifest['rows']:
        if row['split'] == 'confirmation' or row['status'] != 'metadata_eligible':
            continue
        relative = files.get(row['vid'] + '.mp4')
        url = ('https://huggingface.co/datasets/ayushsdev/qvhighlights-videos/resolve/'
               '085b603a6b9fdf3db7508398614307c24ba5600d/' + relative) if relative else None
        rows.append({**{k: row[k] for k in FIELDS - {'media_url'}}, 'media_url': url})
    return rows


def freeze(output):
    """No inference or scoring. Runtime authority is deliberately absent."""
    if output.exists():
        raise ValueError('Freeze already exists; no replacement')
    prepared = ROOT / 'outputs/intent-plan-20261020'
    manifest = load_json(prepared / 'manifest.json')
    if digest(prepared / 'manifest.json') != PLAN_HASH:
        raise ValueError('Frozen 400-source plan changed')
    if digest(ROOT / 'scripts/prepare_intent_study.py') != manifest['preparation_source_sha256']:
        raise ValueError('Historical preparation source changed')
    excluded = load_json(manifest['exclusions_path'])
    if (excluded['independently_verified'] is not True or excluded['source_identity_only'] is not True
            or excluded['participant_answers_read'] is not False or excluded['final_outcomes_read'] is not False):
        raise ValueError('Reviewed source-only exclusions required')
    paths = [Path(__file__), ROOT / PROTOCOL, ROOT / 'scripts/preflight_intent_audit.py',
             ROOT / 'scripts/prepare_intent_study.py', ROOT / 'scripts/run_intent_resource.py',
             ROOT / 'scripts/run_clip_fallback.py', ROOT / 'tests/e2e_intent_audit.py',
             ROOT / 'requirements.lock.txt', ROOT / 'docs/intent-audit-execution-20261023.md',
             ROOT / 'tests/e2e_scoped_supervision.py', COURSE / 'research_stage.py',
             COURSE / 'time-series-benchmark/requirements.lock.txt',
             COURSE / 'time-series-benchmark/scripts/run_weather.py',
             COURSE / 'time-series-benchmark/scripts/run_forda_study_queue.py',
             *sorted((ROOT / 'src/clarify_video').glob('*.py')),
             *sorted((ROOT / 'vendor/moment_detr').rglob('*.py'))]
    weights = ROOT / 'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt'
    clip = ROOT / '.cache/ViT-B-32.pt'
    pilot = load_json(ROOT / 'outputs/intent-resource-20261020/manifest.json')
    inputs = {str(prepared / 'manifest.json'): PLAN_HASH,
              manifest['annotation_path']: manifest['annotation_sha256'],
              manifest['exclusions_path']: manifest['exclusions_sha256'],
              **{str(p): pilot['input_sha256'][str(p)] for p in [weights, clip]},
              str(ROOT / 'provenance/video_mirror.json'): digest(ROOT / 'provenance/video_mirror.json')}
    check_bindings(inputs)
    # Exclusion completeness is reviewed history. Do not reopen its participant/final inputs.
    files = {Path(r['rfilename']).name: r['rfilename']
             for r in load_json(ROOT / 'provenance/video_mirror.json')['siblings']}
    rows = selected_rows(manifest, files)
    versions = {}
    for line in (ROOT / 'requirements.lock.txt').read_text().splitlines():
        if line and not line.startswith('#'):
            name, expected = line.split('==')
            versions[name] = importlib.metadata.version(name)
            if versions[name] != expected:
                raise ValueError('Video runtime differs: ' + name)
    output.mkdir(parents=True)
    write_json(output / 'freeze.json', dict(scope=SCOPE, project_root=str(ROOT),
               prepared=str(prepared), manifest_sha256=PLAN_HASH, rows=rows,
               source_sha256={str(p): digest(p) for p in paths}, input_sha256=inputs,
               versions=versions, protocol_relative='video-clarification/' + PROTOCOL,
               supervision_backend='darwin_parent_scoped_libproc',
               synthetic=False, activation_required=True, fitting_activated=False,
               confirmation_outcomes_closed=True))


def prepare(freeze_path, output, hard_stop, seconds_cap, supervision_receipt):
    if output.exists() or not output.is_relative_to(ROOT / 'outputs'):
        raise ValueError('New implementation outputs path required')
    frozen = load_json(freeze_path / 'freeze.json')
    if frozen['scope'] != SCOPE or frozen['synthetic'] or frozen['project_root'] != str(ROOT):
        raise ValueError('Wrong production freeze')
    check_bindings({**frozen['source_sha256'], **frozen['input_sha256']})
    supervision = load_json(supervision_receipt)
    if (supervision['status'] != 'passed' or supervision['source_sha256'].get(str(Path(__file__))) != digest(__file__)
            or supervision['backend'] != 'darwin_parent_scoped_libproc' or not supervision['resource_tree_sampling_exercised']):
        raise ValueError('Passing current non-model process-tree supervision receipt required')
    check_bindings(supervision['source_sha256'])
    deadline = datetime.fromisoformat(hard_stop)
    if deadline.tzinfo is None or deadline <= datetime.now(timezone.utc) or not 780 <= seconds_cap <= 14400:
        raise ValueError('Current timezone-aware window and 780–14400 second cap required')
    output.mkdir(parents=True)
    write_json(output / 'manifest.json', dict(frozen, freeze_sha256=digest(freeze_path / 'freeze.json'),
               freeze_path=str(freeze_path / 'freeze.json'), seconds_cap=seconds_cap,
               supervision_receipt=str(supervision_receipt), supervision_sha256=digest(supervision_receipt),
               hard_stop_at=hard_stop, setup_QA_debit_seconds=600, report_reserve_seconds=45,
               source_seconds_cap=120, cpu_threads=2, sampled_memory_bytes=3000000000,
               per_source_payload_bytes=45000000, total_payload_bytes=9000000000,
               min_free_disk_bytes=5000000000))


def validate_job(job):
    allowed = {'phase', 'rows', 'versions', 'synthetic', 'limits', 'scenario'}
    if set(job) != allowed or job['phase'] not in ['original', 'crop']:
        raise ValueError('Invalid target-free job schema')
    identities = set()
    for row in job['rows']:
        fields = FIELDS if job['phase'] == 'original' else {'episode', 'method_input', 'cache_path', 'cache_sha256', 'original_prediction_sha256'}
        if set(row) != fields:
            raise ValueError('Privileged or unknown worker field')
        item = row if job['phase'] == 'original' else row['method_input']
        if job['phase'] == 'crop' and set(item) != METHOD_FIELDS:
            raise ValueError('Privileged or unknown method field')
        if job['phase'] == 'original' and item['split'] not in ['train', 'development']:
            raise ValueError('Confirmation outcomes remain closed')
        if item['vid'].rsplit('_', 2)[0] != item['source_video_id']:
            raise ValueError('Clip/source identity differs')
        identity = (item['source_video_id'], item['vid'], item['qid'])
        if job['phase'] == 'original' and identity in identities:
            raise ValueError('Duplicate original source')
        identities.add(identity)
        if not math.isfinite(item['duration']) or not 0 < item['duration'] <= 150:
            raise ValueError('Invalid duration')
        if job['phase'] == 'crop':
            if item['response'] not in ['earlier', 'later', 'overlap']:
                raise ValueError('Invalid method answer')
            from clarify_video.feedback_protocol import valid_window
            valid_window(item['shown'], item['duration'])
            cs = item['candidates']
            if len(cs) != 10 or [c['rank'] for c in cs] != list(range(1, 11)):
                raise ValueError('Expected ten original proposals')
            for c in cs:
                if set(c) != {'start', 'end', 'score', 'rank'} or not math.isfinite(c['score']):
                    raise ValueError('Invalid candidate')
                valid_window([c['start'], c['end']], item['duration'])
            if any(a['score'] < b['score'] for a, b in zip(cs, cs[1:])) or item['shown'] != [cs[0]['start'], cs[0]['end']]:
                raise ValueError('Original ordering/display differs')


def tensors(cache):
    import numpy as np
    import torch
    with np.load(cache, allow_pickle=False) as arrays:
        vf, tf = (torch.from_numpy(arrays[k].copy()) for k in ['video', 'text'])
    if vf.ndim != 2 or tf.ndim != 2 or vf.shape[1] != 512 or tf.shape[1] != 512 or not 0 < len(vf) <= 75 or not 0 < len(tf) <= 77 or not torch.isfinite(vf).all() or not torch.isfinite(tf).all():
        raise ValueError('Invalid frozen features')
    n = len(vf)
    start = torch.arange(n) / n
    return dict(src_vid=torch.cat([vf, torch.stack([start, start + 1/n], dim=1)], dim=1).unsqueeze(0),
                src_vid_mask=torch.ones(1, n), src_txt=tf.unsqueeze(0), src_txt_mask=torch.ones(1, len(tf)))


def worker(output, stop_at):
    cfg = load_json(output / 'config.json')
    if digest(cfg['job_path']) != cfg['job_sha256']:
        raise ValueError('Worker job changed')
    job = load_json(cfg['job_path'])
    validate_job(job)
    check_bindings(cfg['source_sha256'])
    check_bindings(cfg['model_sha256'])
    for name, expected in job['versions'].items():
        if importlib.metadata.version(name) != expected:
            raise ValueError('Frozen runtime changed: ' + name)
    for _ in range(40):
        if (output / 'launch.json').exists():
            break
        time.sleep(.025)
    launch = load_json(output / 'launch.json')
    if launch['worker_pid'] != os.getpid() or launch['supervisor_pid'] != os.getppid():
        raise ValueError('Worker ownership differs')
    stopped = False
    source_started = None
    def stop(*unused):
        nonlocal stopped
        stopped = True
    for signum in [signal.SIGTERM, signal.SIGINT]:
        signal.signal(signum, stop)
    def check():
        if stopped or time.time() >= stop_at:
            raise InterruptedError('owned_stop_or_window')
        if source_started is not None and time.monotonic() - source_started >= job['limits']['source_seconds_cap'] - min(25, job['limits']['source_seconds_cap'] / 3):
            raise TimeoutError('per_source_timeout')
        if shutil.disk_usage(output).free < job['limits']['min_free_disk_bytes']:
            raise RuntimeError('disk_reserve')
    results, attempts, payload = [], [], {'bytes': 0}
    failure = None
    try:
        check()
        model = None if job['synthetic'] or not job['rows'] else make_localizer()
        for index, row in enumerate(job['rows']):
            check()
            source_started = time.monotonic()
            item = row if job['phase'] == 'original' else row['method_input']
            identity = {k: item[k] for k in ['source_video_id', 'vid', 'qid']}
            attempts.append(identity)
            save(output / 'audit-progress.json', dict(attempted=attempts, completed=len(results), source_started_monotonic=source_started, payload_bytes=payload['bytes']))
            case = output / f'case-{index:04}'
            case.mkdir()
            if job['scenario'] == 'hard_exit' and index == 1:
                os._exit(9)
            if job['scenario'] == 'source_timeout' and index == 1:
                while True:
                    check()
                    time.sleep(.02)
            if job['phase'] == 'original':
                if job['scenario'] == 'failure' and index == 1:
                    raise RuntimeError('synthetic_decode_failure')
                if item['media_url'] is None:
                    result = dict(identity, status='missing_media', reason='absent_from_pinned_mirror')
                else:
                    cache = case / 'features.npz'
                    if job['synthetic']:
                        shown = [0., 2.] if index % 2 else [8., 10.]
                        if job['scenario'] == 'no_episodes':
                            shown = [0., 20.]
                        elif job['scenario'] == 'ceiling':
                            shown = [0., 2.]
                        candidates = [dict(start=shown[0], end=shown[1], score=.9-i*.01, rank=i+1) for i in range(10)]
                        if job['scenario'] == 'ceiling':
                            candidates[1].update(start=16., end=18.)
                        cache.write_bytes(b'synthetic-feature-cache')
                        media_sha, media_bytes, media_path = digest(cache), cache.stat().st_size, str(cache)
                        frames, tokens, feature_seconds, localizer_seconds = 10, 5, 0., 0.
                    else:
                        download(item['media_url'], case / 'video.mp4', min(job['limits']['per_source_payload_bytes'], job['limits']['total_payload_bytes'] - payload['bytes']), payload, check)
                        from clarify_video import inference
                        inference.feature_cache_path = lambda video_sha, query: cache
                        prediction = model.predict(case / 'video.mp4', item['query'], item['duration'])
                        if prediction['feature_cache_hit']:
                            raise ValueError('Unexpected warm cache')
                        candidates = prediction['candidates']
                        inputs = tensors(cache)
                        frames, tokens = inputs['src_vid'].shape[1], inputs['src_txt'].shape[1]
                        media_sha, media_bytes = digest(case / 'video.mp4'), (case / 'video.mp4').stat().st_size
                        media_path = str(case / 'video.mp4')
                        feature_seconds, localizer_seconds = prediction['feature_seconds'], prediction['localizer_seconds']
                    check()
                    prediction = dict(identity, candidates=candidates)
                    write_json(case / 'prediction.json', prediction)
                    result = dict(identity, status='complete', prediction=prediction, prediction_path=str(case / 'prediction.json'), prediction_sha256=digest(case / 'prediction.json'),
                                  cache_path=str(cache), cache_sha256=digest(cache), cache_bytes=cache.stat().st_size,
                                  media_path=media_path, media_sha256=media_sha, media_bytes=media_bytes,
                                  frames=frames, tokens=tokens, feature_seconds=feature_seconds, localizer_seconds=localizer_seconds)
            else:
                if digest(row['cache_path']) != row['cache_sha256']:
                    raise ValueError('Feature provenance changed')
                if job['scenario'] == 'crop_failure' and index == 1:
                    raise RuntimeError('synthetic_crop_failure')
                if job['synthetic']:
                    frames, raw = 10, [[.5, .2, .8]]
                    plan = crop_plan(item['shown'], item['response'], item['duration'], frames)
                else:
                    import torch
                    from clarify_video.feedback_model import crop_inputs
                    inputs = tensors(row['cache_path'])
                    frames = int(inputs['src_vid_mask'][0].sum())
                    plan = crop_plan(item['shown'], item['response'], item['duration'], frames)
                    raw = []
                    if plan is not None:
                        with torch.no_grad():
                            outputs = model.model(**crop_inputs(inputs, plan))
                            raw = torch.cat([outputs['pred_spans'][0], outputs['pred_logits'][0].softmax(-1)[:, :1]], dim=1).tolist()
                mapped = map_crop_candidates(raw, plan, item['shown'], item['response']) if plan else []
                selected = pool_candidate(item['candidates'], mapped, item['shown'], item['response']) if plan else item['candidates'][0]
                result = dict(identity, episode=row['episode'], status='complete', frames=frames, plan=plan, raw=raw, mapped=mapped,
                              selected={k: selected[k] for k in ['start', 'end', 'score']}, cache_sha256=row['cache_sha256'],
                              original_prediction_sha256=row['original_prediction_sha256'])
            check()
            result['wall_seconds'] = time.monotonic() - source_started
            results.append(result)
            save(output / 'completed.json', results)
            source_started = None
            save(output / 'audit-progress.json', dict(attempted=attempts, completed=len(results), source_started_monotonic=None, payload_bytes=payload['bytes']))
    except Exception as error:
        failure = dict(type=type(error).__name__, reason=str(error), identity=attempts[-1] if attempts else None)
    save(output / 'result.json', dict(status='complete' if failure is None else 'partial', rows=results,
                                     attempted=attempts, failure=failure, payload_bytes=payload['bytes']))


def verify_originals(m, results):
    if len(results) != len(m['rows']):
        raise ValueError('Incomplete original source dispositions')
    for planned, result in zip(m['rows'], results, strict=True):
        if any(result[k] != planned[k] for k in ['source_video_id', 'vid', 'qid']):
            raise ValueError('Original prediction identity differs')
        if result['status'] == 'complete':
            if any(result['prediction'][k] != planned[k] for k in ['source_video_id', 'vid', 'qid']):
                raise ValueError('Nested original prediction identity differs')
            check_bindings({result['prediction_path']: result['prediction_sha256'], result['cache_path']: result['cache_sha256'], result['media_path']: result['media_sha256']})
            if Path(result['media_path']).stat().st_size != result['media_bytes'] or Path(result['cache_path']).stat().st_size != result['cache_bytes']:
                raise ValueError('Media/cache byte count differs')
            if load_json(result['prediction_path']) != result['prediction']:
                raise ValueError('Prediction provenance differs')
        elif result['status'] != 'missing_media' or planned['media_url'] is not None or result['reason'] != 'absent_from_pinned_mirror':
            raise ValueError('Invalid original source disposition')


def controls_and_crop_jobs(episodes, originals):
    by_source = {r['source_video_id']: r for r in originals if r['status'] == 'complete'}
    controls = {name: {} for name in ['original', 'same_feedback_filter', 'frozen_crop']}
    jobs = []
    for episode, item in episodes['method_inputs'].items():
        for name, selected in [('original', item['candidates'][0]), ('same_feedback_filter', filter_candidate(item['candidates'], item['shown'], item['response']))]:
            controls[name][episode] = {k: selected[k] for k in ['start', 'end', 'score']}
        original = by_source[item['source_video_id']]
        jobs.append(dict(episode=episode, method_input=item, cache_path=original['cache_path'], cache_sha256=original['cache_sha256'], original_prediction_sha256=original['prediction_sha256']))
    return controls, jobs


def verify_crops(jobs, results, originals):
    if len(jobs) != len(results):
        raise ValueError('Incomplete paired crop controls')
    frames = {r['source_video_id']: r['frames'] for r in originals if r['status'] == 'complete'}
    selected = {}
    for job, result in zip(jobs, results, strict=True):
        item = job['method_input']
        if result['episode'] != job['episode'] or any(result[k] != item[k] for k in ['source_video_id', 'vid', 'qid']):
            raise ValueError('Crop identity differs')
        if result['cache_sha256'] != job['cache_sha256'] or result['original_prediction_sha256'] != job['original_prediction_sha256']:
            raise ValueError('Crop provenance differs')
        plan = crop_plan(item['shown'], item['response'], item['duration'], frames[item['source_video_id']])
        if result['frames'] != frames[item['source_video_id']]:
            raise ValueError('Crop feature frame count differs')
        mapped = map_crop_candidates(result['raw'], plan, item['shown'], item['response']) if plan else []
        chosen = pool_candidate(item['candidates'], mapped, item['shown'], item['response']) if plan else item['candidates'][0]
        expected = {k: chosen[k] for k in ['start', 'end', 'score']}
        if result['plan'] != plan or result['mapped'] != mapped or result['selected'] != expected:
            raise ValueError('Crop execution does not reproduce')
        selected[job['episode']] = expected
    return selected


def run(prepared, activation, fixture_course=None):
    import psutil
    from clarify_video import scoped_supervision as supervisor
    m = load_json(prepared / 'manifest.json')
    synthetic = fixture_course is not None
    a = load_json(activation)
    now = datetime.now(timezone.utc)
    if (m['scope'] != SCOPE or m['synthetic'] != synthetic or a['authorized'] is not True
            or a['scope'] != SCOPE or a['manifest_sha256'] != digest(prepared / 'manifest.json')
            or not 0 <= (now - datetime.fromisoformat(a['authorized_at'])).total_seconds() <= 3600
            or not now < datetime.fromisoformat(a['expires_at']) <= datetime.fromisoformat(m['hard_stop_at'])
            or a['seconds_cap'] != m['seconds_cap'] or a['cpu_threads'] != 2
            or a['sampled_memory_bytes'] != 3000000000 or not a['user_instruction'].strip()):
        raise ValueError('Invalid current activation/window/budget')
    if (prepared / 'activation-consumed.json').exists():
        raise ValueError('Activation consumed; no retry/reset')
    if not synthetic:
        if m['project_root'] != str(ROOT) or not prepared.is_relative_to(ROOT / 'outputs') or m['manifest_sha256'] != PLAN_HASH:
            raise ValueError('Wrong production identity')
        if digest(m['freeze_path']) != m['freeze_sha256']:
            raise ValueError('Prospective freeze changed')
        if digest(m['supervision_receipt']) != m['supervision_sha256'] or load_json(m['supervision_receipt'])['status'] != 'passed':
            raise ValueError('Production tree-supervision prerequisite missing/changed')
        supervision = load_json(m['supervision_receipt'])
        check_bindings(supervision['source_sha256'])
        if supervision['runtime_versions'] != dict(python=sys.version.split()[0], psutil=psutil.__version__):
            raise ValueError('Supervisor runtime differs from lifecycle acceptance')
        frozen = load_json(m['freeze_path'])
        if any(m[k] != value for k, value in frozen.items()):
            raise ValueError('Prepared fields differ from prospective freeze')
        expected_limits = dict(setup_QA_debit_seconds=600, report_reserve_seconds=45,
                               source_seconds_cap=120, cpu_threads=2, sampled_memory_bytes=3000000000,
                               per_source_payload_bytes=45000000, total_payload_bytes=9000000000,
                               min_free_disk_bytes=5000000000)
        if any(m[k] != v for k, v in expected_limits.items()) or not 780 <= m['seconds_cap'] <= 14400:
            raise ValueError('Immutable resource limits differ')
        # Fail before consuming authority or spawning any model if the runtime cannot supervise.
        supervisor.child_identities(supervisor.identity(psutil.Process()))
        readiness = network_check(m['rows'], prepared / 'network-readiness.json')
        if readiness['status'] != 'passed':
            raise RuntimeError('Media network unavailable before activation; no worker launched')
    check_bindings({**m['source_sha256'], **m['input_sha256']})
    course = fixture_course if synthetic else COURSE
    shared_lock = course / 'outputs/phase2-pilots-20261015/compute.lock'
    shared_lock.parent.mkdir(parents=True, exist_ok=True)
    deadline = min(datetime.fromisoformat(a['expires_at']).timestamp(), datetime.fromisoformat(m['hard_stop_at']).timestamp())
    with shared_lock.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        write_json(prepared / 'activation-consumed.json', a)
        ledger = prepared / 'ledger'
        ledger.mkdir()
        write_json(ledger / 'plan.json', dict(research_memo=m['protocol_relative'], research_memo_sha256=digest(course / m['protocol_relative']),
                   session_max_seconds=m['seconds_cap'], aggregate_heavy_process_wall_seconds=m['seconds_cap'],
                   sampled_process_tree_memory_bytes=3000000000, cpu_threads=2))
        save(ledger / 'state.json', dict(status='idle', plan_sha256=digest(ledger / 'plan.json'), active_stage=None,
             heavy_process_wall_seconds_used=float(m['setup_QA_debit_seconds']),
             stage_receipts=[dict(kind='setup_QA_debit', wall_seconds=float(m['setup_QA_debit_seconds']))]))
        save(prepared / 'supervisor.json', dict(pid=os.getpid(), create_time=psutil.Process().create_time()))
        os.environ.update(OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2', VECLIB_MAXIMUM_THREADS='2', PYTHONDONTWRITEBYTECODE='1', CUDA_VISIBLE_DEVICES='-1')
        guard = None
        if not synthetic:
            guard = subprocess.Popen(['/usr/bin/caffeinate', '-i', '-w', str(os.getpid())])
            save(prepared / 'sleep-guard.json', dict(pid=guard.pid, create_time=psutil.Process(guard.pid).create_time()))
        started = time.monotonic()
        ending = dict(status='execution_incomplete', fitting_activated=False, confirmation_outcomes_closed=True)
        def execute(phase, rows):
            check_bindings({**m['source_sha256'], **m['input_sha256']})
            job = dict(phase=phase, rows=rows, versions=m['versions'], synthetic=synthetic,
                       limits={k: m[k] for k in ['source_seconds_cap', 'min_free_disk_bytes', 'per_source_payload_bytes', 'total_payload_bytes']},
                       scenario=m.get('scenario', 'complete'))
            validate_job(job)
            job_path = prepared / (phase + '-job.json')
            write_json(job_path, job)
            done = threading.Event()
            watch_reason = None
            def watch():
                nonlocal watch_reason
                try:
                    while not done.wait(.05):
                        if synthetic and m.get('scenario') == 'watcher_error':
                            raise RuntimeError('synthetic_controller_monitor_error')
                        progress_path = prepared / phase / 'audit-progress.json'
                        active = load_json(progress_path)['source_started_monotonic'] if progress_path.exists() else None
                        if active is not None and time.monotonic()-active >= m['source_seconds_cap']-min(20, m['source_seconds_cap']/4):
                            watch_reason = 'per_source_timeout'
                            return
                        if shutil.disk_usage(prepared).free < m['min_free_disk_bytes']:
                            watch_reason = 'disk_reserve'
                            return
                except Exception as error:
                    watch_reason = 'controller_monitor_error'
                    save(prepared / (phase + '-watcher-error.json'), dict(type=type(error).__name__, reason=str(error)))
            watcher = threading.Thread(target=watch)
            available = min(m['seconds_cap']-m['setup_QA_debit_seconds']-(time.monotonic()-started), deadline-time.time())-m['report_reserve_seconds']
            if available <= 30:
                raise ValueError('Insufficient current family window')
            watcher.start()
            try:
                model_bindings = {} if synthetic else {str(p): m['input_sha256'][str(p)] for p in [ROOT / '.cache/ViT-B-32.pt', ROOT / 'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt']}
                recipe = dict(worker_script=str(Path(__file__).resolve()), qa=synthetic,
                              source_sha256=m['source_sha256'], model_sha256=model_bindings,
                              job_path=str(job_path), job_sha256=digest(job_path))
                receipt = supervisor.run_stage(prepared / phase, recipe, available,
                            sys.executable if synthetic else ROOT / '.venv/bin/python', course, ledger,
                            inject_launch_error=synthetic and m.get('scenario') == 'monitor_failure',
                            stop_check=lambda: watch_reason)
            finally:
                done.set()
                watcher.join()
            if receipt['status'] != 'complete':
                raise RuntimeError('Incomplete ' + phase + ' execution; preserve partials')
            return load_json(prepared / phase / 'result.json')['rows']
        try:
            originals = execute('original', m['rows'])
            verify_originals(m, originals)
            predictions = prepared / 'predictions.json'
            write_json(predictions, [r['prediction'] for r in originals if r['status'] == 'complete'])
            historical = frozen_module(Path(m.get('fixture_project', str(ROOT))))
            historical.episodes(Path(m['prepared']), predictions, prepared / 'episodes')
            episodes_path = prepared / 'episodes/episodes.json'
            episodes = load_json(episodes_path)
            controls, crop_jobs = controls_and_crop_jobs(episodes, originals)
            crops = execute('crop', crop_jobs)
            controls['frozen_crop'] = verify_crops(crop_jobs, crops, originals)
            write_json(prepared / 'controls.json', controls)
            verify(Path(m.get('fixture_project', str(ROOT))), Path(m['prepared']), m['manifest_sha256'],
                   predictions, episodes_path, prepared / 'controls.json', prepared / 'preflight')
            feasibility = load_json(prepared / 'preflight/feasibility.json')
            check_bindings({**m['source_sha256'], **m['input_sha256']})
            ending.update(status='complete', support_gate_status=feasibility['status'],
                          crop_execution_verified=True, fitting_protocol_may_be_prepared=feasibility['ready_for_fitting_protocol'],
                          counts=feasibility['counts'], denominator=400,
                          original_sources=len(originals), paired_episodes=len(crop_jobs),
                          screening=episodes['screening'], dispositions=episodes['screening_rows'],
                          artifact_sha256={str(p): digest(p) for p in [predictions, episodes_path, prepared / 'controls.json', prepared / 'preflight/preflight.json', prepared / 'preflight/feasibility.json', prepared / 'original/result.json', prepared / 'crop/result.json']} )
        except Exception as error:
            ending['failure'] = dict(type=type(error).__name__, reason=str(error))
        finally:
            state = load_json(ledger / 'state.json')
            elapsed = time.monotonic() - started
            stage_cost = sum(r['wall_seconds'] for r in state['stage_receipts'][1:])
            overhead = max(float(m['report_reserve_seconds']), elapsed-stage_cost)
            state['stage_receipts'].append(dict(kind='controller_and_reporting', wall_seconds=overhead))
            state['heavy_process_wall_seconds_used'] += overhead
            save(ledger / 'state.json', state)
            ending.update(charged_seconds=state['heavy_process_wall_seconds_used'], automatic_retry=False,
                          ledger_state_sha256=digest(ledger / 'state.json'),
                          consumed_activation_sha256=digest(prepared / 'activation-consumed.json'),
                          source_sha256=m['source_sha256'], input_sha256=m['input_sha256'],
                          worker_receipt_sha256={str(p): digest(p) for p in prepared.glob('*/control.json')})
            if ending['status'] != 'complete':
                # Recover committed work, active identity and reserved bytes even after os._exit.
                partial = {}
                for phase in ['original', 'crop']:
                    folder = prepared / phase
                    committed = load_json(folder / 'completed.json') if (folder / 'completed.json').exists() else []
                    progress = load_json(folder / 'audit-progress.json') if (folder / 'audit-progress.json').exists() else {'attempted': []}
                    partial[phase] = dict(completed=committed, progress=progress,
                                         payload_watermark=max([load_json(p)['bytes'] for p in folder.glob('case-*/payload.json')], default=0))
                completed = {r['source_video_id'] for r in partial['original']['completed']}
                attempted = {r['source_video_id'] for r in partial['original']['progress']['attempted']}
                ending.update(denominator=400, partial_execution=partial,
                              original_dispositions=[dict(source_video_id=r['source_video_id'],
                              status='completed' if r['source_video_id'] in completed else 'failed_or_interrupted' if r['source_video_id'] in attempted else 'unattempted') for r in m['rows']],
                              support_gate_not_interpreted=True)
            if ending['charged_seconds'] > m['seconds_cap'] or time.time() > deadline:
                ending.update(status='execution_incomplete', resource_limit_exceeded=True, fitting_protocol_may_be_prepared=False)
            save(prepared / 'ending.json', ending)
            if guard is not None and guard.poll() is None:
                guard.terminate()
                guard.wait(timeout=3)
        return ending


def verify_run(prepared):
    """Offline provenance, identity and crop-selection reconstruction, without inference."""
    m = load_json(prepared / 'manifest.json')
    ending = load_json(prepared / 'ending.json')
    if ending['status'] != 'complete':
        raise ValueError('Execution incomplete; no support interpretation')
    if not m['synthetic']:
        if digest(m['freeze_path']) != m['freeze_sha256'] or any(m[k] != v for k, v in load_json(m['freeze_path']).items()):
            raise ValueError('Prospective freeze binding differs')
    check_bindings({**m['source_sha256'], **m['input_sha256'],
                    **ending['artifact_sha256'], **ending['worker_receipt_sha256']})
    jobs = {}
    for phase in ['original', 'crop']:
        cfg_path = prepared / phase / 'config.json'
        cfg = load_json(cfg_path)
        launch = load_json(prepared / phase / 'launch.json')
        if digest(cfg_path) != launch['config_sha256'] or digest(cfg['job_path']) != cfg['job_sha256']:
            raise ValueError('Worker/job provenance changed')
        jobs[phase] = load_json(cfg['job_path'])
        validate_job(jobs[phase])
    if jobs['original']['rows'] != m['rows']:
        raise ValueError('Frozen original job identities differ')
    originals = load_json(prepared / 'original/result.json')['rows']
    verify_originals(m, originals)
    episodes = load_json(prepared / 'episodes/episodes.json')
    controls, crop_jobs = controls_and_crop_jobs(episodes, originals)
    if jobs['crop']['rows'] != crop_jobs:
        raise ValueError('Frozen crop method inputs differ')
    controls['frozen_crop'] = verify_crops(crop_jobs, load_json(prepared / 'crop/result.json')['rows'], originals)
    if controls != load_json(prepared / 'controls.json'):
        raise ValueError('Control selections differ')
    state = load_json(prepared / 'ledger/state.json')
    plan = load_json(prepared / 'ledger/plan.json')
    if (digest(prepared / 'ledger/state.json') != ending['ledger_state_sha256']
            or digest(prepared / 'ledger/plan.json') != state['plan_sha256']
            or plan['aggregate_heavy_process_wall_seconds'] != m['seconds_cap']
            or plan['sampled_process_tree_memory_bytes'] != 3000000000 or plan['cpu_threads'] != 2
            or ending['charged_seconds'] != state['heavy_process_wall_seconds_used']
            or abs(state['heavy_process_wall_seconds_used'] - sum(r['wall_seconds'] for r in state['stage_receipts'])) > 1e-6
            or state['heavy_process_wall_seconds_used'] > m['seconds_cap']):
        raise ValueError('Resource ledger does not reconcile')
    activation = load_json(prepared / 'activation-consumed.json')
    if digest(prepared / 'activation-consumed.json') != ending['consumed_activation_sha256'] or activation['manifest_sha256'] != digest(prepared / 'manifest.json'):
        raise ValueError('Consumed activation binding differs')
    for phase in ['original', 'crop']:
        receipt = load_json(prepared / phase / 'control.json')
        if receipt['status'] != 'complete' or receipt['returncode'] != 0 or (receipt['cleanup'] is not None and not receipt['cleanup']['clean']):
            raise ValueError('Worker completion/cleanup is unverified')
        if not m['synthetic'] and (receipt['termination_reason'] is not None or receipt['peak_tree_rss_bytes'] > 3000000000):
            raise ValueError('Production resource enforcement failed')
        if receipt != state['stage_receipts'][1 if phase == 'original' else 2]:
            raise ValueError('Ledger worker receipt differs')
    return dict(status='verified', synthetic=m['synthetic'], fitting_activated=False,
                process_tree_receipts_checked=not m['synthetic'],
                process_tree_sampling_exercised_here=False)


def supervision_check(output):
    """Actual non-model process-tree/RSS/cleanup acceptance in this runtime."""
    subprocess.run([sys.executable, '-B', str(ROOT / 'tests/e2e_scoped_supervision.py'),
                    '--output', str(output)], check=True)


def network_check(rows, receipt_path):
    """One HEAD on a frozen TRAIN media URL; no response body or model processing."""
    if receipt_path.exists():
        raise ValueError('Network receipt exists; preserve it and prepare a fresh run')
    row = next(row for row in rows if row['split'] == 'train' and row['media_url'] is not None)
    url = row['media_url']
    if not url.startswith(MEDIA_PREFIX):
        raise ValueError('Only the pinned public media mirror may be probed')
    started = time.monotonic()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method='HEAD'), timeout=15) as response:
            result = dict(status='passed', http_status=response.status, content_length=response.headers.get('Content-Length'))
    except Exception as error:
        result = dict(status='failed', type=type(error).__name__, reason=str(error))
    result.update(method='HEAD', response_body_read=False, seconds=time.monotonic()-started,
                  real_models_loaded=False, activation_consumed=False)
    write_json(receipt_path, result)
    return result


def fixture(output, scenario):
    output.mkdir(parents=True, exist_ok=False)
    course = output / 'course'
    prepared = course / 'video-clarification/outputs/audit'
    prepared.mkdir(parents=True)
    project = course / 'video-clarification'
    for name in ['scripts/prepare_intent_study.py', 'src/clarify_video/__init__.py',
                 'src/clarify_video/feedback_protocol.py', 'src/clarify_video/metrics.py']:
        target = project / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    historical = frozen_module(project)
    annotations = course / 'highlight_train_release.jsonl'
    annotations.write_text(''.join(json.dumps(dict(qid=i, vid=f'fixture-{i:03}_0.0_20.0', query='synthetic query', duration=20., relevant_windows=[[0., 2.], [16., 18.]])) + '\n' for i in range(410)))
    exclusions = course / 'exclusions.json'
    write_json(exclusions, dict(scope='all_prior_planned_source_groups', source_ids=[], input_sha256={}, independently_verified=True, source_identity_only=True, participant_answers_read=False, final_outcomes_read=False))
    plan = course / 'plan'
    historical.plan(annotations, exclusions, plan)
    manifest = load_json(plan / 'manifest.json')
    rows = [{**{k: r[k] for k in FIELDS - {'media_url'}}, 'media_url': 'synthetic://no-network'} for r in manifest['rows'][:280]]
    if scenario == 'missing_media':
        rows[0]['media_url'] = None
    elif scenario == 'support_failure':
        for row in rows[20:]:
            row['media_url'] = None
    for name in ['forda-study-training.lock', 'forda-pooling-training.lock']:
        path = course / 'time-series-benchmark/outputs' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    memo = course / 'protocol.md'
    memo.write_text('Synthetic process audit; no real execution authority.\n')
    now = datetime.now(timezone.utc)
    hard_stop = datetime.fromtimestamp(time.time()+180, timezone.utc).isoformat()
    m = dict(scope=SCOPE, synthetic=True, fixture_project=str(project), prepared=str(plan), manifest_sha256=digest(plan / 'manifest.json'), rows=rows,
             versions={}, source_sha256={str(Path(__file__)): digest(__file__)}, input_sha256={str(plan / 'manifest.json'): digest(plan / 'manifest.json')},
             protocol_relative='protocol.md', seconds_cap=180, setup_QA_debit_seconds=0, report_reserve_seconds=10,
             source_seconds_cap=1.5 if scenario == 'source_timeout' else 120, min_free_disk_bytes=0,
             per_source_payload_bytes=45000000, total_payload_bytes=9000000000, hard_stop_at=hard_stop, scenario=scenario)
    write_json(prepared / 'manifest.json', m)
    activation = prepared / 'activation.json'
    write_json(activation, dict(authorized=True, scope=SCOPE, manifest_sha256=digest(prepared / 'manifest.json'),
               authorized_at=now.isoformat(), expires_at=hard_stop, seconds_cap=180, cpu_threads=2,
               sampled_memory_bytes=3000000000, user_instruction='Synthetic process fixture only'))
    expired = prepared / 'expired-activation.json'
    write_json(expired, dict(load_json(activation), expires_at=datetime.fromtimestamp(time.time()-1, timezone.utc).isoformat()))
    expiry_refused = False
    try:
        run(prepared, expired, fixture_course=course)
    except ValueError as error:
        if 'Invalid current activation' not in str(error):
            raise
        expiry_refused = True
    if (prepared / 'activation-consumed.json').exists():
        raise ValueError('Expired activation consumed authority')
    ending = run(prepared, activation, fixture_course=course)
    replay_refused = False
    try:
        run(prepared, activation, fixture_course=course)
    except ValueError as error:
        if 'Activation consumed' not in str(error):
            raise
        replay_refused = True
    state = load_json(prepared / 'ledger/state.json')
    import psutil
    alive = False
    for launch_path in prepared.glob('*/launch.json'):
        launch = load_json(launch_path)
        try:
            p = psutil.Process(launch['worker_pid'])
            alive |= abs(p.create_time()-launch['worker_create_time']) < .01 and p.is_running() and p.status() != psutil.STATUS_ZOMBIE
        except psutil.NoSuchProcess:
            pass
    summary = dict(ending, ledger_reconciled=abs(state['heavy_process_wall_seconds_used']-sum(r['wall_seconds'] for r in state['stage_receipts'])) < 1e-6,
                   activation_replay_refused=replay_refused, process_tree_enforcement_exercised=True,
                   activation_expiry_refused=expiry_refused,
                   owned_children_ended=not alive, confirmation_not_inspected=ending.get('screening', {}).get('confirmation_not_inspected', 120))
    write_json(output / 'fixture-summary.json', summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    if len(sys.argv) > 1 and sys.argv[1] == '--worker':
        parser.add_argument('--worker', action='store_true')
        parser.add_argument('--output', type=Path, required=True)
        parser.add_argument('--stop-at', type=float, required=True)
        a = parser.parse_args()
        worker(a.output, a.stop_at)
        return
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('freeze')
    p.add_argument('--output', type=Path, required=True)
    p = sub.add_parser('prepare')
    p.add_argument('--freeze', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--hard-stop', required=True)
    p.add_argument('--seconds-cap', type=int, required=True)
    p.add_argument('--supervision-receipt', type=Path, required=True)
    p = sub.add_parser('run')
    p.add_argument('--prepared', type=Path, required=True)
    p.add_argument('--activation', type=Path, required=True)
    p = sub.add_parser('verify')
    p.add_argument('--prepared', type=Path, required=True)
    p = sub.add_parser('fixture')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--scenario', choices=['complete', 'failure', 'crop_failure', 'hard_exit', 'source_timeout', 'missing_media', 'support_failure', 'ceiling', 'no_episodes', 'monitor_failure', 'watcher_error'], required=True)
    p = sub.add_parser('supervision-check')
    p.add_argument('--output', type=Path, required=True)
    p = sub.add_parser('network-check')
    p.add_argument('--output', type=Path, required=True)
    a = parser.parse_args()
    if a.command == 'freeze':
        freeze(a.output.resolve())
    elif a.command == 'prepare':
        prepare(a.freeze.resolve(), a.output.resolve(), a.hard_stop, a.seconds_cap, a.supervision_receipt.resolve())
    elif a.command == 'run':
        run(a.prepared.resolve(), a.activation.resolve())
    elif a.command == 'verify':
        print(json.dumps(verify_run(a.prepared.resolve()), indent=2))
    elif a.command == 'supervision-check':
        supervision_check(a.output.resolve())
    elif a.command == 'network-check':
        plan_path = ROOT / 'outputs/intent-plan-20261020/manifest.json'
        if digest(plan_path) != PLAN_HASH:
            raise ValueError('Frozen plan differs')
        files = {Path(r['rfilename']).name: r['rfilename'] for r in load_json(ROOT / 'provenance/video_mirror.json')['siblings']}
        output = a.output.resolve()
        output.mkdir(parents=True, exist_ok=False)
        print(json.dumps(network_check(selected_rows(load_json(plan_path), files), output / 'receipt.json'), indent=2))
    else:
        fixture(a.output.resolve(), a.scenario)


if __name__ == '__main__':
    main()
