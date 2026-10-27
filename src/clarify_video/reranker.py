"""Frozen-proposal query-conditioned ridge reranking; no encoder or media access."""
import numpy as np
from .clip_fallback import project_query
from .interaction import select_choices
from .metrics import temporal_iou

ALPHAS = (.001, .01, .1, 1.)


def pool_window(video, start, end, duration):
    frames = np.asarray(video, dtype=np.float64)
    if frames.ndim != 2 or not len(frames) or not np.isfinite(frames).all():
        raise ValueError('Invalid cached video features')
    if not 0 <= start < end <= duration or not np.isfinite(duration):
        raise ValueError('Invalid candidate bounds')
    norms = np.linalg.norm(frames, axis=1)
    if np.any(norms == 0):
        raise ValueError('Zero frame embedding')
    edges = np.arange(len(frames)+1) * duration / len(frames)
    overlap = np.maximum(0., np.minimum(edges[1:], end)-np.maximum(edges[:-1], start))
    mean = (overlap @ (frames/norms[:, None])) / overlap.sum()
    norm = np.linalg.norm(mean)
    if norm == 0:
        raise ValueError('Zero pooled embedding')
    return mean/norm


def candidate_features(candidates, duration, video, text, projection):
    query = project_query(text, projection)
    geometry, products, cosine = [], [], []
    for c in candidates:
        pooled = pool_window(video, c['start'], c['end'], duration)
        if pooled.shape != query.shape or not np.isfinite(c['score']):
            raise ValueError('Invalid proposal score or embedding dimensions')
        geometry.append([c['score'], (c['rank']-1)/9., (c['start']+c['end'])/(2*duration), (c['end']-c['start'])/duration, duration/150.])
        products.append(pooled*query)
        cosine.append(float(pooled@query))
    geometry = np.asarray(geometry, dtype=np.float64)
    return dict(geometry=geometry, semantic=np.column_stack([geometry, products]), cosine=np.asarray(cosine))


def candidate_targets(candidates, references):
    return np.asarray([max(temporal_iou([c['start'], c['end']], ref) for ref in references) for c in candidates])


def fit_ridge(groups, alpha, family):
    """Each source has total weight one; normalize objective by source count."""
    if alpha not in ALPHAS or family not in ('geometry', 'semantic'):
        raise ValueError('Unfrozen ridge recipe')
    sources = [g['source'] for g in groups]
    if len(set(sources)) != len(sources) or not groups:
        raise ValueError('Training must contain unique sources')
    x = np.concatenate([g[family] for g in groups])
    y = np.concatenate([g['targets'] for g in groups])
    raw_weight = np.concatenate([np.full(len(g['targets']), 1./len(g['targets'])) for g in groups])
    offsets=np.cumsum([0]+[len(g['targets']) for g in groups])
    source_totals=[float(raw_weight[a:b].sum()) for a,b in zip(offsets[:-1],offsets[1:])]
    weight = raw_weight / len(groups)
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError('Nonfinite training data')
    mean = weight@x
    scale = np.sqrt(weight@((x-mean)**2))
    scale[scale < 1e-8] = 1.
    z = (x-mean)/scale
    bias = float(weight@y)
    weights = np.linalg.solve(z.T@(weight[:, None]*z)+alpha*np.eye(x.shape[1]), z.T@(weight*(y-bias)))
    predictions = z@weights+bias
    return dict(schema_version=1, feature_order=['original_score','original_zero_based_rank/9','center/D','width/D','D/150']+[f'candidate_query_product_{i}' for i in range(x.shape[1]-5)], objective_convention='source-average candidate-weighted MSE + alpha*sum(weights**2); unpenalized intercept', family=family, alpha=alpha, mean=mean.tolist(), scale=scale.tolist(), weights=weights.tolist(), bias=bias, fit_sources=sources, objective=float(weight@((predictions-y)**2)+alpha*(weights@weights)), source_weight_totals=source_totals)


def predict(model, features):
    features = np.asarray(features, dtype=np.float64)
    return ((features-np.asarray(model['mean']))/np.asarray(model['scale']))@np.asarray(model['weights'])+model['bias']


def rerank(candidates, scores):
    scores = np.asarray(scores, dtype=np.float64)
    if scores.shape != (len(candidates),) or not np.isfinite(scores).all():
        raise ValueError('Invalid reranking scores')
    order = sorted(range(len(candidates)), key=lambda i: (-scores[i], candidates[i]['rank'], i))
    return [dict(candidates[i], original_score=candidates[i]['score'], score=float(scores[i])) for i in order]


def offered_choices(candidates, scores):
    return select_choices(rerank(candidates, scores), limit=3)
