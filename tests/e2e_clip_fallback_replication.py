"""Real-process CLIP-window pipeline before fresh-source production.
Failures: token not joint embedding; wrong EOT/projection; fractional bin errors;
changed A/B; nondeterministic tie; references leaked into selection; byte/time
resets; interruption retries; failure hidden; sources overlap prior manifests.
"""
from datetime import datetime,timezone
from pathlib import Path
import json,subprocess,sys
ROOT=Path(__file__).resolve().parents[1];RUNNER=ROOT/'scripts/run_clip_fallback_replication.py'
assert RUNNER.exists(),'Missing exact-method replication runner'
import ast,importlib.util
pilot=json.loads((ROOT/'outputs/clip-fallback-plan-20261015/manifest.json').read_text())
from hashlib import sha256
for name in ['src/clarify_video/clip_fallback.py','src/clarify_video/inference.py','src/clarify_video/interaction.py']:
    assert sha256((ROOT/name).read_bytes()).hexdigest()==pilot['source_sha256'][str(ROOT/name)],name
old=ast.parse((ROOT/'scripts/run_clip_fallback.py').read_text());new=ast.parse(RUNNER.read_text())
for name in ['setup','localizer','qa','fetch','production','worker']:
    a=next(x for x in old.body if isinstance(x,ast.FunctionDef) and x.name==name);b=next(x for x in new.body if isinstance(x,ast.FunctionDef) and x.name==name);assert ast.dump(a)==ast.dump(b),name
spec=importlib.util.spec_from_file_location('replication',RUNNER);replica=importlib.util.module_from_spec(spec);spec.loader.exec_module(replica)
inv=replica.inventory();prior={r['source_video_id'] for r in pilot['queries']};assert not prior & {r['source_video_id'] for r in inv['queries']}
assert replica.CONFIG['seed']==420 and replica.CONFIG['bootstrap_seed']==421
assert inv==replica.inventory()
assert (ROOT/'scripts/report_clip_fallback.py').exists(),'Missing independent cached fallback report'
OUT=ROOT/'outputs'/('clip-fallback-replication-qa-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
r=subprocess.run([str(ROOT.parent/'time-series-benchmark/.venv/bin/python'),'-B',str(RUNNER),'--qa','--output',str(OUT)],capture_output=True,text=True,timeout=210)
assert r.returncode==0,r.stdout+r.stderr
result=json.loads((OUT/'result.json').read_text());control=json.loads((OUT/'control.json').read_text())
assert result['status']=='complete' and result['qa'] and control['status']=='complete'
assert result['actual_CLIP_projection_agrees'] and result['real_video_prediction_completed']
assert result['fractional_bin_edges_and_ties'] and result['AB_and_direct_unchanged'] and result['reference_free_selector']
assert result['durable_partial_and_no_retry'] and result['exclusions_checked'] and result['two_threads_verified']
assert control['limits']['cpu_threads']==2 and control['limits']['memory_bytes']==3000000000
# A fourth synthetic case keeps C's interval but adds selector metadata.
import numpy as np
from clarify_video.clip_fallback import replace_third,project_query
from clarify_video.data import digest,write_json
case=json.loads((OUT/'cases/QA-2.json').read_text());case.update(qid='QA-3',source_video_id='QA-3')
frames=np.array([[0.,1.],[0.,1.],[1.,0.],[0.,1.]]);tokens=np.array([[1.,0.],[0.,1.]]);projection=np.load(OUT/'text-projection.npy')
np.savez_compressed(OUT/'cases/QA-3.npz',video=frames,text=tokens)
case['alternative']=replace_third(case['choices'],4.,frames,project_query(tokens,projection));assert case['alternative'][2]['start']==2. and case['alternative'][2]!=case['choices'][2]
case['saved_features_sha256']=digest(OUT/'cases/QA-3.npz');write_json(OUT/'cases/QA-3.json',case)
state=json.loads((OUT/'collection-state.json').read_text());state['rows'].append({'qid':'QA-3','case_sha256':digest(OUT/'cases/QA-3.json')});state['attempts']=4;write_json(OUT/'collection-state.json',state)
manifest=json.loads((OUT/'manifest.json').read_text());manifest['queries'].append({'qid':'QA-3','source_video_id':'QA-3','duration':4.,'relevant_windows':case['references']});write_json(OUT/'manifest.json',manifest)
r=subprocess.run([str(ROOT.parent/'time-series-benchmark/.venv/bin/python'),'-B',str(ROOT/'scripts/report_clip_fallback.py'),'--output',str(OUT),'--qa'],capture_output=True,text=True,timeout=30)
assert r.returncode==0,r.stdout+r.stderr
summary=json.loads((OUT/'cached-report/results.json').read_text());assert summary['gains']==summary['losses']==1 and summary['paired_net_count']==0 and summary['planned']==4
assert summary['raw_proposal_miss_rescues']==1 and not summary['advancement_gate_passed']
assert summary['exact_paired_two_sided_p']==1.0
assert summary['best_iou_improved']==summary['best_iou_worsened']==1
assert summary['third_candidate_changed']==3
assert (OUT/'cached-report/paired-results.png').exists()
(OUT/'e2e-receipt.json').write_text(json.dumps({'passed':True,'checks':result,'control_wall_seconds':control['wall_seconds']},indent=2)+'\n');print(OUT/'e2e-receipt.json')
