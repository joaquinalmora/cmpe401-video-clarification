"""M4 execution harness: run the frozen NLQ cohort through supervised model stages.

prepare -> a workspace binding the frozen method manifest, clips directory, tools, sources and ledger.
run     -> single-use activation after an environment probe; per source: verify, prefix, coarse,
           index + per-source plan record, one exhaustive window-media call, three retrievals.
           Writes the nlq_study plan/lock inputs, provenance, costs and an ending receipt.
Design and binding review revisions: docs/nlq-execution-harness-design-20261027.md.
Stage functions are imported unchanged; workers can never open the scorer input or annotations.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
COURSE = ROOT.parent
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
from clarify_video import long_video, scoped_supervision as supervisor  # noqa: E402

DESIGN = ROOT / 'docs/nlq-execution-harness-design-20261027.md'
CEILINGS = dict(prefix=240, coarse=120, media=120, retrieve=120)
SCOUT_CEILING_FRACTION, SAFETY_FACTOR, MAIN_RUN_SECONDS = .6, 1.5, 4 * 3600  # user-fixed before any scout
PREFIX_FILTER = ("fps=30:start_time=0:round=near,trim=end_frame=9000,setpts=N/(30*TB),"
                 "scale=w='if(gte(iw,ih),-2,288)':h='if(gte(iw,ih),288,-2)':flags=bicubic")  # design Amendment A
PREFIX_SHORT_SIDE, PREFIX_PRESET, PREFIX_PIXEL_FORMAT = 288, 'veryfast', 'yuv420p'
POLICIES = {'coarse2': ('coarse', 2), 'uniform2': ('uniform', 2), 'exhaustive3': ('uniform', 3)}
SCENARIOS = ['normal', 'probe-scorer']
DISK_RESERVE = 5_000_000_000


def sha(path):
    """Streaming SHA256: clips can be several GB, and reading one whole would breach the 3 GB tree cap."""
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    supervisor.save(Path(path), value)


def owned(path):
    path = Path(path).resolve()
    if 'Confidential' in path.parts or not path.is_relative_to(ROOT / 'outputs'):
        raise ValueError('Harness workspaces stay under outputs/')
    return path


def bound_sources():
    names = ['scripts/run_nlq_harness.py', 'scripts/nlq_study.py', 'src/clarify_video/nlq_study.py',
             'src/clarify_video/long_video.py', 'src/clarify_video/long_video_index.py',
             'src/clarify_video/long_video_model.py', 'src/clarify_video/studio_model.py',
             'src/clarify_video/scoped_supervision.py', 'scripts/prepare_long_video_frames.py',
             'scripts/prepare_long_video_media.py', 'docs/nlq-execution-harness-design-20261027.md']
    return {str(ROOT / n): sha(ROOT / n) for n in names}


def tools():
    paths = {name: Path(shutil.which(name) or name).resolve(strict=True) for name in ['ffmpeg', 'ffprobe']}
    return {name: dict(path=str(p), sha256=sha(p)) for name, p in paths.items()}


def probe(path, count=False):
    command = ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
               'stream=width,height,start_time,duration,r_frame_rate,nb_read_packets:stream_side_data=rotation',
               '-of', 'json', str(path)]
    if count:
        command.insert(1, '-count_packets')
    stream = json.loads(subprocess.run(command, capture_output=True, text=True, check=True, timeout=60).stdout)['streams'][0]
    return dict(width=stream['width'], height=stream['height'], start_time=float(stream.get('start_time', 0)),
                duration=float(stream['duration']), frame_rate=stream['r_frame_rate'],
                rotation=next((s.get('rotation') for s in stream.get('side_data_list', [])), None),
                **({'frames': int(stream['nb_read_packets'])} if count else {}))


# ---------------------------------------------------------------- prepare

def prepare(args):
    prepared = Path(args.prepared).resolve()
    freeze = read(prepared / 'freeze.json')
    if freeze['status'] != 'eligible_cohort_frozen':
        raise ValueError('A frozen eligible NLQ cohort is required')
    manifest = read(prepared / 'method-manifest.json')
    if sha(prepared / 'method-manifest.json') != freeze['method_manifest_sha256']:
        raise ValueError('Method manifest differs from its freeze')
    if args.mode == 'live' and args.scenario != 'normal':
        raise ValueError('Failure scenarios are synthetic-only')
    rows = manifest['rows'][:args.scout] if args.scout else manifest['rows']
    output = owned(args.output)
    output.mkdir(parents=True, exist_ok=False)
    checkpoint = (sha(ROOT / 'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt')
                  if args.mode == 'live' else 'b' * 64)
    gross = min(args.gross_seconds, MAIN_RUN_SECONDS)
    value = dict(scope='nlq-execution-harness-v1', mode=args.mode, scenario=args.scenario, scout=bool(args.scout),
                 prepared=str(prepared), freeze_sha256=sha(prepared / 'freeze.json'),
                 method_manifest_sha256=freeze['method_manifest_sha256'], clips=str(Path(args.clips).resolve()),
                 eligible_sources=len(manifest['rows']),
                 rows=[dict(number=i, source_id=r['source_id'], clip_uid=r['clip_uid'], query=r['query']) for i, r in enumerate(rows)],
                 denied_paths=[str(prepared), str(Path(args.annotations).resolve())] if args.annotations else [str(prepared)],
                 checkpoint_sha256=checkpoint, ceilings=CEILINGS, gross_seconds=gross, main_run_seconds=MAIN_RUN_SECONDS,
                 prefix_filter=PREFIX_FILTER, tools=tools(), python=dict(path=sys.executable, version=sys.version.split()[0]),
                 source_sha256=bound_sources(), created=datetime.now(timezone.utc).isoformat())
    write(output / 'manifest.json', value)
    (output / 'ledger').mkdir()
    write(output / 'ledger/plan.json', dict(research_memo=str(DESIGN.relative_to(COURSE)), research_memo_sha256=sha(DESIGN),
          session_max_seconds=max(CEILINGS.values()), aggregate_heavy_process_wall_seconds=gross,
          sampled_process_tree_memory_bytes=3_000_000_000, cpu_threads=2))
    write(output / 'ledger/state.json', dict(status='idle', active_stage=None, plan_sha256=sha(output / 'ledger/plan.json'),
          heavy_process_wall_seconds_used=0., stage_receipts=[]))
    print(json.dumps(dict(status='prepared', workspace=str(output), sources=len(rows), gross_seconds=gross)))


# ---------------------------------------------------------------- run

def environment_probe(m):
    """Mechanical pre-stage checks; failing here stops the run before any stage starts."""
    problems = []
    for name, tool in m['tools'].items():
        found = shutil.which(name)
        if not found or str(Path(found).resolve()) != tool['path'] or sha(tool['path']) != tool['sha256']:
            problems.append('tool %s missing or changed' % name)
    for path, expected in m['source_sha256'].items():
        if sha(path) != expected:
            problems.append('bound source changed: ' + path)
    if sys.version.split()[0] != m['python']['version']:
        problems.append('interpreter version changed')
    if shutil.disk_usage(ROOT).free < DISK_RESERVE:
        problems.append('free disk below reserve')
    if sha(Path(m['prepared']) / 'freeze.json') != m['freeze_sha256']:
        problems.append('cohort freeze changed')
    return problems


class PreLaunchRefusal(Exception):
    """run_stage refused before launching a worker (bound protocol/source drift): nothing started."""


def stage(workspace, m, directory, kind, job):
    """One supervised worker; the ledger caps it at its ceiling and the remaining gross budget."""
    recipe = dict(qa=m['mode'] == 'synthetic', worker_script=str(Path(__file__).resolve()), source_sha256=m['source_sha256'],
                  workspace=str(workspace), manifest_sha256=sha(workspace / 'manifest.json'), kind=kind, job=job)
    try:
        return supervisor.run_stage(directory, recipe, m['ceilings'][kind], sys.executable, COURSE, workspace / 'ledger')
    except ValueError as error:  # run_stage raises only before launch; after launch it returns a receipt
        raise PreLaunchRefusal(str(error)) from error


def cap_hit(receipt, kind, m):
    """The gross budget, not the stage ceiling, ended this stage: the run stops after it."""
    return receipt['termination_reason'] == 'timeout' and receipt['limits']['window_seconds'] < m['ceilings'][kind]


def label(receipt, kind, m):
    return 'gross cap reached' if cap_hit(receipt, kind, m) else receipt['termination_reason']


def remaining(workspace, m):
    return m['gross_seconds'] - read(workspace / 'ledger/state.json')['heavy_process_wall_seconds_used']


def worker_error(directory):
    lines = (Path(directory) / 'worker.log').read_text().strip().splitlines() if (Path(directory) / 'worker.log').exists() else []
    return lines[-1] if lines else 'no worker output'


def run(args):
    workspace = owned(args.workspace)
    m = read(workspace / 'manifest.json')
    if (workspace / 'activation.json').exists():
        raise SystemExit('This workspace\'s activation is already consumed; prepare a new workspace')
    problems = environment_probe(m)
    if problems:
        write(workspace / 'ending.json', dict(status='environment_probe_failed', problems=problems, stages_started=0))
        raise SystemExit('Environment probe failed: ' + '; '.join(problems))
    with (workspace / 'activation.json').open('x') as stream:
        stream.write(json.dumps(dict(activated=datetime.now(timezone.utc).isoformat())) + '\n')
    (workspace / 'feature-cache').mkdir()
    events, records, sources, stopped = [], [], [], None

    def event(row, name):
        events.append(dict(source_id=row['source_id'], event=name, at=time.time()))

    try:
        execute(workspace, m, events, records, sources, event)
    except PreLaunchRefusal as refusal:
        # The refused stage never started: completed stages keep their results, the rest are unattempted.
        current = sources[-1]
        current.setdefault('media', dict(status='unattempted'))
        if current['media']['status'] == 'acquired':
            current.setdefault('coarse', dict(status='unattempted'))
            current.setdefault('windows', {str(w): dict(status='unattempted') for w in range(3)})
        sources += [dict(source_id=row['source_id'], stages={}, media=dict(status='unattempted'))
                    for row in m['rows'][len(sources):]]
        finish(workspace, m, sources, records, events, 'pre_launch_refusal')
        raise SystemExit('Supervisor refused a stage before launch: %s' % refusal)


def execute(workspace, m, events, records, sources, event):
    stopped = None
    for row in m['rows']:
        directory = workspace / 'sources' / ('%03d' % row['number'])
        entry = dict(source_id=row['source_id'], directory=str(directory.relative_to(workspace)), stages={})
        sources.append(entry)
        if stopped or remaining(workspace, m) <= 1:
            stopped = stopped or 'gross_cap'
            entry['media'] = dict(status='unattempted')
            continue
        directory.mkdir(parents=True)
        began = time.monotonic()
        clip = Path(m['clips']) / (row['clip_uid'] + '.mp4')
        if not clip.exists():
            entry['media'] = dict(status='failed', stage='acquisition', reason='clip file absent')
            continue
        try:
            source_probe = probe(clip)
        except (subprocess.CalledProcessError, KeyError, ValueError) as error:
            entry['media'] = dict(status='failed', stage='decode', reason='probe failed: %s' % type(error).__name__)
            continue
        entry['verify'] = dict(clip_sha256=sha(clip), bytes=clip.stat().st_size, probe=source_probe,
                               seconds=time.monotonic() - began)
        if source_probe['duration'] < 300:
            entry['media'] = dict(status='failed', stage='decoded_duration_short',
                                  reason='decoded duration %.3f s' % source_probe['duration'])
            continue
        event(row, 'prefix')
        receipt = stage(workspace, m, directory / 'prefix', 'prefix', dict(clip=str(clip), clip_sha256=entry['verify']['clip_sha256'],
                                                                           source_probe=source_probe))
        entry['stages']['prefix'] = receipt
        if receipt['status'] != 'complete':
            entry['media'] = dict(status='failed', stage='decode', reason='prefix %s: %s' % (
                label(receipt, 'prefix', m), worker_error(directory / 'prefix')))
            stopped = 'gross_cap' if cap_hit(receipt, 'prefix', m) or remaining(workspace, m) <= 1 else None
            continue
        prefix = read(directory / 'prefix/result.json')
        entry['media'] = dict(status='acquired', video_sha256=prefix['sha256'])
        if stopped or remaining(workspace, m) <= 1:
            stopped, entry['coarse'] = 'gross_cap', dict(status='unattempted')
            entry['windows'] = {str(w): dict(status='unattempted') for w in range(3)}
            continue
        event(row, 'coarse')
        receipt = stage(workspace, m, directory / 'coarse', 'coarse', dict(prefix=prefix['path'], source_id=row['source_id'], query=row['query']))
        entry['stages']['coarse'] = receipt
        if receipt['status'] == 'complete':
            features = read(read(directory / 'coarse/result.json')['features_path'])
            from clarify_video.long_video_index import score
            index = score(features)
            write(directory / 'index.json', index)
            entry['coarse'] = dict(status='complete', encoder_sha256=features['encoder_sha256'],
                                   relevance=[e['relevance'] for e in index['index']['entries']])
        else:
            entry['coarse'] = dict(status='failed', reason='coarse %s: %s' % (label(receipt, 'coarse', m), worker_error(directory / 'coarse')))
            stopped = 'gross_cap' if cap_hit(receipt, 'coarse', m) else None
        windows = plan_record(m, row, prefix['sha256'], entry['coarse'])
        write(directory / 'plan-record.json', windows)
        records.append(dict(source_id=row['source_id'], windows=windows, sha256=sha(directory / 'plan-record.json')))
        event(row, 'plan-record')
        run_windows(workspace, m, row, directory, prefix, entry, event, stopped)
        if remaining(workspace, m) <= 1 or any(cap_hit(r, 'media' if n == 'media' else 'retrieve', m)
                                               for n, r in entry['stages'].items() if n == 'media' or n.startswith('retrieve')):
            stopped = 'gross_cap'
    finish(workspace, m, sources, records, events, stopped or 'complete')


def plan_record(m, row, prefix_sha, coarse):
    """Window selection for all three policies, fixed before any of this source's windows run."""
    selected = {}
    for name, (method, budget) in POLICIES.items():
        if method == 'coarse' and coarse['status'] != 'complete':
            selected[name] = None
            continue
        request = dict(source_id=row['source_id'], video_sha256=prefix_sha, duration=300, query=row['query'],
                       checkpoint_sha256=m['checkpoint_sha256'], method=method, call_budget=budget)
        if method == 'coarse':
            request['coarse_index'] = dict(scope='long-video-coarse-relevance-v1', source_id=row['source_id'],
                video_sha256=prefix_sha, duration=300, query_sha256=hashlib.sha256(row['query'].encode()).hexdigest(),
                encoder_sha256=coarse['encoder_sha256'], recipe=long_video.RECIPE,
                entries=[dict(window_id=i, relevance=r) for i, r in enumerate(coarse['relevance'])])
        selected[name] = [r['window_id'] for r in long_video.plan(request)['state']['requests']]
    return selected


