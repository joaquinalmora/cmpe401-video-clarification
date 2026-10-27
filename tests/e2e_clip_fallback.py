"""Real-process CLIP-window pipeline before fresh-source production.
Failures: token not joint embedding; wrong EOT/projection; fractional bin errors;
changed A/B; nondeterministic tie; references leaked into selection; byte/time
resets; interruption retries; failure hidden; sources overlap prior manifests.
"""
from datetime import datetime,timezone
from pathlib import Path
import json,subprocess,sys
ROOT=Path(__file__).resolve().parents[1];RUNNER=ROOT/'scripts/run_clip_fallback.py'
assert RUNNER.exists(),'Missing supervised CLIP fallback pipeline'
assert (ROOT/'scripts/report_clip_fallback.py').exists(),'Missing independent cached fallback report'
OUT=ROOT/'outputs'/('clip-fallback-qa-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
r=subprocess.run([str(ROOT.parent/'time-series-benchmark/.venv/bin/python'),'-B',str(RUNNER),'--qa','--output',str(OUT)],capture_output=True,text=True,timeout=210)
assert r.returncode==0,r.stdout+r.stderr
result=json.loads((OUT/'result.json').read_text());control=json.loads((OUT/'control.json').read_text())
assert result['status']=='complete' and result['qa'] and control['status']=='complete'
assert result['actual_CLIP_projection_agrees'] and result['real_video_prediction_completed']
assert result['fractional_bin_edges_and_ties'] and result['AB_and_direct_unchanged'] and result['reference_free_selector']
assert result['durable_partial_and_no_retry'] and result['exclusions_checked'] and result['two_threads_verified']
assert control['limits']['cpu_threads']==2 and control['limits']['memory_bytes']==3000000000
r=subprocess.run([str(ROOT.parent/'time-series-benchmark/.venv/bin/python'),'-B',str(ROOT/'scripts/report_clip_fallback.py'),'--output',str(OUT),'--qa'],capture_output=True,text=True,timeout=30)
assert r.returncode==0,r.stdout+r.stderr
summary=json.loads((OUT/'cached-report/results.json').read_text());assert summary['gains']==summary['losses']==1 and summary['paired_net_count']==0 and summary['planned']==3
assert summary['raw_proposal_miss_rescues']==1 and not summary['advancement_gate_passed']
assert (OUT/'cached-report/paired-results.png').exists()
(OUT/'e2e-receipt.json').write_text(json.dumps({'passed':True,'checks':result,'control_wall_seconds':control['wall_seconds']},indent=2)+'\n');print(OUT/'e2e-receipt.json')
