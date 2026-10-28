"""Access-independent M4 study path: NLQ screening, policy pools and locked scoring.

Implements the reviewed proposal in docs/long-video-natural-study-proposal-20261027.md
over the public NLQ annotation schema. No media, model, credential or network use.
Targets are read only by screening and by the scorer, never by planning or pools.
"""
import hashlib
import json
import math
import platform
import random

from . import long_video
from .metrics import temporal_iou

SCOPE = 'nlq-prefix-pool-study-v1'
NAMESPACE = 'CMPE401-M4-v1/'
POOL_SOURCES, MIN_ELIGIBLE, PREFIX = 100, 30, 300
MAPPING_TOLERANCE = 1 / 30  # one canonical frame at 30 FPS
WINDOWS = [[0, 150], [120, 270], [240, 300]]
POLICIES = {'coarse2': ('coarse', 2), 'uniform2': ('uniform', 2), 'exhaustive3': ('uniform', 3)}
THRESHOLDS = {'iou_0_3': .3, 'iou_0_5': .5, 'iou_0_7': .7}
BOOTSTRAP_SEED, BOOTSTRAP_RESAMPLES = 40120261027, 10000
DISPOSITIONS = ['missing_clip', 'missing_query', 'empty_query', 'query_too_long', 'query_over_token_limit',
                'clip_too_short', 'invalid_annotation', 'inconsistent_mapping', 'target_outside_prefix', 'eligible']
