"""Fixed four-by-three nested source-group ridge comparison; exploratory only."""
import json
from pathlib import Path
import numpy as np
from .reranker import ALPHAS,fit_ridge,predict,rerank,offered_choices


def save(path,value):
    temporary=Path(path).with_suffix('.tmp')
    temporary.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')
    temporary.replace(path)


def choice_metrics(group,scores):
    ranked=rerank(group['candidates'],scores)
    byrank={c['rank']:i for i,c in enumerate(group['candidates'])}
    first=ranked[0]['rank']
    offered=[c['rank'] for c in offered_choices(group['candidates'],scores)]
    return dict(scores=np.asarray(scores).tolist(),first_original_rank=first,first_iou=float(group['targets'][byrank[first]]),offered_original_ranks=offered,offered_best_iou=float(max(group['targets'][byrank[r]] for r in offered)))


def summary(rows,method):
    values=[r['methods'][method] for r in rows]
    hits=sum(v['first_iou']>=.5 for v in values)
    return dict(sources=len(rows),hits=hits,recall_iou_05=hits/len(rows),mean_first_iou=sum(v['first_iou'] for v in values)/len(rows),hits_iou_07=sum(v['first_iou']>=.7 for v in values),offered_coverage_hits=sum(v['offered_best_iou']>=.5 for v in values))


def run(groups,outer,inner,output,check_stop,provenance):
    output=Path(output);(output/'models').mkdir(exist_ok=False)
    groups=sorted(groups,key=lambda g:g['source'])
    ids=[g['source'] for g in groups]
    if len(ids)!=len(set(ids)) or set(ids)!=set(outer) or set(outer.values())!={0,1,2,3}:
        raise ValueError('Source overlap or incomplete outer partition')
    byid={g['source']:g for g in groups}
    save(output/'folds.json',dict(outer=outer,inner=inner))
    fits=[];selections=[];rows=[]
    def fit(train,held,alpha,family,name):
        check_stop()
        training_ids=[g['source'] for g in train];held_ids=[g['source'] for g in held]
        if set(training_ids)&set(held_ids):raise ValueError('Fitting/heldout source leakage')
        model=fit_ridge(train,alpha,family)
        model.update(heldout_sources=held_ids,fit_name=name,provenance=provenance)
        fits.append(dict(name=name,family=family,alpha=alpha,fit_sources=training_ids,heldout_sources=held_ids,objective=model['objective']))
        save(output/'fit-trace.json',fits)
        save(output/'fit-progress.json',dict(completed=len(fits),planned=104,last_fit=name))
        return model
    for fold in range(4):
        train=[g for g in groups if outer[g['source']]!=fold]
        held=[g for g in groups if outer[g['source']]==fold]
        inner_map=inner[str(fold)]
        if set(inner_map)!={g['source'] for g in train} or set(inner_map.values())!={0,1,2}:
            raise ValueError('Inner sources differ from outer fitting partition')
        outer_models={}
        for family in ['geometry','semantic']:
            candidates=[];all_inner={}
            for alpha in ALPHAS:
                predictions={}
                for split in range(3):
                    tr=[g for g in train if inner_map[g['source']]!=split]
                    va=[g for g in train if inner_map[g['source']]==split]
                    model=fit(tr,va,alpha,family,f'outer{fold}-{family}-alpha{alpha}-inner{split}')
                    for group in va:predictions[group['source']]=predict(model,group[family]).tolist()
                if set(predictions)!={g['source'] for g in train}:raise ValueError('Missing inner OOF source')
                outcomes=[choice_metrics(g,predictions[g['source']]) for g in train]
                hits=sum(v['first_iou']>=.5 for v in outcomes)
                mean=sum(v['first_iou'] for v in outcomes)/len(outcomes)
                candidates.append(dict(alpha=alpha,hits=hits,mean_first_iou=mean,sources=len(train)))
                all_inner[str(alpha)]=predictions
            chosen=max(candidates,key=lambda c:(c['hits'],c['mean_first_iou'],c['alpha']))
            selections.append(dict(outer=fold,family=family,selected_alpha=chosen['alpha'],candidates=candidates))
            save(output/f'inner-OOF-outer{fold}-{family}.json',all_inner)
            save(output/'selection.json',selections)
            model=fit(train,held,chosen['alpha'],family,f'outer{fold}-{family}-refit')
            path=output/f'models/outer{fold}-{family}.json';save(path,model)
            reloaded=json.loads(path.read_text())
            for group in held:np.testing.assert_array_equal(predict(model,group[family]),predict(reloaded,group[family]))
            outer_models[family]=reloaded
        for group in held:
            check_stop()
            scores=dict(original=[c['score'] for c in group['candidates']],cosine=group['cosine'],geometry=predict(outer_models['geometry'],group['geometry']),semantic=predict(outer_models['semantic'],group['semantic']))
            rows.append(dict(source=group['source'],outer=fold,candidates=group['candidates'],targets=group['targets'].tolist(),raw_best_iou=float(max(group['targets'])),methods={method:choice_metrics(group,value) for method,value in scores.items()}))
        save(output/'predictions.json',rows)
    if len(fits)!=104 or len(rows)!=len(groups) or len({r['source'] for r in rows})!=len(groups):raise ValueError('Incomplete comparison')
    check_stop()
    rows.sort(key=lambda r:r['source']);save(output/'predictions.json',rows)
    metrics={method:summary(rows,method) for method in ['original','cosine','geometry','semantic']}
    controls=['original','cosine','geometry']
    control=max(controls,key=lambda method:(metrics[method]['hits'],metrics[method]['mean_first_iou'],-controls.index(method)))
    semantic=metrics['semantic'];baseline=metrics[control]
    hit_difference=np.array([float(r['methods']['semantic']['first_iou']>=.5)-float(r['methods'][control]['first_iou']>=.5) for r in rows])
    iou_difference=np.array([r['methods']['semantic']['first_iou']-r['methods'][control]['first_iou'] for r in rows])
    rng=np.random.default_rng(447);indices=rng.integers(0,len(rows),size=(10000,len(rows)))
    intervals=[np.percentile(values[indices].mean(axis=1),[2.5,97.5]).tolist() for values in [hit_difference,iou_difference]]
    check_stop()
    paired=dict(comparator=control,gained=int((hit_difference>0).sum()),lost=int((hit_difference<0).sum()),unchanged=int((hit_difference==0).sum()),net_hits=int(hit_difference.sum()),hit_difference=float(hit_difference.mean()),mean_iou_difference=float(iou_difference.mean()),hit_difference_interval=intervals[0],mean_iou_difference_interval=intervals[1],bootstrap_seed=447,resamples=10000,interval_kind='paired source percentile 95%; selected comparator fixed; exploratory conditional on reused development and overlapping fitting sets')
    result=dict(status='complete',source_count=len(rows),fits_completed=len(fits),metrics=metrics,strongest_control=control,paired=paired,advancement_pass=semantic['hits']-baseline['hits']>=8 and semantic['mean_first_iou']>=baseline['mean_first_iou'],advancement_rule='at least eight more hits; no decrease in unrounded mean first IoU',raw_coverage_hits=sum(r['raw_best_iou']>=.5 for r in rows),per_fold={str(fold):{method:summary([r for r in rows if r['outer']==fold],method) for method in metrics} for fold in range(4)},selected_alphas=selections,outer_model_count=8,final_deployment_refit=False,official_finals_scored=False,exploratory_development_only=True,provenance=provenance)
    save(output/'result.json',result)
    return result