def run_windows(workspace, m, row, directory, prefix, entry, event, stopped):
    """One exhaustive-trace media call, then one retrieval per window; failures are recorded, never retried."""
    results = entry['windows'] = {str(w): dict(status='unattempted') for w in range(3)}  # updated as each window ends
    if stopped or remaining(workspace, m) <= 1:
        return
    trace = long_video.plan(dict(source_id=row['source_id'], video_sha256=prefix['sha256'], duration=300,
                                 query=row['query'], checkpoint_sha256=m['checkpoint_sha256'], method='uniform', call_budget=3))
    write(directory / 'exhaustive-trace.json', trace)
    event(row, 'media')
    receipt = stage(workspace, m, directory / 'media', 'media', dict(prefix=prefix['path'], trace=str(directory / 'exhaustive-trace.json')))
    entry['stages']['media'] = receipt
    if receipt['status'] != 'complete':
        reason = 'window media %s: %s' % (label(receipt, 'media', m), worker_error(directory / 'media'))
        results.update({str(w): dict(status='failed', reason=reason) for w in range(3)})
        return
    media = read(directory / 'media/windows/manifest.json')
    for window in media['windows']:
        key = str(window['window_id'])
        if window['status'] != 'prepared':
            results[key] = dict(status='failed', reason='window media not prepared after an earlier failure')
            continue
        if remaining(workspace, m) <= 1 or any(cap_hit(r, 'retrieve', m) for n, r in entry['stages'].items() if n.startswith('retrieve')):
            results[key] = dict(status='unattempted')
            continue
        length = window['region'][1] - window['region'][0]
        request = dict(backend='moment_detr' if m['mode'] == 'live' else 'synthetic_long_window', operation='initial',
                       query=row['query'], duration=length, media_path=window['path'], video_sha256=window['sha256'],
                       checkpoint_sha256=m['checkpoint_sha256'], region=[0, length],
                       cache_directory=str(workspace / 'feature-cache'), fixture_scenario='normal', fixture_delay=.2)
        name = 'retrieve-' + key
        event(row, name)
        receipt = stage(workspace, m, directory / name, 'retrieve', dict(request=request))
        entry['stages'][name] = receipt
        if receipt['status'] == 'complete':
            candidates = read(directory / name / 'result.json')['prediction']['candidates']
            results[key] = dict(status='complete', candidates=[{k: c[k] for k in ['start', 'end', 'score']} for c in candidates])
        else:
            results[key] = dict(status='failed', reason='retrieve %s: %s' % (label(receipt, 'retrieve', m), worker_error(directory / name)))


