"""Deterministic box-constrained Newton readout optimization on fixed features.

The Hessian floor stabilizes quadratic subproblems only. Acceptance and the
unchanged outward-Decimal certificate use the original uniform-positive CE.
"""
import argparse
import json
import math
from pathlib import Path
import sys
import time

import numpy as np

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src'))
from clarify_video.intent_internal_optimizer import RESPONSES,_validated,certificate,objective_gradient


def objective_gradient_hessian(weights,features,cases):
    """Equal-episode objective, derivative and centered covariance response blocks."""
    weights=np.asarray(weights,dtype=np.float64)
    gradient=np.zeros_like(weights);hessian=np.zeros((len(weights),weights.shape[1],weights.shape[1]));loss=0.
    for case in cases:
        channel=0 if len(weights)==1 else RESPONSES.index(case['response'])
        h=np.asarray(features[case['source']],dtype=np.float64)
        logits=h@weights[channel];maximum=float(logits.max());exponential=np.exp(logits-maximum)
        total=float(exponential.sum());p=exponential/total;positive=case['positive_indices']
        mean=h.T@p;centered=h-mean
        loss+=maximum+math.log(total)-float(logits[positive].mean())
        gradient[channel]+=mean-h[positive].mean(axis=0)
        hessian[channel]+=(centered*p[:,None]).T@centered
    count=len(cases)
    return loss/count,gradient/count,hessian/count


def _qp_kkt(p,gradient,hessian,lower,upper):
    derivative=gradient+hessian@p
    residual=derivative.copy()
    residual[p==lower]=np.minimum(derivative[p==lower],0.)
    residual[p==upper]=np.maximum(derivative[p==upper],0.)
    return float(np.max(np.abs(residual)))


def box_quadratic(hessian,gradient,lower,upper,check=lambda:None,max_updates=512):
    """Primal active-set solution of g·p+½pᵀHp within the true step box."""
    hessian=np.asarray(hessian,dtype=np.float64);gradient=np.asarray(gradient,dtype=np.float64)
    lower=np.asarray(lower,dtype=np.float64);upper=np.asarray(upper,dtype=np.float64)
    if (not np.isfinite(hessian).all() or not np.isfinite(gradient).all() or not np.isfinite(lower).all()
            or not np.isfinite(upper).all() or np.any(lower>0) or np.any(upper<0) or np.any(lower>=upper)):
        raise ValueError('Finite quadratic and a step box containing zero required')
    p=np.zeros_like(gradient);active=np.zeros(len(p),dtype=np.int8)
    active[p==lower]=-1;active[p==upper]=1
    tolerance=1e-11*max(1.,float(np.max(np.abs(gradient))))
    repair_tolerance=64*np.finfo(float).eps*max(1.,float(np.max(np.abs(lower))),float(np.max(np.abs(upper))))
    released=activated=repairs=0;status='inner_limit';error=None
    for iteration in range(max_updates):
        check();free=np.flatnonzero(active==0);derivative=gradient+hessian@p;direction=np.zeros_like(p)
        if len(free):
            try:direction[free]=np.linalg.solve(hessian[np.ix_(free,free)],-derivative[free])
            except np.linalg.LinAlgError as failure:
                status='linear_solve_failed';error=str(failure);break
        if not np.isfinite(direction).all():status='nonfinite_direction';break
        if np.max(np.abs(direction))<=tolerance:
            violations=np.where(active==-1,-derivative,np.where(active==1,derivative,0.))
            largest=float(violations.max())
            if largest>tolerance:
                # np.argmax picks the smallest coordinate for an exact tie.
                active[int(violations.argmax())]=0;released+=1;continue
            status='optimal' if (not len(free) or np.max(np.abs(derivative[free]))<=tolerance) else 'numerical_stationarity'
            break
        alpha=1.;blocker=None;side=0
        for j in free:
            if direction[j]>0:ratio=(upper[j]-p[j])/direction[j];candidate_side=1
            elif direction[j]<0:ratio=(lower[j]-p[j])/direction[j];candidate_side=-1
            else:continue
            if ratio<alpha or ratio==alpha and ratio<1 and (blocker is None or j<blocker):
                alpha=float(ratio);blocker=int(j);side=candidate_side
        if not math.isfinite(alpha) or alpha<0:status='invalid_feasible_step';break
        trial=p+alpha*direction
        if blocker is not None:trial[blocker]=upper[blocker] if side==1 else lower[blocker]
        violation=max(float(np.max(lower-trial)),float(np.max(trial-upper)),0.)
        if violation>repair_tolerance:status='feasibility_roundoff';break
        if violation:
            # Repair at most floating-point bound roundoff after a feasible active-set step;
            # this is not clipping an unconstrained Newton solution.
            trial=np.minimum(upper,np.maximum(lower,trial));repairs+=1
        p=trial
        if blocker is not None:active[blocker]=side;activated+=1
    return dict(direction=p.tolist(),status=status,updates=iteration+1,released_constraints=released,
                activated_constraints=activated,roundoff_repairs=repairs,
                kkt_residual=_qp_kkt(p,gradient,hessian,lower,upper),linear_error=error)


