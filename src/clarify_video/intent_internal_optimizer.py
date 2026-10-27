"""Internal-study convex readout optimization with outward Decimal diagnostics.

Only synthetic fixtures are exposed by this module's command line. Real study
inputs, supervision boundaries and immutable execution budgets belong to its runner.
"""
import argparse
from decimal import Context,Decimal,ROUND_CEILING,ROUND_FLOOR,ROUND_HALF_EVEN
import json
import math
import time

import numpy as np

RESPONSES=['earlier','later','overlap']
ALLOWANCE=1e-7
GAP_TOLERANCE=1e-3


def _validated(weights,features,cases,bound):
    weights=np.asarray(weights,dtype=np.float64)
    if not math.isfinite(bound) or not 0<bound<=1000 or weights.ndim!=2 or weights.shape[0] not in [1,3] or not 0<weights.shape[1]<=32:
        raise ValueError('One or three readout vectors, dimension≤32 and box radius≤1000 required')
    if not np.isfinite(weights).all() or np.max(np.abs(weights))>bound:
        raise ValueError('Strict finite coefficient-box feasibility required')
    if not 0<len(cases)<=140:
        raise ValueError('One to140 complete episodes required')
    normalized={}
    for source,values in features.items():
        h=np.asarray(values,dtype=np.float64)
        if h.ndim!=2 or h.shape[1]!=weights.shape[1] or not 0<len(h)<=2860 or not np.isfinite(h).all() or np.min(h)<0 or np.max(h)>100:
            raise ValueError('Supported frozen ReLU features require C≤2860 and values in[0,100]')
        normalized[source]=h
    for case in cases:
        if case['response'] not in RESPONSES:
            raise ValueError('Known categorical response required')
        positives=case['positive_indices']
        if not positives or len(positives)!=len(set(positives)) or any(not isinstance(i,(int,np.integer)) or not 0<=i<len(normalized[case['source']]) for i in positives):
            raise ValueError('Nonempty unique fixed positive-candidate indices required')
    return weights,normalized


def objective_gradient(weights,features,cases):
    """Equal-episode uniform-positive CE and its analytic derivative."""
    weights=np.asarray(weights,dtype=np.float64)
    gradient=np.zeros_like(weights);loss=0.
    for case in cases:
        channel=0 if weights.shape[0]==1 else RESPONSES.index(case['response']);h=np.asarray(features[case['source']],dtype=np.float64)
        logits=h@weights[channel];maximum=float(logits.max());exponential=np.exp(logits-maximum)
        total=float(exponential.sum());p=exponential/total;positive=case['positive_indices']
        loss+=maximum+math.log(total)-float(logits[positive].mean())
        gradient[channel]+=h.T@p-h[positive].mean(axis=0)
    return loss/len(cases),gradient/len(cases)


class _Intervals:
    """Outward-rounded arithmetic on exact-from-float Decimal inputs."""
    def __init__(self):
        self.lo=Context(prec=60,rounding=ROUND_FLOOR,Emin=-999999999,Emax=999999999)
        self.hi=Context(prec=60,rounding=ROUND_CEILING,Emin=-999999999,Emax=999999999)
        self.near=Context(prec=60,rounding=ROUND_HALF_EVEN,Emin=-999999999,Emax=999999999)
        self.zero=(Decimal(0),Decimal(0))

    def add(self,a,b):return self.lo.add(a[0],b[0]),self.hi.add(a[1],b[1])
    def sub(self,a,b):return self.lo.subtract(a[0],b[1]),self.hi.subtract(a[1],b[0])
    def scale(self,a,b):
        if b>=0:return self.lo.multiply(a[0],b),self.hi.multiply(a[1],b)
        return self.lo.multiply(a[1],b),self.hi.multiply(a[0],b)
    def divide(self,a,b):
        # All denominators here are strictly positive probability sums/counts.
        if b[0]<=0:raise ArithmeticError('Positive interval denominator required')
        combinations=[self.lo.divide(x,y) for x in a for y in b]
        lower=min(combinations)
        combinations=[self.hi.divide(x,y) for x in a for y in b]
        return lower,max(combinations)
    def exp(self,a):
        # Decimal exp/ln are nearest-rounded regardless of context rounding.
        # Enlarge one representable value in each direction to enclose them.
        return self.lo.next_minus(self.near.exp(a[0])),self.hi.next_plus(self.near.exp(a[1]))
    def ln(self,a):return self.lo.next_minus(self.near.ln(a[0])),self.hi.next_plus(self.near.ln(a[1]))


def _decimal(value):return Decimal.from_float(float(value))
def _upper_float(value):return math.nextafter(float(value),math.inf)
def _lower_float(value):return math.nextafter(float(value),-math.inf)