def finish(workspace, m, sources, records, events, status):
    plan_input = dict(checkpoint_sha256=m['checkpoint_sha256'], sources={
        s['source_id']: dict(media=s['media']) | ({'coarse': s['coarse']} if s['media']['status'] == 'acquired' else {})
        for s in sources})
    lock_input = dict(windows={s['source_id']: s.get('windows', {}) for s in sources})
    write(workspace / 'sources.json', sources)
    write(workspace / 'events.json', events)
    write(workspace / 'plan-records.json', records)
    write(workspace / 'costs.json', costs(m, sources, {r['source_id']: r['windows'] for r in records}))
    if not m['scout']:  # the study path requires every eligible source
        write(workspace / 'plan-input.json', plan_input)
        write(workspace / 'lock-input.json', lock_input)
    write(workspace / 'ending.json', dict(status=status, scout=m['scout'], sources_attempted=sum(
        s['media']['status'] != 'unattempted' for s in sources), finished=datetime.now(timezone.utc).isoformat(),
        ledger=read(workspace / 'ledger/state.json')['heavy_process_wall_seconds_used']))
    print(json.dumps(dict(status=status, sources=len(sources))))


def costs(m, sources, selections):
    """Physical stage records, shared preparation once, and per-policy logical cost including failures."""
    physical, logical = [], {p: dict(seconds=0., coarse_seconds=0., fine_calls=0, failed_seconds=0.) for p in POLICIES}
    common, per_source = 0., []
    for s in sources:
        total = s.get('verify', {}).get('seconds', 0.)
        shared = total
        for name, receipt in s['stages'].items():
            physical.append(dict(source_id=s['source_id'], stage=name, status=receipt['status'],
                                 wall_seconds=receipt['wall_seconds'], peak_rss_bytes=receipt['peak_tree_rss_bytes']))
            total += receipt['wall_seconds']
            if name == 'prefix':
                shared += receipt['wall_seconds']
        common += shared
        per_source.append(total)
        media = s['stages'].get('media')
        media_share = {w: (media['wall_seconds'] * seconds / 360 if media else 0.) for w, seconds in [(0, 150), (1, 150), (2, 60)]}
        for policy in POLICIES:
            windows = (selections.get(s['source_id']) or {}).get(policy) or []  # the locked per-source plan record
            if policy == 'coarse2':
                coarse = s['stages'].get('coarse')
                if coarse:
                    logical[policy]['coarse_seconds'] += coarse['wall_seconds']
                    logical[policy]['seconds'] += coarse['wall_seconds']
                    if coarse['status'] != 'complete':
                        logical[policy]['failed_seconds'] += coarse['wall_seconds']
            logical[policy]['seconds'] += shared
            for w in windows:
                retrieve = s['stages'].get('retrieve-%d' % w)
                cost = media_share[w] + (retrieve['wall_seconds'] if retrieve else 0.)
                logical[policy]['seconds'] += cost
                logical[policy]['fine_calls'] += retrieve is not None
                if retrieve and retrieve['status'] != 'complete' or media and media['status'] != 'complete':
                    logical[policy]['failed_seconds'] += cost
    attempted = [t for t, s in zip(per_source, sources) if s['media']['status'] != 'unattempted']
    worst = max(attempted, default=0.)
    rest = m['eligible_sources'] - len(attempted)
    ceilings = [r['wall_seconds'] / m['ceilings']['retrieve' if r['stage'].startswith('retrieve') else r['stage']] for r in physical]
    projection = dict(max_source_seconds=worst, remaining_sources=rest, safety_factor=SAFETY_FACTOR,
                      projected_seconds=worst * rest * SAFETY_FACTOR, main_run_seconds=m['main_run_seconds'],
                      max_stage_ceiling_fraction=max(ceilings, default=0.), ceiling_fraction_limit=SCOUT_CEILING_FRACTION,
                      feasible=worst * rest * SAFETY_FACTOR <= m['main_run_seconds'] and max(ceilings, default=0.) <= SCOUT_CEILING_FRACTION
                      and all(r['status'] == 'complete' or r['stage'] == 'coarse' for r in physical))
    return dict(physical=dict(stages=physical, total_seconds=sum(r['wall_seconds'] for r in physical)),
                common_preparation_seconds=common, logical=logical,
                media_apportionment='window media wall time apportioned by window-seconds (150/150/60 of 360); reconstructed',
                scout_projection=projection)


