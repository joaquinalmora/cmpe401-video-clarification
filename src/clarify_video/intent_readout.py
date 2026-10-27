"""One L1-minimal conditional readout feasibility solve on frozen TRAIN features."""
import warnings
import numpy as np
from scipy.optimize import linprog
from scipy.optimize._highspy._core import _Highs,HighsStatus

RESPONSES=['earlier','later','overlap']


def solver_options(time_limit):
    # Check native controls in the installed HiGHS build, beyond BLAS environment variables.
    options=dict(threads=2,parallel='off',time_limit=float(time_limit))
    highs=_Highs()
    for key,value in options.items():
        if highs.setOptionValue(key,value)!=HighsStatus.kOk or highs.getOptionValue(key)!=(HighsStatus.kOk,value):
            raise RuntimeError('Native HiGHS option not accepted: '+key)
    return options


def margins(features,cases,weights,dtype):
    weights=np.asarray(weights,dtype=dtype);values=[]
    for case in cases:
        hidden=np.asarray(features[case['source']],dtype=dtype)
        scores=hidden@weights[case['channel']]
        values.extend(float(scores[case['target_index']]-scores[j]) for j in case['negative_indices'])
    return min(values)


def solve(features,cases,answer_zeroed=False,time_limit=60.):
    dimension=next(iter(features.values())).shape[1]
    channels=1 if answer_zeroed else 3;variables=channels*dimension
    normalized=[dict(c,channel=0 if answer_zeroed else RESPONSES.index(c['response'])) for c in cases]
    blocks=[]
    for case in normalized:
        hidden=np.asarray(features[case['source']],dtype=np.float64)
        if hidden.ndim!=2 or hidden.shape[1]!=dimension or not np.isfinite(hidden).all():
            raise ValueError('Finite fixed hidden representation required')
        differences=hidden[case['negative_indices']]-hidden[case['target_index']]
        block=np.zeros((len(differences),variables));start=case['channel']*dimension
        block[:,start:start+dimension]=differences;blocks.append(block)
    constraints=np.concatenate(blocks)
    a=np.vstack([np.hstack([constraints,np.zeros_like(constraints)]),
                 np.hstack([np.eye(variables),-np.eye(variables)]),
                 np.hstack([-np.eye(variables),-np.eye(variables)])])
    b=np.concatenate([-np.ones(len(constraints)),np.zeros(2*variables)])
    objective=np.concatenate([np.zeros(variables),np.ones(variables)])
    options=solver_options(time_limit)
    with warnings.catch_warnings(record=True) as recorded:
        warnings.simplefilter('always')
        result=linprog(objective,A_ub=a,b_ub=b,bounds=[(None,None)]*variables+[(0,None)]*variables,
                       method='highs-ds',options=dict(options,presolve=time_limit!=0,primal_feasibility_tolerance=1e-7,dual_feasibility_tolerance=1e-7))
    summary=dict(solver_status=int(result.status),solver_message=result.message,solver_options=options,solver_iterations=int(result.nit),
                 solver_warnings=[str(w.message) for w in recorded],constraints=len(constraints),answer_vectors=channels,
                 hidden_dimension=dimension,solver_calls=1,classification={0:'unverified_solution',1:'solver_limit_no_certificate',2:'condition_infeasible'}.get(result.status),
                 weights=None,l1_norm=None,maximum_absolute_coefficient=None,minimum_margin_float64=None,minimum_margin_float32=None)
    if result.status not in [0,1,2]:raise RuntimeError('Unexpected LP solver failure: '+result.message)
    if result.status==0:
        weights=result.x[:variables].reshape(channels,dimension)
        minimum64=margins(features,normalized,weights,np.float64);minimum32=margins(features,normalized,weights,np.float32)
        maximum=float(np.abs(weights).max());norm=float(np.abs(weights).sum())
        verified=bool(np.isfinite(weights).all() and minimum64>=1-1e-6 and minimum32>=.99 and maximum<=1000)
        summary.update(weights=weights.tolist(),l1_norm=norm,maximum_absolute_coefficient=maximum,
                       minimum_margin_float64=minimum64,minimum_margin_float32=minimum32,
                       classification='verified_witness' if verified else 'numerical_or_coefficient_verification_failed')
    return summary
