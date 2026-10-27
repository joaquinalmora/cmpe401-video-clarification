"""Scientific-stage freeze and fresh authorization; no numerical imports."""
from datetime import datetime,timezone
import json
from pathlib import Path
from .reranker_data import sha

FILES=['scripts/run_reranker_nested.py','scripts/supervise_reranker_nested.py','src/clarify_video/reranker_nested.py','src/clarify_video/reranker_nested_control.py','tests/e2e_reranker_nested.py','docs/reranker-nested-execution-20261019.md']


def prepare(root,pilot,deadline):
    original=json.loads((pilot/'manifest.json').read_text())
    ending=json.loads((pilot/'pilot-ending.json').read_text())
    if not ending['resource_control_completed'] or not ending['feasibility_pass']:
        raise ValueError('Required pilot did not complete successfully')
    for path,expected in {**original['source_sha256'],**original['input_sha256']}.items():
        if sha(path)!=expected:raise ValueError('Historical binding changed: '+path)
    return dict(schema_version=1,scope='video-reranker-nested-scientific',project_root=str(root),pilot_manifest=str(pilot/'manifest.json'),pilot_manifest_sha256=sha(pilot/'manifest.json'),pilot_ending=str(pilot/'pilot-ending.json'),pilot_ending_sha256=sha(pilot/'pilot-ending.json'),source_count=399,planned_fits=104,source_sha256={**original['source_sha256'],**{str(root/name):sha(root/name) for name in FILES}},input_sha256=original['input_sha256'],seconds_cap=1800,cpu_threads=2,sampled_memory_bytes=3000000000,hard_stop_at=deadline,scientific_activation_required=True,official_finals_closed=True,full_deployment_refit=False)


def validate(root,prepared,activation):
    if activation is None:raise ValueError('Fresh scientific activation is required')
    root,prepared,activation=Path(root).resolve(),Path(prepared).resolve(),Path(activation).resolve()
    if not prepared.is_relative_to(root/'outputs'):raise ValueError('Scientific output must be in this project')
    request=json.loads(activation.read_text());manifest=json.loads((prepared/'manifest.json').read_text())
    if request['authorized'] is not True or request['scope']!='video-reranker-nested-scientific':raise ValueError('Wrong activation scope')
    now=datetime.now(timezone.utc);issued=datetime.fromisoformat(request['authorized_at']);deadline=datetime.fromisoformat(manifest['hard_stop_at'])
    if not 0 <= (now-issued).total_seconds() <=3600 or not now < datetime.fromisoformat(request['expires_at']) <=deadline:raise ValueError('Scientific authorization expired or beyond original window')
    if request['hard_stop_at']!=manifest['hard_stop_at'] or request['seconds_cap']!=1800 or request['cpu_threads']!=2 or request['sampled_memory_bytes']!=3000000000 or request['ledger']!=str(prepared/'ledger'):raise ValueError('Scientific resource/deadline binding differs')
    if request['manifest_sha256']!=sha(prepared/'manifest.json') or not request['user_instruction'].strip():raise ValueError('Scientific manifest/instruction binding differs')
    if manifest['project_root']!=str(root) or (prepared/'activation-consumed.json').exists():raise ValueError('Wrong project or consumed scientific activation')
    for path,expected in {**manifest['source_sha256'],**manifest['input_sha256'],manifest['pilot_manifest']:manifest['pilot_manifest_sha256'],manifest['pilot_ending']:manifest['pilot_ending_sha256']}.items():
        if sha(path)!=expected:raise ValueError('Scientific frozen binding changed: '+path)
    return manifest,request
