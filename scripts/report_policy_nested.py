"""Independent cached-result verification and report; no model fit or old evaluation read."""
from pathlib import Path
import hashlib
import json
import numpy as np
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'outputs/policy-nested-20261015';DEST=ROOT/'reports/policy-nested-20261015'
DEST.mkdir(exist_ok=True)
cfg=json.loads((OUT/'config.json').read_text());result=json.loads((OUT/'result.json').read_text());control=json.loads((OUT/'control.json').read_text());pred=json.loads((OUT/'outer-predictions.json').read_text());fits=json.loads((OUT/'fits.json').read_text());rows={r['source']:r for r in cfg['rows']}
assert result['status']==control['status']=='complete' and len(rows)==len(pred)==399 and len(fits)==32
assert len({r['source'] for r in pred})==399 and sum(r['repairable'] for r in pred)==23
assert not result['human_results'] and not result['official_evaluation_scored']
for path,expected in cfg['input_sha256'].items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==expected
for model in fits:
 assert model['converged'] and model['gradient_inf_norm']<=1e-5
 assert not set(model['fit_sources'])&set(model['heldout_sources'])
 x=np.array([rows[s]['features'] for s in model['fit_sources']]);np.testing.assert_allclose(x.mean(0),model['mean'],atol=1e-12)
 scale=x.std(0);scale[scale<1e-8]=1;np.testing.assert_allclose(scale,model['scale'],atol=1e-12)
 assert abs(model['prevalence']-sum(rows[s]['repairable'] for s in model['fit_sources'])/len(x))<1e-12
for p in pred:
 assert p['features']==rows[p['source']]['features'] and p['repairable']==rows[p['source']]['repairable']
 assert p['fold']==cfg['outer_folds'][p['source']]
 for name in ['weighted','unweighted']:
  model=fits[p[name+'_fit']];assert p['source'] not in model['fit_sources'];assert p['source'] in model['heldout_sources']
  z=(np.array(p['features'])-model['mean'])/model['scale'];logit=float(z@model['weights']+model['bias']);assert abs(logit-p[name+'_logit'])<1e-12
for name,m in result['policies'].items():
 decisions=[p['decisions'][name] and p['eligible'] for p in pred];rescues=sum(a and p['repairable'] for a,p in zip(decisions,pred));q=sum(decisions);hits=sum(p['top1_hit'] for p in pred)+rescues
 assert (q,rescues,hits)==(m['questions'],m['rescues'],m['hits']);assert abs(m['utility']-(hits-.05*q)/399)<1e-12
for fold in result['ranking']:
 candidates=[p for p in pred if p['fold']==fold['fold'] and p['eligible']]
 for fraction,entries in fold['budgets'].items():
  q=int(float(fraction)*len(candidates));assert all(m['questions']==q for m in entries.values())
  for name,key in [('weighted','weighted_logit'),('unweighted','unweighted_logit'),('gap',None)]:
   selected=sorted(candidates,key=lambda p:(-(p[key] if key else -p['features'][1]),p['source']))[:q]
   assert sum(p['repairable'] for p in selected)==entries[name]['rescues']
  assert abs(entries['random_expectation']['rescues']-q*sum(p['repairable'] for p in candidates)/len(candidates))<1e-12
