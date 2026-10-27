"""Synthetic-verified future readout solver using native HiGHS options directly.

This preserves the frozen L1 readout formulation while bypassing SciPy's
linprog option coercion. It does not replace or rerun any historical study.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
import scipy
from scipy.sparse import csc_matrix
from scipy.optimize._highspy import _core as native

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src'))
from clarify_video.intent_readout import RESPONSES,margins


def _set_options(highs,options):
    for name,value in options.items():
        if highs.setOptionValue(name,value)!=native.HighsStatus.kOk:
            raise RuntimeError('Native HiGHS rejected option: '+name)
        if highs.getOptionValue(name)!=(native.HighsStatus.kOk,value):
            raise RuntimeError('Native HiGHS option differs: '+name)


def _effective_options(highs,expected):
    actual={}
    for name,value in expected.items():
        status,stored=highs.getOptionValue(name)
        if status!=native.HighsStatus.kOk or stored!=value:
            raise RuntimeError('Native option changed on the active solver: '+name)
        actual[name]=stored
    return actual


def solve(features,cases,answer_zeroed=False,time_limit=60.):
    if not math.isfinite(time_limit) or not 0<=time_limit<=60:
        raise ValueError('Fixed native solver limit must be between zero and60seconds')
    highs=native._Highs()
    if scipy.__version__!='1.18.1' or highs.version()!='1.12.0':
        raise RuntimeError('This source requires SciPy1.18.1 with HiGHS1.12.0')
    options=dict(threads=2,parallel='off',time_limit=float(time_limit))
    algorithm=dict(output_flag=False,solver='simplex',simplex_strategy=1,
                   presolve='off' if time_limit==0 else 'on',
                   primal_feasibility_tolerance=1e-7,dual_feasibility_tolerance=1e-7)
    _set_options(highs,{**options,**algorithm})
    effective=dict(before_model=_effective_options(highs,options))
    dimension=next(iter(features.values())).shape[1]
    channels=1 if answer_zeroed else 3;variables=channels*dimension
    normalized=[dict(case,channel=0 if answer_zeroed else RESPONSES.index(case['response'])) for case in cases]
    blocks=[]
    for case in normalized:
        hidden=np.asarray(features[case['source']],dtype=np.float64)
        if hidden.ndim!=2 or hidden.shape[1]!=dimension or not np.isfinite(hidden).all():
            raise ValueError('Finite fixed hidden representation required')
        differences=hidden[case['negative_indices']]-hidden[case['target_index']]
        block=np.zeros((len(differences),variables));start=case['channel']*dimension
        block[:,start:start+dimension]=differences;blocks.append(block)
    constraints=np.concatenate(blocks)
    a=csc_matrix(np.vstack([np.hstack([constraints,np.zeros_like(constraints)]),
                           np.hstack([np.eye(variables),-np.eye(variables)]),
                           np.hstack([-np.eye(variables),-np.eye(variables)])]))
    b=np.concatenate([-np.ones(len(constraints)),np.zeros(2*variables)])
    lp=native.HighsLp()
    lp.num_col_=2*variables;lp.num_row_=len(b)
    lp.col_cost_=np.concatenate([np.zeros(variables),np.ones(variables)])
    lp.col_lower_=np.concatenate([np.full(variables,-np.inf),np.zeros(variables)])
    lp.col_upper_=np.full(2*variables,np.inf)
    lp.row_lower_=np.full(len(b),-np.inf);lp.row_upper_=b
    lp.a_matrix_.num_col_=2*variables;lp.a_matrix_.num_row_=len(b)
    lp.a_matrix_.format_=native.MatrixFormat.kColwise
    lp.a_matrix_.start_=a.indptr;lp.a_matrix_.index_=a.indices;lp.a_matrix_.value_=a.data
    if highs.passModel(lp)!=native.HighsStatus.kOk:
        raise RuntimeError('Native HiGHS rejected readout model')
    effective['after_model']=_effective_options(highs,options)
    run_status=highs.run()
    effective['after_run']=_effective_options(highs,options)
    _effective_options(highs,algorithm)
    model_status=highs.getModelStatus()
    codes={native.HighsModelStatus.kOptimal:0,native.HighsModelStatus.kInfeasible:2,
           native.HighsModelStatus.kTimeLimit:1,native.HighsModelStatus.kIterationLimit:1}
    if run_status==native.HighsStatus.kError or model_status not in codes:
        raise RuntimeError('Unexpected native solver failure: '+highs.modelStatusToString(model_status))
    status=codes[model_status]
    summary=dict(solver_status=status,solver_message=highs.modelStatusToString(model_status),
                 native_run_status=str(run_status),solver_options=options,effective_options=effective,
                 algorithm_options=algorithm,solver_iterations=int(highs.getInfo().simplex_iteration_count),
                 solver_warnings=[],constraints=len(constraints),answer_vectors=channels,hidden_dimension=dimension,
                 solver_calls=1,classification={0:'unverified_solution',1:'solver_limit_no_certificate',2:'condition_infeasible'}[status],
                 weights=None,l1_norm=None,maximum_absolute_coefficient=None,
                 minimum_margin_float64=None,minimum_margin_float32=None,
                 runtime=dict(scipy=scipy.__version__,highs=highs.version(),native_library=native.__file__,
                              native_sha256=hashlib.sha256(Path(native.__file__).read_bytes()).hexdigest(),
                              implementation_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
    if status==0:
        solution=highs.getSolution()
        if not solution.value_valid:raise RuntimeError('Optimal solver status lacks a valid solution')
        weights=np.asarray(solution.col_value[:variables]).reshape(channels,dimension)
        minimum64=margins(features,normalized,weights,np.float64)
        minimum32=margins(features,normalized,weights,np.float32)
        maximum=float(np.abs(weights).max());norm=float(np.abs(weights).sum())
        verified=bool(np.isfinite(weights).all() and minimum64>=1-1e-6 and minimum32>=.99 and maximum<=1000)
        summary.update(weights=weights.tolist(),l1_norm=norm,maximum_absolute_coefficient=maximum,
                       minimum_margin_float64=minimum64,minimum_margin_float32=minimum32,
                       classification='verified_witness' if verified else 'numerical_or_coefficient_verification_failed')
    return summary


def fixture(output,scenario):
    output=output.resolve()
    if not output.is_relative_to(ROOT/'outputs') or 'Confidential' in output.parts:
        raise ValueError('Synthetic output must stay in implementation outputs')
    output.mkdir(parents=True,exist_ok=False)
    features={'synthetic':np.array([[1.,0.],[0.,1.]]) if scenario!='identical' else np.ones((2,2))}
    cases=[dict(source='synthetic',response='earlier',target_index=0,negative_indices=[1]),
           dict(source='synthetic',response='later',target_index=1,negative_indices=[0])]
    result=solve(features,cases,answer_zeroed=scenario=='anchor',time_limit=0. if scenario=='timeout' else 60.)
    (output/'result.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario',choices=['feasible','anchor','identical','timeout'],required=True)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    print(json.dumps(fixture(args.output,args.scenario),indent=2))
