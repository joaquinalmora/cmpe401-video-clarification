"""Metadata-only preparation and single-use feedback timing authorization."""
from datetime import datetime,timezone,timedelta
import hashlib
import json
from pathlib import Path
import zipfile
from .reranker_data import sha

SOURCE_FILES=('scripts/run_feedback_pilot.py','scripts/supervise_feedback_pilot.py','src/clarify_video/feedback_model.py','src/clarify_video/feedback_protocol.py','src/clarify_video/feedback_timing.py','src/clarify_video/feedback_pilot_control.py','src/clarify_video/metrics.py','src/clarify_video/reranker_data.py','src/clarify_video/data.py','src/clarify_video/__init__.py','tests/e2e_feedback_model.py','tests/e2e_feedback_protocol.py','tests/e2e_feedback_prepare.py','docs/feedback-prototype-20261019.md','requirements.lock.txt','vendor/moment_detr/moment_detr/model.py','vendor/moment_detr/moment_detr/transformer.py','vendor/moment_detr/moment_detr/matcher.py','vendor/moment_detr/moment_detr/span_utils.py','vendor/moment_detr/moment_detr/position_encoding.py','vendor/moment_detr/moment_detr/misc.py','../research_stage.py','../time-series-benchmark/scripts/run_weather.py','../time-series-benchmark/scripts/run_forda_study_queue.py')


def prepare(root,original_manifest):
    original_manifest=Path(original_manifest).resolve();original=json.loads(original_manifest.read_text())
    if original['source_count']!=399 or len({r['source_video_id'] for r in original['rows']})!=399:raise ValueError('Expected399 distinct allowed development sources')
    for path,expected in {**original['source_sha256'],**original['input_sha256']}.items():
        if sha(path)!=expected:raise ValueError('Historical development binding changed')
    checkpoint_hashes={r['checkpoint_sha256'] for r in original['rows']}
    if len(checkpoint_hashes)!=1:raise ValueError('Baseline checkpoint identities differ')
    ordered=sorted(original['rows'],key=lambda r:(hashlib.sha256(('cmpe401-feedback-prototype-v1|timing|'+r['source_video_id']).encode()).hexdigest(),r['source_video_id']))
    rows=[]
    for row in ordered[:8]:
        path=Path(row['cache_path'])
        with zipfile.ZipFile(path) as archive:
            if set(archive.namelist())!={'video.npy','text.npy'}:raise ValueError('Feature archive has unexpected entries')
        if sha(path)!=original['cache_sha256'][str(path)]:raise ValueError('Allowed feature-cache hash mismatch')
        rows.append(dict({k:row[k] for k in ['source_video_id','qid','query','duration','candidates']},cache_path=str(path.resolve()),cache_sha256=original['cache_sha256'][str(path)]))
    checkpoint=root/'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt'
    if not checkpoint.is_file():raise ValueError('Pinned localizer checkpoint missing')
    return dict(schema_version=1,status='prepared_not_activated',scope='video-feedback-timing-only',project_root=str(root.resolve()),source_sha256={str((root/name).resolve()):sha(root/name) for name in SOURCE_FILES},input_sha256={str(original_manifest):sha(original_manifest),**original['input_sha256']},rows=rows,baseline_checkpoint=str(checkpoint),baseline_checkpoint_expected_sha256=next(iter(checkpoint_hashes)),cpu_threads=2,sampled_memory_bytes=3000000000,seconds_cap=1800,scientific_training_authorized=False,real_arrays_decoded=False,real_checkpoint_loaded=False,benchmark=dict(seeds=[531,532,533],warmup_steps=5,timed_steps=100,video_length=75,text_length=77,batch_size=1,target_spans=5,learning_rate=1e-4,weight_decay=1e-4,gradient_clip=.1,synthetic_updates=315))


def validate(root,prepared,activation):
    if activation is None:raise ValueError('Fresh feedback-pilot activation is required')
    root,prepared=Path(root).resolve(),Path(prepared).resolve()
    if not prepared.is_relative_to(root/'outputs'):raise ValueError('Pilot evidence must be in this project')
    request=json.loads(Path(activation).read_text());m=json.loads((prepared/'manifest.json').read_text())
    if request['authorized'] is not True or request['scope']!='video-feedback-timing-only':raise ValueError('Wrong feedback activation scope')
    now=datetime.now(timezone.utc);issued=datetime.fromisoformat(request['authorized_at']);deadline=datetime.fromisoformat(request['hard_stop_at']);expiry=datetime.fromisoformat(request['expires_at'])
    if not 0<=(now-issued).total_seconds()<=3600 or not now<expiry<=deadline<=issued+timedelta(seconds=1800):raise ValueError('Activation expired or exceeds authorized window')
    if request['seconds_cap']!=1800 or request['cpu_threads']!=2 or request['sampled_memory_bytes']!=3000000000 or request['ledger']!=str(prepared/'ledger'):raise ValueError('Pilot resource/ledger mismatch')
    if request['manifest_sha256']!=sha(prepared/'manifest.json') or not request['user_instruction'].strip():raise ValueError('Pilot manifest/instruction mismatch')
    if m['project_root']!=str(root) or m['scientific_training_authorized'] or (prepared/'activation-consumed.json').exists():raise ValueError('Wrong/consumed feedback pilot')
    for path,expected in {**m['source_sha256'],**m['input_sha256']}.items():
        if sha(path)!=expected:raise ValueError('Prepared feedback source/input changed: '+path)
    return m,request
