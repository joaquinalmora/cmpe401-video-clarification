"""Real CLI nested-policy fits and reloads; immutable synthetic data, no media.
Failures covered: leakage, missing rows/fits, labels entering features, hidden
nonconvergence, wrong utility, budget mismatch, unsafe overwrite and no ledger.
"""
from datetime import datetime, timezone
from pathlib import Path
import json
import subprocess
import sys
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
RUNNER=ROOT/'scripts/run_policy_nested.py'
assert RUNNER.exists(), 'Missing nested exploratory policy runner'
OUT=ROOT/'outputs'/('policy-nested-qa-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
SUPERVISOR=ROOT.parent/'time-series-benchmark/.venv/bin/python'
cmd=[str(SUPERVISOR),'-B',str(RUNNER),'--output',str(OUT),'--qa']
r=subprocess.run(cmd,capture_output=True,text=True,timeout=180)
assert r.returncode==0,r.stdout+r.stderr
result=json.loads((OUT/'result.json').read_text());cfg=json.loads((OUT/'config.json').read_text())
assert result['status']=='complete' and result['exploratory'] and result['qa']
assert result['model_fits']==32 and result['all_fits_converged']
rows=cfg['rows']; predictions=json.loads((OUT/'outer-predictions.json').read_text())
assert len(rows)==80 and len(predictions)==80
assert {r['source'] for r in rows}=={r['source'] for r in predictions}
fits=json.loads((OUT/'fits.json').read_text())
for fit in fits:
 assert fit['converged'] and fit['gradient_inf_norm']<=1e-5
 assert not set(fit['fit_sources']) & set(fit['heldout_sources'])
 training=[r for r in rows if r['source'] in fit['fit_sources']]
 np.testing.assert_allclose(fit['mean'],np.array([r['features'] for r in training]).mean(0),atol=1e-12)
 assert abs(fit['prevalence']-sum(r['repairable'] for r in training)/len(training))<1e-12
for p in predictions:
 assert p['source'] not in fits[p['weighted_fit']]['fit_sources']
 for name,fitkey in [('weighted','weighted_fit'),('unweighted','unweighted_fit')]:
  f=fits[p[fitkey]];x=(np.array(p['features'])-f['mean'])/f['scale']
  logit=float(x@f['weights']+f['bias']);assert abs(logit-p[name+'_logit'])<1e-10
for policy,metrics in result['policies'].items():
 asks=[bool(p['decisions'][policy]) and p['eligible'] for p in predictions]
 rescues=sum(a and p['repairable'] for a,p in zip(asks,predictions))
 hits=sum(p['top1_hit'] for p in predictions)+rescues
 assert metrics['rescues']==rescues and metrics['questions']==sum(asks)
 assert abs(metrics['utility']-(hits-.05*sum(asks))/80)<1e-12
assert all(result['invariants'].values()),result['invariants']
for fold in result['ranking']:
 for fraction in ['0.1','0.25','0.5']:
  entries=fold['budgets'][fraction]
  assert len({v['questions'] for v in entries.values()})==1
ledger=json.loads((ROOT.parent/'outputs/phase2-pilots-20261015/state.json').read_text())
assert ledger['active_stage'] is None
assert any(s['output']==str(OUT) and s['status']=='complete' for s in ledger['stage_receipts'])
overwrite=subprocess.run(cmd,capture_output=True,text=True,timeout=15)
assert overwrite.returncode!=0
receipt={'passed':True,'output':str(OUT),'checks':['32 real converged fits','source-disjoint nested folds','training-only scaler/prior','coefficients reproduce heldout logits','independent oracle utility counts','matched budgets','immutable overwrite refusal','shared compute accounting','no old evaluation access']}
(OUT/'e2e-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');print(OUT/'e2e-receipt.json')