TOKEN_LIMIT = 30  # CLIP BPE content tokens accepted by long_video_model's frozen text recipe
MEDIA_FAILURES = ['acquisition', 'decode', 'decoded_duration_short']


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def sha(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def order_key(kind, identity):
    return hashlib.sha256((NAMESPACE + kind + '/' + identity).encode()).hexdigest()


def _finite(value):
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def _groups(release):
    """Group clips by canonical video_uid; duplicate video entries are joined, not replaced."""
    if not isinstance(release.get('videos'), list):
        raise ValueError('NLQ release must contain a videos list')
    groups = {}
    for video in release['videos']:
        uid = video['video_uid']
        if not isinstance(uid, str) or not uid.strip():
            raise ValueError('Nonempty video_uid required')
        if video['split'] != 'val':
            raise ValueError('Only the official validation split is permitted')
        groups.setdefault(uid, []).extend(video['clips'])
    return groups


def _screen(source_id, clips, count_tokens):
    row = dict(source_id=source_id, clip_uid=None, query_id=None, disposition=None)
    if not clips:
        return row | dict(disposition='missing_clip'), None
    clip = min(clips, key=lambda c: order_key('clip', c['clip_uid']))
    row['clip_uid'] = clip['clip_uid']
    queries = {annotation['annotation_uid'] + '/' + str(i): q
               for annotation in clip['annotations'] for i, q in enumerate(annotation['language_queries'])}
    if not queries:
        return row | dict(disposition='missing_query'), None
    row['query_id'] = min(queries, key=lambda k: order_key('query', k))
    q = queries[row['query_id']]
    text = q.get('query')
    if not isinstance(text, str) or not text.strip():
        return row | dict(disposition='empty_query'), None
    if len(text) > 500:  # long_video coordinator query limit
        return row | dict(disposition='query_too_long'), None
    if count_tokens(text) > TOKEN_LIMIT:  # no truncation and no replacement query
        return row | dict(disposition='query_over_token_limit'), None
    bounds = [clip[k] for k in ['clip_start_sec', 'clip_end_sec', 'video_start_sec', 'video_end_sec']]
    target = [q.get(k) for k in ['clip_start_sec', 'clip_end_sec', 'video_start_sec', 'video_end_sec']]
    if not all(map(_finite, bounds)):
        return row | dict(disposition='invalid_annotation'), None
    if clip['clip_end_sec'] - clip['clip_start_sec'] < PREFIX:
        return row | dict(disposition='clip_too_short'), None
    if not all(map(_finite, target)) or not 0 <= target[0] < target[1] <= clip['clip_end_sec']:
        return row | dict(disposition='invalid_annotation'), None
    # Clip coordinates must start at zero and agree with the canonical-video mapping.
    if (clip['clip_start_sec'] != 0 or
            abs((clip['video_end_sec'] - clip['video_start_sec']) - clip['clip_end_sec']) > MAPPING_TOLERANCE or
            any(abs(target[i + 2] - clip['video_start_sec'] - target[i]) > MAPPING_TOLERANCE for i in [0, 1])):
        return row | dict(disposition='inconsistent_mapping'), None
    if target[1] > PREFIX:
        return row | dict(disposition='target_outside_prefix'), None
    return row | dict(disposition='eligible'), dict(query=text, target=target[:2])


FIELDS = dict(
    video=['video_uid', 'clips', 'split'],
    clip=['clip_uid', 'video_start_sec', 'video_end_sec', 'clip_start_sec', 'clip_end_sec', 'source_clip_uid',
          'annotations'],
    annotation=['annotation_uid', 'language_queries'],
    query=['clip_start_sec', 'clip_end_sec', 'video_start_sec', 'video_end_sec', 'query', 'template'])


def schema_report(release, annotation_sha256, count_tokens):
    """Aggregate pre-freeze structure check; emits counts only, never identities, text or targets."""
    present = {level: dict.fromkeys(fields, 0) for level, fields in FIELDS.items()}
    counts = dict(videos=0, clips=0, annotations=0, queries=0, clip_start_nonzero=0, clips_at_least_prefix=0,
                  clip_mapping_residual_over_tolerance=0, query_mapping_residual_over_tolerance=0,
                  blank_or_missing_query_text=0, nonfinite_query_timestamps=0,
                  duplicate_annotation_uids_within_clip=0, videos_missing_split=0, queries_over_token_limit=0)
    splits = {}

    def seen(level, value):
        for field in FIELDS[level]:
            present[level][field] += field in value

    for video in release['videos']:
        counts['videos'] += 1
        seen('video', video)
        splits[str(video.get('split'))] = splits.get(str(video.get('split')), 0) + 1
        counts['videos_missing_split'] += 'split' not in video
        for clip in video.get('clips', []):
            counts['clips'] += 1
            seen('clip', clip)
            bounds = [clip.get(k) for k in ['clip_start_sec', 'clip_end_sec', 'video_start_sec', 'video_end_sec']]
            if all(map(_finite, bounds)):
                counts['clip_start_nonzero'] += bounds[0] != 0
                counts['clips_at_least_prefix'] += bounds[1] - bounds[0] >= PREFIX
                counts['clip_mapping_residual_over_tolerance'] += abs(
                    (bounds[3] - bounds[2]) - (bounds[1] - bounds[0])) > MAPPING_TOLERANCE
            uids = [a.get('annotation_uid') for a in clip.get('annotations', [])]
            counts['duplicate_annotation_uids_within_clip'] += len(uids) - len(set(uids))
            for annotation in clip.get('annotations', []):
                counts['annotations'] += 1
                seen('annotation', annotation)
                for q in annotation.get('language_queries', []):
                    counts['queries'] += 1
                    seen('query', q)
                    text = q.get('query')
                    counts['blank_or_missing_query_text'] += not isinstance(text, str) or not text.strip()
                    if isinstance(text, str) and text.strip():
                        counts['queries_over_token_limit'] += count_tokens(text) > TOKEN_LIMIT
                    times = [q.get(k) for k in ['clip_start_sec', 'clip_end_sec', 'video_start_sec', 'video_end_sec']]
                    if not all(map(_finite, times)) or not all(map(_finite, bounds)):
                        counts['nonfinite_query_timestamps'] += 1
                    elif any(abs(times[i + 2] - bounds[2] - (times[i] - bounds[0])) > MAPPING_TOLERANCE for i in [0, 1]):
                        counts['query_mapping_residual_over_tolerance'] += 1
    return dict(scope=SCOPE + '/schema-report', annotation_sha256=annotation_sha256,
                release_version=release.get('version'), top_level_keys=sorted(release), splits=splits,
                mapping_tolerance_seconds=MAPPING_TOLERANCE, token_limit=TOKEN_LIMIT, field_presence=present, **counts)


def prepare(release, annotation_sha256, release_label, excluded, count_tokens, tokenizer_identity):
    """Freeze 100 sources by identity hash, screen them and split method/scorer inputs."""
    if not isinstance(release_label, str) or not release_label.strip():
        raise ValueError('Pinned release label required')
    groups = _groups(release)
    excluded = sorted(set(excluded))
    permissible = sorted(set(groups) - set(excluded), key=lambda v: order_key('source', v))
    freeze = dict(scope=SCOPE, release_label=release_label, release_version=release.get('version'),
                  annotation_sha256=annotation_sha256, exclusions_sha256=sha(excluded),
                  exclusions=len(excluded), exclusions_matched=len(set(excluded) & set(groups)),
                  universe_sources=len(groups), permissible_sources=len(permissible),
                  tokenizer=tokenizer_identity | dict(token_limit=TOKEN_LIMIT))
    if len(permissible) < POOL_SOURCES:
        return dict(freeze=freeze | dict(status='closed_unsupported_universe'))
    screened = [_screen(source, groups[source], count_tokens) for source in permissible[:POOL_SOURCES]]
    rows = [row for row, _ in screened]
    counts = {d: sum(r['disposition'] == d for r in rows) for d in DISPOSITIONS}
    screening = dict(scope=SCOPE, rows=rows)
    freeze |= dict(disposition_counts=counts, screening_sha256=sha(screening))
    if counts['eligible'] < MIN_ELIGIBLE:
        return dict(freeze=freeze | dict(status='closed_insufficient_eligible'), screening=screening)
    eligible = [(row, private) for row, private in screened if private]
    manifest = dict(scope=SCOPE, prefix=[0, PREFIX], rows=[
        dict(source_id=r['source_id'], clip_uid=r['clip_uid'], query_id=r['query_id'],
             query=p['query'], prefix=[0, PREFIX]) for r, p in eligible])
    scorer = dict(scope=SCOPE, rows=[dict(source_id=r['source_id'], query_id=r['query_id'], target=p['target'])
                                     for r, p in eligible])
    return dict(freeze=freeze | dict(status='eligible_cohort_frozen'), screening=screening,
                manifest=manifest, scorer=scorer)


def _request(row, checkpoint, media, method, budget, coarse=None):
    request = dict(source_id=row['source_id'], video_sha256=media['video_sha256'], duration=PREFIX,
                   query=row['query'], checkpoint_sha256=checkpoint, method=method, call_budget=budget)
    if method == 'coarse':
        request['coarse_index'] = dict(
            scope='long-video-coarse-relevance-v1', source_id=row['source_id'],
            video_sha256=media['video_sha256'], duration=PREFIX,
            query_sha256=hashlib.sha256(row['query'].encode()).hexdigest(),
            encoder_sha256=coarse['encoder_sha256'], recipe=long_video.RECIPE,
            entries=[dict(window_id=i, relevance=r) for i, r in enumerate(coarse['relevance'])])
    return request


def _exact(value, fields, label):
    if not isinstance(value, dict) or set(value) != set(fields):
        raise ValueError('Exact %s fields required: %s' % (label, ', '.join(sorted(fields))))


def _validate_plan_entry(entry):
    media = entry['media'] if isinstance(entry, dict) else None
    status = media.get('status') if isinstance(media, dict) else None
    if status == 'acquired':
        _exact(entry, {'media', 'coarse'}, 'source')
        _exact(media, {'status', 'video_sha256'}, 'media')
        coarse = entry['coarse']
        _exact(coarse, {'complete': {'status', 'encoder_sha256', 'relevance'}, 'failed': {'status', 'reason'},
                        'unattempted': {'status'}}.get(coarse.get('status'), {'status'}), 'coarse')
        if coarse['status'] not in ['complete', 'failed', 'unattempted']:
            raise ValueError('Coarse status must be complete, failed or unattempted')
    elif status in ['failed', 'unattempted']:
        _exact(entry, {'media'}, 'source')
        _exact(media, {'status', 'stage', 'reason'} if status == 'failed' else {'status'}, 'media')
        if status == 'failed' and media['stage'] not in MEDIA_FAILURES:
            raise ValueError('Media failure stage must be one of ' + ', '.join(MEDIA_FAILURES))
    else:
        raise ValueError('Media must be acquired, failed or unattempted')


def plan(manifest, freeze_sha256, inputs):
    """Lock every policy's window selection from media identity and coarse relevance only."""
    _exact(inputs, {'checkpoint_sha256', 'sources'}, 'plan input')
    sources = inputs['sources']
    if set(sources) != {r['source_id'] for r in manifest['rows']}:
        raise ValueError('Plan input must cover exactly the frozen eligible sources')
    rows = []
    for row in manifest['rows']:
        entry = sources[row['source_id']]
        _validate_plan_entry(entry)
        media = entry['media']
        if media['status'] != 'acquired':
            state = dict(status=media['status']) | ({'reason': media['stage'] + ': ' + media['reason']}
                                                     if media['status'] == 'failed' else {})
            rows.append(dict(source_id=row['source_id'], status=media['status'], physical_windows=[],
                             policies={p: state for p in POLICIES}))
            continue
        policies = {}
        for name, (method, budget) in POLICIES.items():
            if method == 'coarse' and entry['coarse']['status'] != 'complete':
                policies[name] = dict(status=entry['coarse']['status'], coarse_attempted=entry['coarse']['status'] == 'failed')
                if entry['coarse']['status'] == 'failed':
                    policies[name]['reason'] = 'coarse: ' + entry['coarse']['reason']
                continue
            request = _request(row, inputs['checkpoint_sha256'], media, method, budget, entry.get('coarse'))
            trace = long_video.plan(request)
            policies[name] = dict(status='planned', windows=[r['window_id'] for r in trace['state']['requests']],
                                  request=request)
        physical = sorted({w for p in policies.values() for w in p.get('windows', [])})
        rows.append(dict(source_id=row['source_id'], status='planned', physical_windows=physical, policies=policies))
    return dict(scope=SCOPE, freeze_sha256=freeze_sha256, rows=rows)


def _pool(request, results):
    """Any failed window fails the policy; otherwise any unattempted window leaves it unattempted."""
    trace = long_video.plan(request)
    selected = [r['window_id'] for r in trace['state']['requests']]
    attempted = [w for w in selected if results[w]['status'] != 'unattempted']
    charged = dict(coarse_attempted=request['method'] == 'coarse', attempted_windows=attempted)
    failed = [w for w in selected if results[w]['status'] == 'failed']
    if failed:
        return dict(status='failed', windows=selected, reason='; '.join(
            'window %d: %s' % (w, results[w]['reason']) for w in failed)) | charged
    if len(attempted) < len(selected):
        return dict(status='unattempted', windows=selected) | charged
    for window in selected:
        trace = long_video.transition(trace, 'claim', {'window_id': window})
        pending = next(r for r in trace['state']['requests'] if r['status'] == 'running')
        trace = long_video.transition(trace, 'result', dict(window_id=window, request_sha256=pending['request_sha256'],
                                                            candidates=results[window]['candidates']))
    state = long_video.replay(trace)
    return dict(status='complete', windows=selected, candidates=state['candidates'], trace_sha256=sha(trace)) | charged


def lock(plan_value, plan_sha256, inputs):
    """Build each policy's pool from shared physical window results, before any target is read."""
    results = inputs['windows']
    if set(results) != {r['source_id'] for r in plan_value['rows']}:
        raise ValueError('Lock input must cover exactly the planned sources')
    rows = []
    for row in plan_value['rows']:
        windows = {}
        for key, result in results[row['source_id']].items():
            if key not in ['0', '1', '2']:
                raise ValueError('Window keys must be canonical IDs 0, 1 or 2')
            if result['status'] == 'complete':
                fields = {'status', 'candidates'}
            elif result['status'] == 'failed':
                fields = {'status', 'reason'}
            elif result['status'] == 'unattempted':
                fields = {'status'}
            else:
                raise ValueError('Window status must be complete, failed or unattempted')
            if set(result) != fields:
                raise ValueError('Exact window result fields required')
            windows[int(key)] = result
        if sorted(windows) != row['physical_windows']:
            raise ValueError('Window results must match the locked physical windows')
        policies = {}
        for name, planned in row['policies'].items():
            policies[name] = _pool(planned['request'], windows) if planned['status'] == 'planned' else dict(
                planned, attempted_windows=[], coarse_attempted=planned.get('coarse_attempted', False))
        rows.append(dict(source_id=row['source_id'], policies=policies))
    return dict(scope=SCOPE, plan_sha256=plan_sha256, rows=rows)


def _logical_cost(windows, coarse):
    seconds = sum(WINDOWS[w][1] - WINDOWS[w][0] for w in windows)
    return dict(fine_calls=len(windows), window_seconds=seconds, fine_frames=seconds // 2,
                coarse_frames=PREFIX // 2 if coarse else 0)


def _totals(costs):
    return {k: sum(c[k] for c in costs) for k in ['fine_calls', 'window_seconds', 'fine_frames', 'coarse_frames']}


def _bootstrap(differences):
    rng = random.Random(BOOTSTRAP_SEED)
    n = len(differences)
    if not n:
        return dict(resamples=BOOTSTRAP_RESAMPLES, sources=0, interval_95=None)
    means = sorted(sum(differences[rng.randrange(n)] for _ in range(n)) / n for _ in range(BOOTSTRAP_RESAMPLES))
    return dict(resamples=BOOTSTRAP_RESAMPLES, seed=BOOTSTRAP_SEED, sources=n,
                interval_95=[means[int(.025 * BOOTSTRAP_RESAMPLES)], means[int(.975 * BOOTSTRAP_RESAMPLES) - 1]])


def score(lock_value, scorer):
    """Pool-hit scoring over the planned eligible denominator; failures are misses."""
    targets = {r['source_id']: r['target'] for r in scorer['rows']}
    if [r['source_id'] for r in lock_value['rows']] != [r['source_id'] for r in scorer['rows']]:
        raise ValueError('Lock and scorer rows must match in frozen order')
    outcomes = {p: {} for p in POLICIES}
    for row in lock_value['rows']:
        target = targets[row['source_id']]
        for name, state in row['policies'].items():
            if state['status'] != 'complete':
                outcomes[name][row['source_id']] = dict(status=state['status'], attempted_windows=state['attempted_windows'],
                                                        coarse_attempted=state['coarse_attempted'])
                continue
            ious = [temporal_iou([c['start'], c['end']], target) for c in state['candidates']]
            outcomes[name][row['source_id']] = dict(status='complete', best_iou=max(ious), first_iou=ious[0],
                                                    attempted_windows=state['attempted_windows'],
                                                    coarse_attempted=state['coarse_attempted'])
    planned = len(lock_value['rows'])
    policies, costs = {}, {}
    for name, rows in outcomes.items():
        done = [r for r in rows.values() if r['status'] == 'complete']
        missing = sum(r['status'] == 'unattempted' for r in rows.values())
        summary = dict(planned=planned, completed=len(done), failed=sum(r['status'] == 'failed' for r in rows.values()),
                       unattempted=missing, status='incomplete' if missing else 'complete',
                       mean_best_iou_completed=sum(r['best_iou'] for r in done) / len(done) if done else None,
                       first_window_r1_iou_0_5_completed=sum(r['first_iou'] >= .5 for r in done))
        for key, threshold in THRESHOLDS.items():
            hits = sum(r['best_iou'] >= threshold for r in done)
            entry = dict(hits=hits, completed_rate=hits / len(done) if done else None,
                         planned_bounds=[hits / planned, (hits + missing) / planned])
            if not missing:
                entry['hit_rate'] = hits / planned
            summary[key] = entry
        policies[name] = summary
        costs[name] = dict(
            sources_completed=len(done),
            completed_totals=_totals([_logical_cost(r['attempted_windows'], r['coarse_attempted']) for r in done]),
            attempted_totals=_totals([_logical_cost(r['attempted_windows'], r['coarse_attempted']) for r in rows.values()]))
        if name != 'coarse2':
            costs[name]['fine_frames_per_source'] = _logical_cost([0, 2] if name == 'uniform2' else [0, 1, 2], False)['fine_frames']
    paired = {}
    for a, b in [('coarse2', 'uniform2'), ('exhaustive3', 'coarse2'), ('exhaustive3', 'uniform2')]:
        both = [s for s in outcomes[a] if outcomes[a][s]['status'] != 'unattempted' and outcomes[b][s]['status'] != 'unattempted']
        hit = lambda p, s: outcomes[p][s]['status'] == 'complete' and outcomes[p][s]['best_iou'] >= .5
        differences = [hit(a, s) - hit(b, s) for s in both]
        paired[a + '_vs_' + b] = dict(sources=len(both), rescues=differences.count(1), harms=differences.count(-1),
                                      difference_hits=sum(differences), bootstrap=_bootstrap(differences))
    return dict(scope=SCOPE, primary='iou_0_5 proposal-pool hit over the planned eligible denominator',
                python=platform.python_version(),
                policies=policies, paired=paired, logical_cost=costs, per_source=outcomes)


def download_plan(manifest, release, profile, directory, uid_file):
    """Ego4D CLI 1.7.3 argv lists: EM-benchmark annotations, then eligible canonical clips. Never executed here.

    NLQ ships under the Episodic Memory ('EM') benchmark. The CLI filters the clips manifest by its UID
    column via --video_uid_file and fails on any unknown UID; that the column holds clip UIDs is
    confirmed only once the manifest is accessible. No -y, so the CLI shows its size estimate and asks.
    """
    clips = [r['clip_uid'] for r in manifest['rows']] if manifest else []
    base = ['ego4d', '--output_directory', directory, '--version', release, '--aws_profile_name', profile]
    commands = [base + ['--datasets', 'annotations', '--benchmarks', 'EM']]
    if clips:
        commands.append(base + ['--datasets', 'clips', '--video_uid_file', str(uid_file)])
    return dict(executed=False, cli_version='ego4d 1.7.3', clip_uids=clips, commands=commands)
