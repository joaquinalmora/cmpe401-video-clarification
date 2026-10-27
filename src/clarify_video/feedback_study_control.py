"""Metadata freeze and single-use authority for one new scientific ledger."""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
from .reranker_data import sha
FILES=('scripts/run_feedback_study.py','scripts/supervise_feedback_study.py','src/clarify_video/feedback_study.py','src/clarify_video/feedback_study_control.py','tests/e2e_feedback_study.py','tests/e2e_feedback_study_prepare.py','docs/feedback-study-20261019.md')


def prepare(root,pilot,original_manifest,deadline):
    root,pilot,original_manifest=Path(root).resolve(),Path(pilot).resolve(),Path(original_manifest).resolve()
    prior=json.loads((pilot/'manifest.json').read_text());ending=json.loads((pilot/'pilot-ending.json').read_text());old=json.loads(original_manifest.read_text())
    if not ending['timing_complete'] or ending['control']['status']!='complete' or ending['worker_result']['synthetic_updates']!=315 or ending['worker_result']['real_cache_cases']!=8:raise ValueError('Production timing pilot did not pass')
    for path,h in {**prior['source_sha256'],**prior['input_sha256'],**old['source_sha256'],**old['input_sha256']}.items():
        if sha(path)!=h:raise ValueError('Historical binding changed: '+path)
    ids=[r['source_video_id'] for r in old['rows']]
    if len(ids)!=399 or len(set(ids))!=399:raise ValueError('Expected399 permitted distinct development sources')
    order=sorted(ids,key=lambda s:(hashlib.sha256(('cmpe401-feedback-cached-v1|split|'+s).encode()).hexdigest(),s));train=set(order[:299])
    rows=[]
    for row in old['rows']:
        if sha(row['cache_path'])!=old['cache_sha256'][row['cache_path']]:raise ValueError('Frozen cache mismatch')
        rows.append(dict(row,split='train' if row['source_video_id'] in train else 'dev',cache_sha256=old['cache_sha256'][row['cache_path']]))
    if datetime.fromisoformat(deadline)<=datetime.now(timezone.utc):raise ValueError('Scientific deadline is past')
    return dict(scope='video-feedback-cached-scientific',project_root=str(root),status='prepared_not_activated',rows=rows,pilot_manifest=str(pilot/'manifest.json'),original_manifest=str(original_manifest),baseline_checkpoint=prior['baseline_checkpoint'],baseline_checkpoint_expected_sha256=prior['baseline_checkpoint_expected_sha256'],source_sha256={**prior['source_sha256'],**{str((root/name).resolve()):sha(root/name) for name in FILES}},input_sha256={**old['input_sha256'],str(original_manifest):sha(original_manifest),str(pilot/'manifest.json'):sha(pilot/'manifest.json'),str(pilot/'pilot-ending.json'):sha(pilot/'pilot-ending.json')},reference_files=list(old['input_sha256']),seeds=[541,542,543],epochs=12,maximum_updates=21528,seconds_cap=1800,cpu_threads=2,sampled_memory_bytes=3000000000,hard_stop_at=deadline,independent_confirmation=False,official_finals_closed=True)


def validate(root,prepared,activation):
    if activation is None:raise ValueError('Fresh scientific activation required')
    root,prepared=Path(root).resolve(),Path(prepared).resolve()
    if not prepared.is_relative_to(root/'outputs'):raise ValueError('Scientific output must be inside project outputs')
    m=json.loads((prepared/'manifest.json').read_text());a=json.loads(Path(activation).read_text())
    now=datetime.now(timezone.utc);issued=datetime.fromisoformat(a['authorized_at']);expiry=datetime.fromisoformat(a['expires_at']);deadline=datetime.fromisoformat(m['hard_stop_at'])
    if a['authorized'] is not True or a['scope']!='video-feedback-cached-scientific' or m['scope']!=a['scope']:raise ValueError('Wrong scientific scope')
    if not 0<=(now-issued).total_seconds()<=3600 or not now<expiry<=deadline or a['hard_stop_at']!=m['hard_stop_at']:raise ValueError('Expired or changed scientific deadline')
    if a['manifest_sha256']!=sha(prepared/'manifest.json') or not a['user_instruction'].strip():raise ValueError('Wrong manifest or absent instruction')
    if a['seconds_cap']!=1800 or a['cpu_threads']!=2 or a['sampled_memory_bytes']!=3000000000 or a['ledger']!=str(prepared/'ledger'):raise ValueError('Scientific resource binding differs')
    if m['project_root']!=str(root) or (prepared/'activation-consumed.json').exists():raise ValueError('Wrong project or consumed scientific activation')
    for path,h in {**m['source_sha256'],**m['input_sha256']}.items():
        if sha(path)!=h:raise ValueError('Scientific binding changed: '+path)
    return m,a