def _armijo(weights,direction,gradient,loss,bound,evaluate,check=lambda:None):
    slope=float(np.sum(gradient*direction))
    if not np.isfinite(direction).all() or not math.isfinite(slope) or slope>=0:
        return dict(accepted=False,reason='no_finite_descent',evaluations=0,trials=0)
    alpha=1.;evaluations=0;roundoff_repairs=0
    repair_tolerance=64*np.finfo(float).eps*max(1.,bound)
    for backtracks in range(40):
        check();trial=weights+alpha*direction
        violation=max(float(np.max(np.abs(trial)))-bound,0.)
        if not np.isfinite(trial).all() or violation>repair_tolerance:
            alpha*=.5;continue
        if violation:trial=np.minimum(bound,np.maximum(-bound,trial));roundoff_repairs+=1
        if np.array_equal(trial,weights):
            return dict(accepted=False,reason='numerical_stall',evaluations=evaluations,backtracks=backtracks,trials=backtracks+1)
        actual_slope=float(np.sum(gradient*(trial-weights)))
        if not math.isfinite(actual_slope) or actual_slope>=0:
            alpha*=.5;continue
        value,new_gradient=evaluate(trial);evaluations+=1
        if math.isfinite(value) and np.isfinite(new_gradient).all() and value<=loss+1e-4*actual_slope:
            return dict(accepted=True,reason='armijo',weights=trial,loss=value,gradient=new_gradient,
                        alpha=alpha,directional_derivative=slope,evaluations=evaluations,
                        actual_directional_derivative=actual_slope,trials=backtracks+1,
                        backtracks=backtracks,roundoff_repairs=roundoff_repairs)
        alpha*=.5
    return dict(accepted=False,reason='armijo_limit',evaluations=evaluations,backtracks=39,trials=40)


class _OptimizationLimit(Exception):
    def __init__(self,reason):self.reason=reason


def _working_gap(weights,gradient,bound):
    return max(0.,float(np.sum(gradient*weights)+bound*np.abs(gradient).sum()))


