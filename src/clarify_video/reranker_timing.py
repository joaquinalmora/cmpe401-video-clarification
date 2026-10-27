"""Feasibility only: fixed cached features and synthetic ridge benchmarks."""
import json
from pathlib import Path
import time


def save(path, value):
    temporary=Path(path).with_suffix('.tmp')
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')
    temporary.replace(path)


def measure(rows, projection_loader, feature_loader, output, check_stop, synthetic=False):
    """No reference access; production dimensions/cost shape fixed independently."""
    started=time.perf_counter()
    import numpy as np
    from .reranker import candidate_features, fit_ridge, predict
    output=Path(output)
    check_stop()
    projection=projection_loader()
    dimension=2 if synthetic else 512
    if projection.shape!=(dimension,dimension) or not np.isfinite(projection).all():
        raise ValueError('Invalid CLIP text projection')
    load_seconds=time.perf_counter()-started
    begin=time.perf_counter()
    features=[]
    for index,row in enumerate(rows):
        check_stop()
        video,text=feature_loader(row)
        if video.ndim!=2 or text.ndim!=2 or video.shape[1]!=dimension or text.shape[1]!=dimension or not 0<len(video)<=75 or not 0<len(text)<=77 or not np.isfinite(text).all():
            raise ValueError('Invalid production feature dimensions')
        x=candidate_features(row['candidates'],row['duration'],video,text,projection)
        features.append(x)
        save(output/'feature-progress.json',dict(completed=index+1,planned=len(rows),last_source=row['source_video_id']))
    np.savez_compressed(output/'features.npz', geometry=np.stack([x['geometry'] for x in features]), semantic=np.stack([x['semantic'] for x in features]), cosine=np.stack([x['cosine'] for x in features]))
    save(output/'feature-identities.json',dict(sources=[r['source_video_id'] for r in rows],candidates=[r['candidates'] for r in rows],references_used=False))
    feature_seconds=time.perf_counter()-begin
    fits=[]
    ntrain,dp,npredict=(30,7,10) if synthetic else (3000,517,1000)
    for seed in [448,449,450]:
        check_stop()
        rng=np.random.default_rng(seed)
        x=rng.normal(size=(ntrain,dp));y=rng.uniform(size=ntrain);held=rng.normal(size=(npredict,dp))
        groups=[dict(source=f'synthetic-{j//10}',semantic=x[j:j+10],targets=y[j:j+10]) for j in range(0,ntrain,10)]
        begin=time.perf_counter()
        model=fit_ridge(groups,.001,'semantic')
        predicted=predict(model,held)
        if not np.isfinite(predicted).all():
            raise ValueError('Synthetic benchmark produced invalid predictions')
        fits.append(time.perf_counter()-begin)
        save(output/'benchmark-progress.json',dict(completed=len(fits),planned=3,fit_seconds=fits))
    check_stop()
    begin=time.perf_counter()
    save(output/'synthetic-model.json',model)
    loaded=json.loads((output/'synthetic-model.json').read_text())
    np.testing.assert_array_equal(predicted,predict(loaded,held))
    json_seconds=time.perf_counter()-begin
    projection_seconds=2*(load_seconds+(399/32)*feature_seconds+104*max(fits)+8*json_seconds)+90
    result=dict(status='complete',synthetic_only=synthetic,quality_metrics_computed=False,real_reference_targets_computed=False,real_models_fitted=0,features_completed=len(rows),load_seconds=load_seconds,feature_seconds=feature_seconds,fit_seconds=fits,json_seconds=json_seconds,reload_exact=True,projected_scientific_seconds=projection_seconds,proposed_scientific_cap_seconds=1800,feasibility_pass=projection_seconds<=1800,scientific_run_authorized=False,cache_warmth='Existing local caches; filesystem cache state uncontrolled; no forced cold run.',synthetic_shape=dict(train=ntrain,features=dp,predict=npredict),synthetic_seeds=[448,449,450])
    save(output/'result.json',result)
    return result