# ---------------------------------------------------------------- worker

def worker(args):
    directory = owned(args.output)
    config = read(directory / 'config.json')
    workspace = owned(config['workspace'])
    m = read(workspace / 'manifest.json')
    if sha(workspace / 'manifest.json') != config['manifest_sha256']:
        raise ValueError('Workspace manifest changed after launch')
    denied = [Path(p).resolve() for p in m['denied_paths']]
    blocked = {'torch', 'numpy', 'scipy', 'tensorflow', 'transformers', 'clip', 'jax', 'sklearn'}

    def boundary(event, values):
        if event in ['socket.connect', 'socket.bind']:
            raise PermissionError('Harness workers have no network')
        if event == 'import' and m['mode'] == 'synthetic' and values[0].split('.')[0] in blocked:
            raise PermissionError('Synthetic workers forbid ML libraries')
        if event == 'open' and isinstance(values[0], (str, bytes, os.PathLike)):
            path = Path(os.fsdecode(values[0])).resolve()
            if 'Confidential' in path.parts or any(path == d or path.is_relative_to(d) for d in denied):
                raise PermissionError('Denied: scorer input and annotations are unavailable to workers')
    sys.addaudithook(boundary)
    job, kind = config['job'], config['kind']
    if m['scenario'] == 'probe-scorer' and kind == 'coarse':
        (Path(m['prepared']) / 'scorer-input.json').read_bytes()
    if kind == 'prefix':
        prefix_stage(directory, job, m)
    elif kind == 'coarse':
        from clarify_video.long_video_model import coarse
        coarse(Path(job['prefix']), job['source_id'], job['query'], directory, args.stop_at, m['mode'])
    elif kind == 'media':
        from prepare_long_video_media import prepare as prepare_media
        manifest = prepare_media(Path(job['trace']), Path(job['prefix']), directory / 'windows', min(90, args.stop_at - time.time()))
        write(directory / 'result.json', dict(status=manifest['status'], manifest_sha256=sha(directory / 'windows/manifest.json'),
                                              real_model_calls=0))
    else:
        from clarify_video.long_video_model import retrieve
        retrieve(job['request'], directory, args.stop_at, m['mode'])