def optimize(features,cases,initial,bound=1000.,channels=3,max_seconds=240.,maxiter=200):
    if (channels not in [1,3] or not math.isfinite(max_seconds) or not 0<=max_seconds<=240
            or not isinstance(maxiter,int) or not 0<maxiter<=200):
        raise ValueError('One/three channels, at most240seconds and200outersteps required')
    weights,features=_validated(initial,features,cases,bound)
    if len(weights)!=channels:raise ValueError('Warm-start channel count differs')
    weights=weights.copy();started=time.monotonic();evaluations=0;accepted=0;fallbacks=0
    history=[];conditioning=[];steps=[];limit=None;reason='iteration_limit'
    def check():
        if time.monotonic()-started>=max_seconds:raise _OptimizationLimit('runtime_limit')
        if evaluations>=10000:raise _OptimizationLimit('objective_evaluation_limit')
    def evaluate(point):
        nonlocal evaluations
        check();value,derivative=objective_gradient(point,features,cases);evaluations+=1
        return value,derivative
    # Initial diagnostics remain defined even when the requested runtime is already exhausted.
    loss,gradient=objective_gradient(weights,features,cases);evaluations+=1
    initial_objective=loss;initial_gap=_working_gap(weights,gradient,bound);history.append(loss)
    try:
        for outer in range(maxiter):
            check()
            if _working_gap(weights,gradient,bound)<=5e-4:reason='working_gap_reached';break
            loss,gradient,hessians=objective_gradient_hessian(weights,features,cases);evaluations+=1
            check();direction=np.zeros_like(weights);quadratics=[];largest_eigenvalue=0.
            for channel,hessian in enumerate(hessians):
                check();eigenvalues,eigenvectors=np.linalg.eigh((hessian+hessian.T)*.5)
                maximum=max(0.,float(eigenvalues[-1]));largest_eigenvalue=max(largest_eigenvalue,maximum)
                floor=max(1e-12,1e-10*maximum)
                stabilized=(eigenvectors*np.maximum(eigenvalues,floor))@eigenvectors.T
                stabilized=(stabilized+stabilized.T)*.5
                conditioning.append(dict(outer_step=outer+1,channel=channel,eigenvalues=eigenvalues.tolist(),
                                         spectral_floor=floor,stabilized_condition_bound=max(maximum,floor)/floor,
                                         raised_eigenvalues=int(np.sum(eigenvalues<floor))))
                quadratic=box_quadratic(stabilized,gradient[channel],-bound-weights[channel],bound-weights[channel],check)
                direction[channel]=quadratic.pop('direction');quadratics.append(quadratic)
            search=_armijo(weights,direction,gradient,loss,bound,evaluate,check)
            method='newton'
            if not search['accepted']:
                fallbacks+=1;method='projected_gradient'
                lipschitz=max(1e-12,largest_eigenvalue)
                projected=np.minimum(bound,np.maximum(-bound,weights-gradient/lipschitz))-weights
                newton_reason=search['reason']
                search=_armijo(weights,projected,gradient,loss,bound,evaluate,check)
            else:newton_reason=None
            step=dict(outer_step=outer+1,method=method,quadratics=quadratics,newton_failure=newton_reason,
                      accepted=search['accepted'],reason=search['reason'],backtracks=search.get('backtracks',0),trials=search['trials'])
            if not search['accepted']:
                steps.append(step);reason='line_search_failed';break
            weights=search['weights'];loss=search['loss'];gradient=search['gradient'];accepted+=1
            step.update(alpha=search['alpha'],directional_derivative=search['directional_derivative'],
                        actual_directional_derivative=search['actual_directional_derivative'],
                        roundoff_repairs=search['roundoff_repairs'],objective=loss,working_gap=_working_gap(weights,gradient,bound))
            steps.append(step);history.append(loss)
        else:limit='iteration_limit'
    except _OptimizationLimit as stopped:
        limit=stopped.reason;reason=stopped.reason
    optimization_seconds=time.monotonic()-started
    checked=certificate(weights,features,cases,bound)
    metadata=dict(method='box-constrained exact-Hessian Newton',initialization='provided warm start',solver_calls=1,
                  maxiter=maxiter,max_objective_evaluations=10000,max_inner_updates=512,max_backtracks=39,max_line_search_trials=40,
                  time_limit_seconds=max_seconds,armijo_c1=1e-4,accepted_steps=accepted,fallbacks=fallbacks,
                  evaluations=evaluations,limit=limit,termination=reason,endpoint='last_accepted_feasible',
                  success=reason=='working_gap_reached',optimization_seconds=optimization_seconds,
                  starting_objective=initial_objective,starting_working_gap=initial_gap,
                  final_working_gap=_working_gap(weights,gradient,bound))
    return dict(weights=weights.tolist(),solvermetadata=metadata,certificate=checked,adequate=checked['adequate'],
                objective_history=history,conditioning_diagnostics=conditioning,step_diagnostics=steps,
                solver_calls=1,coefficient_bound=bound,objective='equal-episode uniform-positive cross-entropy')


def _ill_conditioned():
    features={'synthetic':np.array([[1.,0.,0.,0.],[1.,0.,.001,.001],
                                  [1.,1.,0.,0.],[1.,1.,.001,.001]])}
    cases=[]
    for response in RESPONSES:
        for target,count in enumerate([2,3,6,9]):
            cases.extend(dict(source='synthetic',response=response,positive_indices=[target]) for _ in range(count))
    return features,cases