def certificate(weights,features,cases,bound=1000.):
    """Recompute objective/gradient with outward intervals, then a convex box gap.

    This is a documented numerical certificate, not a formal verified-arithmetic
    proof. The transcript retains every objective/gradient enclosure and the
    explicitly calculated uncertainty budget.
    """
    weights,features=_validated(weights,features,cases,bound)
    iv=_Intervals();dimension=weights.shape[1];count=Decimal(len(cases));box=_decimal(bound)
    dw=[[_decimal(v) for v in row] for row in weights]
    dh={s:[[_decimal(v) for v in row] for row in h] for s,h in features.items()}
    f=iv.zero;g=[[iv.zero for _ in range(dimension)] for _ in range(weights.shape[0])]
    for case in cases:
        channel=0 if weights.shape[0]==1 else RESPONSES.index(case['response']);h=dh[case['source']];positive=case['positive_indices'];k=Decimal(len(positive))
        logits=[]
        for row in h:
            value=iv.zero
            for x,w in zip(row,dw[channel]):
                if x and w:value=iv.add(value,iv.scale((x,x),w))
            logits.append(value)
        shift=max(v[1] for v in logits)
        exponential=[iv.exp(iv.sub(v,(shift,shift))) for v in logits]
        z=iv.zero
        for value in exponential:z=iv.add(z,value)
        log_z=iv.add((shift,shift),iv.ln(z));mean_logit=iv.zero
        for index in positive:mean_logit=iv.add(mean_logit,logits[index])
        f=iv.add(f,iv.sub(log_z,iv.divide(mean_logit,(k,k))))
        probabilities=[iv.divide(value,z) for value in exponential]
        for j in range(dimension):
            expected=iv.zero;target_mean=iv.zero
            for row,p in zip(h,probabilities):
                if row[j]:expected=iv.add(expected,iv.scale(p,row[j]))
            for index in positive:
                x=h[index][j]
                if x:target_mean=iv.add(target_mean,(x,x))
            g[channel][j]=iv.add(g[channel][j],iv.sub(expected,iv.divide(target_mean,(k,k))))
    f=iv.divide(f,(count,count))
    g=[[iv.divide(value,(count,count)) for value in row] for row in g]
    point_f,point_g=objective_gradient(weights,features,cases)
    eta=Decimal(0);gap_upper=Decimal(0);point_gap=iv.zero
    for r in range(weights.shape[0]):
        for j in range(dimension):
            low,high=g[r][j];point=_decimal(point_g[r,j]);w=dw[r][j]
            error=max(iv.hi.subtract(point,low),iv.hi.subtract(high,point))
            eta=iv.hi.add(eta,error)
            # g*w+B*abs(g) is convex in g, so the maximum on an enclosure
            # occurs at one of its endpoints. This directly bounds the true gap.
            values=[iv.hi.add(iv.hi.multiply(v,w),iv.hi.multiply(box,v.copy_abs())) for v in [low,high]]
            gap_upper=iv.hi.add(gap_upper,max(values))
            point_gap=iv.add(point_gap,iv.add(iv.scale((point,point),w),iv.scale((point.copy_abs(),point.copy_abs()),box)))
    objective_width=iv.hi.subtract(f[1],f[0])
    point_objective=_decimal(point_f)
    objective_point_error=max(iv.hi.subtract(point_objective,f[0]),iv.hi.subtract(f[1],point_objective))
    float_gap=float(np.sum(point_g*weights)+bound*np.abs(point_g).sum())
    point_scalar=_decimal(float_gap)
    scalar_point_error=max(iv.hi.subtract(point_scalar,point_gap[0]),iv.hi.subtract(point_gap[1],point_scalar))
    gradient_contribution=iv.hi.multiply(iv.hi.multiply(Decimal(2),box),eta)
    arithmetic_uncertainty=iv.hi.add(gradient_contribution,iv.hi.add(objective_point_error,scalar_point_error))
    allowance=_decimal(ALLOWANCE);justified=arithmetic_uncertainty<=allowance
    direct_upper=max(Decimal(0),gap_upper)
    certified_upper=iv.hi.add(direct_upper,allowance)
    lower=iv.lo.subtract(f[0],certified_upper)
    objective_mid=iv.near.divide(iv.near.add(f[0],f[1]),Decimal(2))
    return dict(kind='outward-Decimal numerical convex-gap certificate',decimal_precision=60,
                decimal_objective=float(objective_mid),objective_lower_bound=_lower_float(f[0]),objective_upper_bound=_upper_float(f[1]),
                lower_bound=_lower_float(lower),certified_gap_upper_bound=_upper_float(certified_upper),
                numerical_allowance=ALLOWANCE,numerical_allowance_justified=bool(justified),
                adequate=bool(justified and certified_upper<=_decimal(GAP_TOLERANCE)),gap_tolerance=GAP_TOLERANCE,
                gradient_l1_point_error_upper_bound=_upper_float(eta),gradient_gap_uncertainty_upper_bound=_upper_float(gradient_contribution),
                objective_interval_width_upper_bound=_upper_float(objective_width),
                objective_point_error_upper_bound=_upper_float(objective_point_error),scalar_gap_roundoff_upper_bound=_upper_float(scalar_point_error),
                arithmetic_uncertainty_upper_bound=_upper_float(arithmetic_uncertainty),
                objective_interval=[str(f[0]),str(f[1])],gradient_intervals=[[[str(v[0]),str(v[1])] for v in row] for row in g],
                decimal_gap_upper=str(direct_upper),float64_objective=point_f,
                float64_gradient=point_g.tolist(),float64_gap=float_gap,
                strict_box_feasible=True,coefficient_bound=bound,
                rounding_contract='Exact Decimal.from_float inputs; directed algebra; nearest-rounded exp/ln widened by adjacent values; explicit2Bη plus scalar uncertainty check.')