def prefix_stage(directory, job, m):
    clip = Path(job['clip'])
    if sha(clip) != job['clip_sha256']:
        raise ValueError('Clip bytes changed after verification')
    output = directory / 'prefix.mp4'
    command = ['ffmpeg', '-v', 'error', '-nostdin', '-threads', '1', '-i', str(clip), '-map', '0:v:0', '-vf', m['prefix_filter'],
               '-an', '-fps_mode', 'passthrough', '-c:v', 'libx264', '-preset', PREFIX_PRESET, '-crf', '18', '-pix_fmt', PREFIX_PIXEL_FORMAT,
               '-threads', '1', '-filter_threads', '1', '-movflags', '+faststart', str(output)]
    subprocess.run(command, check=True, capture_output=True)
    result = probe(output, count=True)
    if (result['frames'] != 9000 or abs(result['duration'] - 300) > 1e-6 or result['start_time'] != 0 or
            min(result['width'], result['height']) != PREFIX_SHORT_SIDE or output.stat().st_size >= 200_000_000):
        raise ValueError('Prefix is not an exact 9000-frame %dp CFR30 derivative: %s' % (PREFIX_SHORT_SIDE, result))
    write(directory / 'result.json', dict(status='complete', path=str(output), sha256=sha(output), bytes=output.stat().st_size,
          frames=result['frames'], first_pts=result['start_time'], duration=round(result['duration'], 6),
          width=result['width'], height=result['height'], short_side=PREFIX_SHORT_SIDE, preset=PREFIX_PRESET,
          pixel_format=PREFIX_PIXEL_FORMAT, crf=18, source_probe=job['source_probe'], command=command,
          tools=m['tools'], real_model_calls=0))


def main():
    if '--worker' in sys.argv:
        parser = argparse.ArgumentParser()
        parser.add_argument('--worker', action='store_true')
        parser.add_argument('--output', required=True)
        parser.add_argument('--stop-at', type=float, required=True)
        worker(parser.parse_args())
        return
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    command = commands.add_parser('prepare')
    command.add_argument('--prepared', required=True)
    command.add_argument('--clips', required=True)
    command.add_argument('--mode', choices=['synthetic', 'live'], required=True)
    command.add_argument('--output', required=True)
    command.add_argument('--scout', type=int)
    command.add_argument('--gross-seconds', type=float, default=MAIN_RUN_SECONDS)
    command.add_argument('--scenario', choices=SCENARIOS, default='normal')
    command.add_argument('--annotations', help='downloaded annotation file to deny to workers')
    command = commands.add_parser('run')
    command.add_argument('--workspace', required=True)
    args = parser.parse_args()
    {'prepare': prepare, 'run': run}[args.command](args)


if __name__ == '__main__':
    main()