def fixture(scenario):
    if scenario in ['armijo_cap','armijo_roundoff']:
        features={'synthetic':np.eye(2)};cases=[dict(source='synthetic',response='earlier',positive_indices=[0])]
        weights=np.zeros((1,2)) if scenario=='armijo_cap' else np.ones((1,2))
        direction=np.array([[1e15,-1e15]]) if scenario=='armijo_cap' else np.array([[1e-15,-1e-15]])
        loss,gradient=objective_gradient(weights,features,cases)
        result=_armijo(weights,direction,gradient,loss,1000. if scenario=='armijo_cap' else 1.,lambda w:objective_gradient(w,features,cases))
        if result['accepted']:
            result['independent_actual_slope']=float(np.sum(gradient*(result['weights']-weights)))
            result['weights']=result['weights'].tolist();result['gradient']=result['gradient'].tolist()
        return result
    if scenario=='fallback':
        features={'synthetic':np.eye(2)}
        cases=[dict(source='synthetic',response=r,positive_indices=[0]) for r in RESPONSES]
        original=globals()['box_quadratic']
        def synthetic_failure(h,g,lower,upper,check=lambda:None,max_updates=512):
            return dict(direction=np.zeros_like(g).tolist(),status='synthetic_incomplete_direction',updates=1,kkt_residual=float(np.max(np.abs(g))))
        # Explicit CLI-only recovery injection; restored before returning and never
        # exposed as an option of the scientific optimize() entrypoint.
        globals()['box_quadratic']=synthetic_failure
        try:return optimize(features,cases,np.zeros((3,2)),bound=1.)
        finally:globals()['box_quadratic']=original
    if scenario in ['qp_coupled','qp_release']:
        h=np.array([[2.,1.],[1.,2.]])
        return box_quadratic(h,np.array([-3.,-1.]) if scenario=='qp_coupled' else np.array([1.,-1.]),
                             np.array([-1.,-1.]) if scenario=='qp_coupled' else np.array([-2.,-1.]),
                             np.array([1.,1.]) if scenario=='qp_coupled' else np.array([0.,1.]))
    if scenario=='numerical_stall':
        features={'synthetic':np.eye(2)};cases=[dict(source='synthetic',response='earlier',positive_indices=[0])]
        w=np.array([[1.,1.]]);f,g=objective_gradient(w,features,cases)
        return _armijo(w,np.array([[1e-20,0.]]),g,f,1000.,lambda v:objective_gradient(v,features,cases))
    if scenario=='derivatives':
        features,cases=_ill_conditioned();w=np.array([[.1,.2,.3,.4],[.2,.1,.4,.3],[.3,.4,.1,.2]])
        f,g,h=objective_gradient_hessian(w,features,cases);old_f,old_g=objective_gradient(w,features,cases)
        error=0.;cross=0.;epsilon=1e-5
        for r in range(3):
            for j in range(4):
                plus=w.copy();minus=w.copy();plus[r,j]+=epsilon;minus[r,j]-=epsilon
                fd=(objective_gradient(plus,features,cases)[1]-objective_gradient(minus,features,cases)[1])/(2*epsilon)
                error=max(error,float(np.max(np.abs(fd[r]-h[r,:,j]))))
                cross=max(cross,max(float(np.max(np.abs(fd[k]))) for k in range(3) if k!=r))
        base={'synthetic':np.eye(2)}
        weighted=[dict(source='synthetic',response='earlier',positive_indices=[0]) for _ in range(100)]
        weighted.extend(dict(source='synthetic',response='overlap',positive_indices=[1]) for _ in range(40))
        weighted_h=objective_gradient_hessian(np.zeros((3,2)),base,weighted)[2]
        covariance=np.array([[.25,-.25],[-.25,.25]])
        frequency=max(float(np.max(np.abs(weighted_h[0]-covariance*100/140))),
                      float(np.max(np.abs(weighted_h[2]-covariance*40/140))),float(np.max(np.abs(weighted_h[1]))))
        return dict(hessian_finite_difference_max_error=error,objective_gradient_agreement_max_error=max(abs(f-old_f),float(np.max(np.abs(g-old_g)))),
                    minimum_hessian_eigenvalue=min(float(np.linalg.eigvalsh(v).min()) for v in h),response_cross_block_max_error=cross,
                    constant_column_max_error=float(np.max(np.abs(h[:,0,:]))),duplicate_column_max_error=float(np.max(np.abs(h[:,2,:]-h[:,3,:]))),
                    frequency_weight_error=frequency)
    if scenario=='active_bounds':
        features={'synthetic':np.array([[1.,0.],[1.,1.]])};cases=[]
        for response in RESPONSES:
            cases.extend(dict(source='synthetic',response=response,positive_indices=[target]) for target in [0]+[1]*9)
        return optimize(features,cases,np.zeros((3,2)),bound=1.)
    features,cases=_ill_conditioned();initial=np.zeros((3,4))
    if scenario=='infeasible_start':initial[0,0]=1000.1
    return optimize(features,cases,initial,max_seconds=0. if scenario=='timeout' else 240.)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture',choices=['ill_conditioned','active_bounds','qp_coupled','qp_release','derivatives','timeout','numerical_stall','infeasible_start','armijo_cap','armijo_roundoff','fallback'],required=True)
    print(json.dumps(fixture(parser.parse_args().fixture),indent=2,allow_nan=False))