class _RuntimeLimit(Exception):pass


def optimize(features,cases,bound=1000.,channels=3,max_seconds=210.,maxiter=2000):
    from scipy.optimize import minimize
    if not math.isfinite(max_seconds) or not 0<=max_seconds<=210 or not isinstance(maxiter,int) or not 0<maxiter<=2000:
        raise ValueError('Fixed optimization limits require seconds≤210 and iterations≤2000')
    dimension=np.asarray(next(iter(features.values()))).shape[1]
    initial=np.zeros((channels,dimension));initial,features=_validated(initial,features,cases,bound)
    last=initial.copy();evaluations=0;started=time.monotonic();limit=None
    def evaluate(flat):
        nonlocal last,evaluations
        if time.monotonic()-started>=max_seconds:raise _RuntimeLimit()
        w=np.asarray(flat,dtype=np.float64).reshape(initial.shape)
        if not np.isfinite(w).all() or np.max(np.abs(w))>bound:raise ValueError('Optimizer evaluated outside strict coefficient box')
        value,gradient=objective_gradient(w,features,cases);last=w.copy();evaluations+=1
        return value,gradient.ravel()
    metadata=dict(method='L-BFGS-B',initialization='zero',maxiter=maxiter,maxfun=10000,maxls=40,ftol=1e-15,gtol=1e-12,
                  time_limit_seconds=max_seconds,solver_calls=1)
    try:
        result=minimize(evaluate,initial.ravel(),jac=True,method='L-BFGS-B',bounds=[(-bound,bound)]*initial.size,
                        options=dict(maxiter=maxiter,maxfun=10000,maxls=40,ftol=1e-15,gtol=1e-12))
        if result.status==1:
            limit='iteration_or_function_limit';weights=last;endpoint='last_feasible_evaluated'
        else:
            weights=np.asarray(result.x).reshape(initial.shape);endpoint='solver_final'
        metadata.update(success=bool(result.success),status=int(result.status),message=str(result.message),iterations=int(result.nit))
    except _RuntimeLimit:
        limit='runtime_limit';weights=last;endpoint='last_feasible_evaluated'
        metadata.update(success=False,status=None,message='Fixed optimization runtime reached',iterations=None)
    metadata.update(limit=limit,endpoint=endpoint,evaluations=evaluations,optimization_seconds=time.monotonic()-started)
    checked=certificate(weights,features,cases,bound)
    return dict(weights=weights.tolist(),solvermetadata=metadata,certificate=checked,
                solver_calls=1,coefficient_bound=bound,objective='equal-episode uniform-positive cross-entropy',
                adequate=checked['adequate'])


def fixture(scenario):
    dimension=20 if scenario=='geometry' else 2
    base=np.zeros((2,dimension));base[0,0]=1.;base[1,1]=1.
    features={str(i):base.copy() for i in range(70)}
    cases=[]
    for source in features:
        for index,response in enumerate(['earlier','later']):
            cases.append(dict(source=source,response=response,
                              positive_indices=[0,1] if scenario=='large_uniform' else [index]))
    channels=1 if scenario=='blind' else 3
    value=optimize(features,cases,bound=1.,channels=channels,max_seconds=0. if scenario=='timeout' else 210.)
    weights=np.asarray(value['weights']);hits=0
    for case in cases:
        channel=0 if channels==1 else RESPONSES.index(case['response'])
        selected=int((features[case['source']]@weights[channel]).argmax())
        hits+=selected in case['positive_indices']
    value.update(fixture_source_count=70,fixture_episode_count=len(cases),fixture_hits=hits)
    return value


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture',choices=['large_uniform','conditional','blind','geometry','timeout'],required=True)
    print(json.dumps(fixture(parser.parse_args().fixture),indent=2,allow_nan=False))

