"""Exploratory nested policy diagnostic on historical official-TRAIN sources only."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
COURSE=ROOT.parent
INPUTS=[ROOT/'reports/policy-oracle-v1/dataset.json',ROOT/'reports/policy-followup-v2/dev.json']
FORBIDDEN=[ROOT/'reports/policy-followup-v2/evaluation.json',ROOT/'outputs/policy-followup-v2/evaluation-progress.json']
FEATURES=['top_score','gap_12','gap_13','mean_score','top_width_fraction','min_width_fraction','max_top_overlap','choice_count_fraction']
STOP=False


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path,value):
    tmp=path.with_suffix('.json.tmp');tmp.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n');tmp.replace(path)


def folds(rows,count,seed):
    import numpy as np
    rng=np.random.default_rng(seed);assignment={}
    for label in [False,True]:
        ids=sorted(r['source'] for r in rows if r['repairable']==label)
        assert len(ids)>=count
        for i,source in enumerate(rng.permutation(ids)):assignment[str(source)]=i%count
    return assignment


def dataset(qa):
    import numpy as np
    if qa:
        rng=np.random.default_rng(1405);rows=[]
        for i in range(80):
            repair=i%4==0;features=rng.normal(0,.4,8);features[0]+=2*repair;features[1]=.04 if i%3==0 else .3
            rows.append({'source':f'synthetic-{i:03d}','cohort':'synthetic','features':features.tolist(),'repairable':repair,'top1_hit':not repair and i%5!=0,'eligible':i%7!=0 or repair})
        return rows,{},[]
    rows=[];bindings={};failures=[]
    for path in INPUTS:
        d=json.loads(path.read_text());bindings[str(path)]=sha(path)
        failures.extend(d['failures'])
        for r in d['rows']:
            cohort='original-'+r['split'] if path==INPUTS[0] else 'followup-dev'
            assert len(r['features'])==8
            rows.append({'source':r['source_video_id'],'cohort':cohort,'features':r['features'],'repairable':bool(r['oracle']['label']),'top1_hit':bool(r['oracle']['top1_hit']),'eligible':len(r['choices'])>1})
    assert len(rows)==399 and sum(r['repairable'] for r in rows)==23
    assert Counter(r['cohort'] for r in rows)=={'original-train':199,'original-dev':50,'followup-dev':150}
    assert len(failures)==1
    return sorted(rows,key=lambda r:r['source']),bindings,failures


def predict(model,x):
    import numpy as np
    return ((x-np.array(model['mean']))/np.array(model['scale']))@np.array(model['weights'])+model['bias']


def fit(rows,heldout,weighted,name):
    import numpy as np
    from scipy.optimize import minimize
    from scipy.special import expit
    x=np.array([r['features'] for r in rows]);y=np.array([r['repairable'] for r in rows],dtype=float)
    mean=x.mean(0);scale=x.std(0);scale[scale<1e-8]=1.;z=(x-mean)/scale
    prior=float(y.mean());assert 0<prior<1
    ew=np.where(y==1,.5/prior,.5/(1-prior)) if weighted else np.ones(len(y))
    history=[]
    def objective(theta):
        logits=z@theta[:-1]+theta[-1];error=ew*(expit(logits)-y)
        loss=float(np.mean(ew*(np.logaddexp(0,logits)-y*logits))+.005*(theta[:-1]@theta[:-1]))
        gradient=np.r_[z.T@error/len(y)+.01*theta[:-1],error.mean()]
        return loss,gradient
    def record(theta):
        loss,g=objective(theta);history.append({'objective':loss,'gradient_inf_norm':float(np.max(np.abs(g)))})
    opt=minimize(objective,np.zeros(9),jac=True,method='L-BFGS-B',callback=record,options={'maxiter':5000,'gtol':1e-8,'ftol':1e-14,'maxls':50})
    loss,g=objective(opt.x);norm=float(np.max(np.abs(g)));converged=bool(opt.success and norm<=1e-5)
    model={'name':name,'weighted':weighted,'mean':mean.tolist(),'scale':scale.tolist(),'weights':opt.x[:-1].tolist(),'bias':float(opt.x[-1]),'prevalence':prior,'l2':.01,'fit_sources':[r['source'] for r in rows],'heldout_sources':[r['source'] for r in heldout],'converged':converged,'solver_message':str(opt.message),'objective':loss,'gradient_inf_norm':norm,'iterations':int(opt.nit),'history':history}
    return model


def choose_threshold(scores,eligible,labels,cost):
    import numpy as np
    candidates=np.r_[np.nextafter(np.max(scores),np.inf),np.unique(scores)]
    best=None
    for t in candidates:
        ask=(scores>=t)&eligible;q=int(ask.sum());rescue=int(labels[ask].sum())
        value=(round(rescue-cost*q,12),-q,float(t))
        if best is None or value>best[0]:best=(value,{'threshold':float(t),'questions':q,'rescues':rescue,'incremental_utility_sum':rescue-cost*q})
    return best[1]


def metrics(rows,decisions,cost=.05):
    q=sum(bool(a) and r['eligible'] for a,r in zip(decisions,rows,strict=True));rescues=sum(bool(a) and r['eligible'] and r['repairable'] for a,r in zip(decisions,rows,strict=True));direct=sum(r['top1_hit'] for r in rows)
    return {'queries':len(rows),'questions':int(q),'rescues':int(rescues),'hits':int(direct+rescues),'utility':(direct+rescues-cost*q)/len(rows),'question_cost':cost}


def worker(output,stop_at):
    global STOP
    def stop(*args):
        global STOP
        STOP=True
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',CUDA_VISIBLE_DEVICES='-1')
    import numpy as np
    from scipy.special import expit,logit
    config=json.loads((output/'config.json').read_text())
    for path,expected in config['source_sha256'].items():assert sha(path)==expected
    for path,expected in config['input_sha256'].items():assert sha(path)==expected
    def audit(event,args):
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if path in FORBIDDEN:raise PermissionError('Historical evaluation outcomes are excluded')
    sys.addaudithook(audit)
    rows=config['rows'];byid={r['source']:r for r in rows};assert len(byid)==len(rows)
    assert all(not r['repairable'] or (r['eligible'] and not r['top1_hit']) for r in rows)
    fits=[];predictions=[];ranking=[];selection=[]
    for outer in range(4):
        train=[r for r in rows if config['outer_folds'][r['source']]!=outer];held=[r for r in rows if config['outer_folds'][r['source']]==outer]
        inner=config['inner_folds'][str(outer)];inner_scores={k:{} for k in ['weighted','unweighted']};models={}
        for weighted in [True,False]:
            kind='weighted' if weighted else 'unweighted'
            for fold in range(3):
                tr=[r for r in train if inner[r['source']]!=fold];va=[r for r in train if inner[r['source']]==fold]
                if STOP or time.time()>=stop_at:
                    save(output/'fits.json',fits);save(output/'result.json',{'status':'paused','reason':'session_window_or_signal','model_fits':len(fits)});return
                model=fit(tr,va,weighted,f'{outer}-{kind}-inner{fold}');fits.append(model);save(output/'fits.json',fits)
                if not model['converged']:raise RuntimeError('Nonconverged fit preserved in fits.json')
                logits=predict(model,np.array([r['features'] for r in va]))
                inner_scores[kind].update(zip([r['source'] for r in va],logits.tolist(),strict=True))
            model=fit(train,held,weighted,f'{outer}-{kind}-refit');fits.append(model)
            if not model['converged']:save(output/'fits.json',fits);raise RuntimeError('Nonconverged refit preserved')
            save(output/f'{outer}-{kind}.json',model);reloaded=json.loads((output/f'{outer}-{kind}.json').read_text())
            testx=np.array([r['features'] for r in held]);np.testing.assert_array_equal(predict(model,testx),predict(reloaded,testx))
            models[kind]=(len(fits)-1,model,predict(reloaded,testx))
        eligible=np.array([r['eligible'] for r in train]);labels=np.array([r['repairable'] for r in train]);thresholds={}
        score_sets={kind:np.array([inner_scores[kind][r['source']] for r in train]) for kind in inner_scores}
        score_sets['gap']=np.array([-r['features'][1] for r in train])
        for cost in [.02,.05,.1]:
            thresholds[str(cost)]={kind:choose_threshold(scores,eligible,labels,cost) for kind,scores in score_sets.items()}
        selection.append({'fold':outer,'thresholds':thresholds,'inner_sources':[r['source'] for r in train]})
        for j,row in enumerate(held):
            p={**row,'fold':outer,'weighted_fit':models['weighted'][0],'unweighted_fit':models['unweighted'][0],'weighted_logit':float(models['weighted'][2][j]),'unweighted_logit':float(models['unweighted'][2][j])}
            prior=models['weighted'][1]['prevalence'];p['weighted_corrected_logit']=p['weighted_logit']+float(logit(prior));p['training_prevalence']=prior
            p['decisions']={'direct':False,'always':row['eligible'],'fixed_gap':row['eligible'] and row['features'][1]<.08,'weighted_cost':bool(row['eligible'] and p['weighted_corrected_logit']>logit(.05)),'unweighted_cost':bool(row['eligible'] and p['unweighted_logit']>logit(.05))}
            p['sensitivity_decisions']={}
            for cost in [.02,.05,.1]:
                scores={'weighted':p['weighted_logit'],'unweighted':p['unweighted_logit'],'gap':-row['features'][1]}
                decision={k:bool(row['eligible'] and score>=thresholds[str(cost)][k]['threshold']) for k,score in scores.items()}
                p['sensitivity_decisions'][str(cost)]=decision
                if cost==.05:p['decisions'].update(decision)
            predictions.append(p)
        budgets={}
        for fraction in [.1,.25,.5]:
            candidates=[p for p in predictions if p['fold']==outer and p['eligible']];q=int(np.floor(fraction*len(candidates)));entries={}
            for kind,key in [('weighted','weighted_logit'),('unweighted','unweighted_logit'),('gap',None)]:
                ordered=sorted(candidates,key=lambda r:(-(r[key] if key else -r['features'][1]),r['source']))
                rescued=sum(r['repairable'] for r in ordered[:q]);entries[kind]={'questions':q,'rescues':rescued,'incremental_utility_sum':rescued-.05*q}
            expected=q*sum(r['repairable'] for r in candidates)/len(candidates)
            entries['random_expectation']={'questions':q,'rescues':expected,'incremental_utility_sum':expected-.05*q};budgets[str(fraction)]=entries
        ranking.append({'fold':outer,'eligible':len(candidates),'budgets':budgets});save(output/'fits.json',fits);save(output/'outer-predictions.json',predictions)
        print(json.dumps({'completed_outer_folds':outer+1,'model_fits':len(fits)}),flush=True)
    assert len(predictions)==len(rows) and len({p['source'] for p in predictions})==len(rows)
    policies={name:metrics(predictions,[p['decisions'][name] for p in predictions]) for name in predictions[0]['decisions']}
    fold_metrics={str(f):{name:metrics([p for p in predictions if p['fold']==f],[p['decisions'][name] for p in predictions if p['fold']==f]) for name in policies} for f in range(4)}
    cohorts={cohort:{name:metrics([p for p in predictions if p['cohort']==cohort],[p['decisions'][name] for p in predictions if p['cohort']==cohort]) for name in policies} for cohort in sorted({p['cohort'] for p in predictions})}
    y=np.array([p['repairable'] for p in predictions],dtype=float);probability={}
    for name,logits in {'unweighted':[p['unweighted_logit'] for p in predictions],'weighted_corrected':[p['weighted_corrected_logit'] for p in predictions],'weighted_raw':[p['weighted_logit'] for p in predictions],'training_prior':[logit(p['training_prevalence']) for p in predictions]}.items():
        logits=np.array(logits);probability[name]={'brier':float(np.mean((expit(logits)-y)**2)),'log_loss':float(np.mean(np.logaddexp(0,logits)-y*logits))}
    invariant={'all_outer_rows_once':len(predictions)==len(rows),'no_fit_heldout_source_overlap':all(not set(f['fit_sources'])&set(f['heldout_sources']) for f in fits),'all_fits_converged':all(f['converged'] for f in fits),'prior_correction_preserves_ranking':all(np.array_equal(np.argsort([p['weighted_logit'] for p in predictions if p['fold']==f],kind='stable'),np.argsort([p['weighted_corrected_logit'] for p in predictions if p['fold']==f],kind='stable')) for f in range(4)),'transformed_cost_threshold_identical':all(p['decisions']['weighted_cost']==bool(p['eligible'] and p['weighted_logit']>logit(.05)-logit(p['training_prevalence'])) for p in predictions),'single_choice_refused':all(not any(p['decisions'].values()) for p in predictions if not p['eligible'])}
    fixture=choose_threshold(np.array([.9,.9,.5]),np.ones(3,dtype=bool),np.array([1,0,0]),.05);invariant['tied_threshold_boundary']=fixture['questions']==2 and fixture['rescues']==1
    invariant['ask_none_boundary']=choose_threshold(np.array([1.,2.]),np.ones(2,dtype=bool),np.zeros(2),.05)['questions']==0
    invariant['ask_all_boundary']=choose_threshold(np.array([1.,2.]),np.ones(2,dtype=bool),np.ones(2),.05)['questions']==2
    assert all(invariant.values()),invariant
    gap=max(policies[k]['utility'] for k in ['fixed_gap','gap']);advancement={}
    for kind in ['weighted','unweighted']:
        m=policies[kind];strong=min([policies[k] for k in ['fixed_gap','gap'] if abs(policies[k]['utility']-gap)<1e-12],key=lambda x:x['questions'])
        advancement[kind]=bool(m['utility']>=gap+.01-1e-12 or (m['utility']>=gap-1e-12 and strong['questions']>0 and m['questions']<=.8*strong['questions']))
    sensitivity={str(c):{k:metrics(predictions,[p['sensitivity_decisions'][str(c)][k] for p in predictions],c) for k in ['weighted','unweighted','gap']} for c in [.02,.1]}
    save(output/'selection.json',selection);save(output/'fits.json',fits)
    save(output/'result.json',{'status':'complete','qa':config['qa'],'exploratory':True,'human_results':False,'official_evaluation_scored':False,'model_fits':len(fits),'all_fits_converged':all(f['converged'] for f in fits),'queries':len(rows),'repairable_cases':int(y.sum()),'policies':policies,'fold_metrics':fold_metrics,'cohort_metrics':cohorts,'probability_diagnostics':probability,'ranking':ranking,'cost_sensitivity':sensitivity,'advancement_gate':advancement,'invariants':invariant,'scope':'Historical development-only source-disjoint nested diagnostic; ideal oracle, not human utility or new independent test.'})


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--qa',action='store_true');parser.add_argument('--worker',action='store_true');parser.add_argument('--stop-at',type=float);args=parser.parse_args();output=args.output.resolve()
    if args.worker:worker(output,args.stop_at);return
    sys.path.insert(0,str(COURSE));from research_stage import run_stage
    rows,inputs,failures=dataset(args.qa);outer=folds(rows,4,1405)
    inner={str(f):folds([r for r in rows if outer[r['source']]!=f],3,2405+f) for f in range(4)}
    sources=[Path(__file__).resolve(),COURSE/'research_stage.py',COURSE/'time-series-benchmark/scripts/run_weather.py',COURSE/'time-series-benchmark/scripts/run_forda_study_queue.py']
    recipe={'worker_script':str(Path(__file__).resolve()),'qa':args.qa,'source_sha256':{str(p):sha(p) for p in sources},'input_sha256':inputs,'rows':rows,'historical_failures_preserved':failures,'outer_folds':outer,'inner_folds':inner,'feature_names':FEATURES,'primary_question_cost':.05,'l2':.01,'fit_method':'deterministic L-BFGS-B, gtol1e-8, ftol1e-14, maxiter5000, convergence required gradient infinity<=1e-5','advance':'utility +.01 over stronger gap, or no worse utility and >=20% fewer questions','old_evaluation_excluded':[str(p) for p in FORBIDDEN]}
    try:r=run_stage(output,recipe,150 if args.qa else 600,ROOT/'.venv/bin/python')
    except (ValueError,RuntimeError) as error:parser.error(str(error))
    snapshots={}
    for p in sources:
        dest=output/'code-snapshot'/p.relative_to(COURSE);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes());snapshots[str(p)]=sha(dest)
    save(output/'source-snapshot.json',snapshots);print(json.dumps(r,indent=2))
    if r['status']!='complete':raise SystemExit(1)


if __name__=='__main__':main()
