"""Standard-library-only metadata freeze; never decode feature arrays."""
import hashlib
import json
import math
from pathlib import Path
import zipfile
from .data import CLIP_SHA, SOURCE_REV

INPUTS = ('reports/policy-oracle-v1/dataset.json', 'reports/policy-followup-v2/dev.json')
PROTOCOL = 'docs/reranker-pilot-20261019.md'
SOURCE_FILES = ('scripts/run_reranker_pilot.py', 'scripts/supervise_reranker_pilot.py', 'src/clarify_video/reranker_data.py', 'src/clarify_video/reranker.py', 'src/clarify_video/reranker_timing.py', 'src/clarify_video/clip_fallback.py', 'src/clarify_video/data.py', 'src/clarify_video/interaction.py', 'src/clarify_video/metrics.py', 'tests/e2e_reranker.py', 'tests/e2e_reranker_prepare.py', PROTOCOL, 'requirements.lock.txt')


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            digest.update(block)
    return digest.hexdigest()


def cache_name(video_sha, query):
    return hashlib.sha256(json.dumps([video_sha, query, CLIP_SHA, SOURCE_REV, 'fps=.5;crop=224;normalize;max_text=32']).encode()).hexdigest()+'.npz'


def source_order(ids, label):
    return sorted(ids, key=lambda source: (hashlib.sha256(('cmpe401-reranker-v1|'+label+'|'+source).encode()).hexdigest(), source))


def freeze(root):
    root = Path(root)
    rows, inputs, failures = [], {}, []
    for relative in INPUTS:
        path = root/relative
        data = json.loads(path.read_text())
        inputs[str(path)] = sha(path)
        failures.extend(data['failures'])
        for row in data['rows']:
            candidates = row['candidates']
            if len(candidates) != 10 or [c['rank'] for c in candidates] != list(range(1, 11)):
                raise ValueError('Expected ten original ordered proposals')
            if not all(0 <= c['start'] < c['end'] <= row['duration'] and math.isfinite(c['score']) for c in candidates):
                raise ValueError('Invalid proposal')
            rows.append({k: row[k] for k in ['source_video_id', 'qid', 'vid', 'query', 'duration', 'video_sha256', 'checkpoint_sha256', 'candidates']})
    ids = [r['source_video_id'] for r in rows]
    if len(rows) != 399 or len(set(ids)) != 399 or len(failures) != 1:
        raise ValueError('Expected fixed 399 distinct development sources and one historical failure')
    outer = {source: i % 4 for i, source in enumerate(source_order(ids, 'outer'))}
    inner = {str(fold): {source: i % 3 for i, source in enumerate(source_order([s for s in ids if outer[s] != fold], f'inner|{fold}'))} for fold in range(4)}
    caches = {}
    for row in rows:
        path = root/'.cache/features'/cache_name(row['video_sha256'], row['query'])
        with zipfile.ZipFile(path) as archive:
            if set(archive.namelist()) != {'video.npy', 'text.npy'}:
                raise ValueError('Cache entries differ from encoder features')
        caches[str(path)] = sha(path)
        row['cache_path'] = str(path)
    sources = {str(root/relative): sha(root/relative) for relative in SOURCE_FILES if (root/relative).exists()}
    for path in [root.parent/'research_stage.py',root.parent/'time-series-benchmark/scripts/run_weather.py',root.parent/'time-series-benchmark/scripts/run_forda_study_queue.py']:
        if path.exists():sources[str(path)]=sha(path)
    return dict(schema_version=1, status='prepared_not_activated', project_root=str(root.resolve()), source_count=399, rows=sorted(rows, key=lambda r: r['source_video_id']), input_sha256=inputs, source_sha256=sources, cache_sha256=caches, outer_folds=outer, inner_folds=inner, timing_sources=source_order(ids, 'timing')[:32], activation_required=True, seconds_cap=1800, cpu_threads=2, sampled_memory_bytes=3000000000, real_array_processing_started=False, real_fitting_started=False, scientific_cv_authorized=False, official_finals_closed=True, clip_checkpoint=str(root/'.cache/ViT-B-32.pt'), clip_checkpoint_expected_sha256=CLIP_SHA, protocol_sha256=sha(root/PROTOCOL))


def validate_activation(prepared, activation, root):
    """Fail before numerical imports or subprocess creation."""
    from datetime import datetime, timezone, timedelta
    if activation is None:
        raise ValueError('Fresh explicit activation is required before the pilot')
    prepared, activation, root = Path(prepared).resolve(), Path(activation).resolve(), Path(root).resolve()
    if not prepared.is_relative_to(root/'outputs'):
        raise ValueError('Prepared run must be in this project outputs')
    request = json.loads(activation.read_text())
    if request['authorized'] is not True or request['scope'] != 'video-reranker-feasibility-only' or request['seconds_cap'] != 1800:
        raise ValueError('Activation does not authorize this bounded feasibility pilot')
    now=datetime.now(timezone.utc)
    age = (now-datetime.fromisoformat(request['authorized_at'])).total_seconds()
    expiry=datetime.fromisoformat(request['expires_at'])
    if not now < expiry <= datetime.fromisoformat(request['authorized_at'])+timedelta(hours=1):
        raise ValueError('Activation expired or expiry exceeds one hour')
    if request['cpu_threads']!=2 or request['sampled_memory_bytes']!=3000000000 or request['ledger']!=str(prepared/'ledger'):
        raise ValueError('Activation resource/ledger binding differs')
    if not 0 <= age <= 3600 or not request['user_instruction'].strip():
        raise ValueError('Activation must record a fresh user availability instruction')
    if request['manifest_sha256'] != sha(prepared/'manifest.json'):
        raise ValueError('Activation is bound to another preparation')
    manifest = json.loads((prepared/'manifest.json').read_text())
    if manifest['project_root'] != str(root) or manifest['scientific_cv_authorized']:
        raise ValueError('Wrong preparation scope')
    for path, expected in {**manifest['input_sha256'], **manifest['source_sha256']}.items():
        if sha(path) != expected:
            raise ValueError('Prepared input/source changed: '+str(path))
    if (prepared/'activation-consumed.json').exists():
        raise ValueError('Activation already consumed; no automatic retry')
    return manifest, request