assert all(result['invariants'].values())
checks={'passed':True,'checks':['399 unique development sources and 23 repairable cases','32 converged fits','all fit/heldout source sets disjoint','every scaler and prior independently reproduced','saved coefficients independently reproduce outer logits','all primary counts and utility independently reproduced','all matched-budget selections and random expectations independently reproduced','input hashes unchanged','cached analysis only; no model fit or official evaluation'], 'artifacts':{name:hashlib.sha256((OUT/name).read_bytes()).hexdigest() for name in ['config.json','result.json','control.json','fits.json','outer-predictions.json','selection.json','source-snapshot.json']}}
(DEST/'verification.json').write_text(json.dumps(checks,indent=2)+'\n');(DEST/'results.json').write_bytes((OUT/'result.json').read_bytes())
lines=['# Exploratory nested policy pilot — October 15, 2026','','Neither learned policy meets the prespecified advancement rule. The inner-selected gap comparator has the highest primary utility: 0.92995, rescuing 21 cases with 139 questions. Weighted logistic rescues the same 21 with two additional questions; unweighted logistic asks 15 fewer but rescues one fewer. Keep the simple gap comparator and redirect the next video work toward candidate quality and actual answerability.','','| Policy | Questions | Rescues | Total hits / 399 | Utility |','|---|---:|---:|---:|---:|']
for name,m in result['policies'].items():lines.append(f"| {name} | {m['questions']} | {m['rescues']} | {m['hits']} | {m['utility']:.6f} |")
lines+=['','Utility is `(hits − 0.05 × questions) / 399`. These are nested predictions on reused historical development sources, not new final performance. No human answers were collected. Asking uses an ideal oracle: it cannot cause a harmful switch. The 23 repairable events limit precision; overlapping outer fitting sets are not independent replications. The original zero-positive cohort and the one original download failure remain preserved.','','Each outer partition selects thresholds from three inner out-of-fold predictions, then refits on the outer fitting set. Standardization, prevalence and class weights use that fit alone. All 32 deterministic convex fits converged; saved coefficients reproduce the held-out logits. Model features are only the existing eight prediction-derived quantities. No encoder/localizer training or media work occurred.','','Prior correction lowers the raw weighted score’s probability loss, as expected, but is monotone and cannot improve ranking. Finite-sample probability calibration is not guaranteed.','','| Probability score | Brier | Log loss |','|---|---:|---:|']
for name,m in result['probability_diagnostics'].items():lines.append(f"| {name} | {m['brier']:.6f} | {m['log_loss']:.6f} |")
lines+=['','At a fixed 25% eligible-source question budget per outer fold:','','| Ranking | Questions | Rescues (expected for random) |','|---|---:|---:|']
for name in ['weighted','unweighted','gap','random_expectation']:
 q=sum(f['budgets']['0.25'][name]['questions'] for f in result['ranking']);rescues=sum(f['budgets']['0.25'][name]['rescues'] for f in result['ranking']);lines.append(f'| {name} | {q} | {rescues:.3f} |')
lines+=['','At the secondary 25% question budget, unweighted logistic rescues19cases versus17for gap at the same99questions. This is a promising ranking diagnostic, but it does not meet the prespecified primary advancement rule and is not a human-benefit or independent test result. More fresh development evidence would be needed before promoting it.','','Costs 0.02/0.10 and budgets 10%/50% remain separately reported sensitivity analyses in results.json; they do not redefine the primary endpoint. Per-fold and original-cohort metrics are retained there. Neither learned model exceeds the stronger gap by ≥0.01 utility or matches utility with ≥20% fewer questions. No new learned-policy variant is promoted.','','The theoretical repairability target is correct for the implemented ideal simulator, whose incremental utility is `ask × (repairable − cost)`. A real interaction instead needs measured rescue, harmful-switch risk and effort; this pilot cannot identify those. The next research stage should improve candidate coverage or use fresh intended-target judgments and genuine participant responses. Existing human-review materials and browser storage remain untouched.','',f"The production worker completed in {control['wall_seconds']:.3f}s, peak sampled RSS {control['peak_tree_rss_bytes']/1e6:.1f}MB, within CPU2/3GB/600s limits and charged to the shared batch ledger. The first synthetic QA exposed NumPy-bool serialization after eight fits; its failed receipt and time charge remain preserved. The fix then passed real 32-fit synthetic E2E, including reload/logit/utility/scaler/fold/budget checks, followed by all 62 repository-required checks. No long job was restarted.",'','[Frozen protocol](../../docs/policy-nested-plan.md) · [Independent cached verification](verification.json) · [Full results](results.json) · [Worker evidence](../../outputs/policy-nested-20261015/) · [Historical simulator source](../../src/clarify_video/policy.py).','','Recreate this report from unchanged caches with `../time-series-benchmark/.venv/bin/python -B scripts/report_policy_nested.py`. A fresh diagnostic output name is required for fitting; do not overwrite this result or score the old 100-case evaluation.']
(DEST/'summary.md').write_text('\n'.join(lines)+'\n');print(json.dumps({'passed':True,'report':str(DEST/'summary.md')}))
