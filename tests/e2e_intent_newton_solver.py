"""Synthetic process checks for the new constrained readout solver.

Failure modes: ill-conditioned identifiable directions, exact constant/duplicate
null directions, active coefficient bounds, cancellation in the covariance
Hessian, response mixing, an exhausted runtime, infeasible starts, and a solver
status being mistaken for the independent objective-gap certificate. Fixtures
have analytical optima; no study inputs or model checkpoints are opened.
"""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'src/clarify_video/intent_internal_newton.py'


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    env = os.environ | dict(PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='2',
                            OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2',
                            VECLIB_MAXIMUM_THREADS='2')
    def invoke(scenario):
        r = subprocess.run([sys.executable, '-B', str(MODULE), '--fixture', scenario],
                           capture_output=True, text=True, env=env, timeout=45)
        (output / (scenario+'.log')).write_text(r.stdout+r.stderr)
        return r
    def successful(scenario):
        r=invoke(scenario)
        assert r.returncode==0,r.stdout+r.stderr
        value=json.loads(r.stdout)
        (output/(scenario+'.json')).write_text(json.dumps(value,indent=2)+'\n')
        return value
    value=successful('ill_conditioned')
    expected = sum(-p * math.log(p) - (1-p) * math.log1p(-p) for p in [.75, .6])
    cert = value['certificate']
    assert cert['adequate'] and cert['numerical_allowance_justified']
    assert cert['lower_bound'] <= expected <= cert['objective_upper_bound'] + 1e-12
    assert abs(cert['float64_objective'] - expected) < 1e-8
    assert max(abs(w) for row in value['weights'] for w in row) <= 1000
    for row in value['weights']:
        assert abs(row[1] - math.log(3)) < 1e-4
        assert abs(.001 * (row[2] + row[3]) - math.log(1.5)) < 1e-4
    losses = value['objective_history']
    assert all(b <= a + 1e-12 for a, b in zip(losses, losses[1:]))
    checks=['ill-conditioned and rank-deficient problem reaches analytical optimum with independent certificate']
    active=successful('active_bounds')
    expected=math.log1p(math.exp(1))-.9
    assert active['certificate']['adequate'] and abs(active['certificate']['decimal_objective']-expected)<1e-10
    assert all(abs(row[1]-1)<1e-10 for row in active['weights'])
    checks.append('active coefficient bounds attain the independently known constrained optimum')
    quadratic=successful('qp_coupled')
    assert max(abs(a-b) for a,b in zip(quadratic['direction'],[1.,0.]))<1e-10
    assert quadratic['status']=='optimal' and quadratic['kkt_residual']<1e-10
    release=successful('qp_release')
    assert max(abs(a-b) for a,b in zip(release['direction'],[-1.,1.]))<1e-10
    assert release['released_constraints']>=1 and release['status']=='optimal'
    checks.append('coupled box quadratic and active-bound release are solved rather than clipping unconstrained Newton')
    derivative=successful('derivatives')
    assert derivative['hessian_finite_difference_max_error']<1e-8
    assert derivative['objective_gradient_agreement_max_error']<1e-12
    assert derivative['minimum_hessian_eigenvalue']>=-1e-12
    assert derivative['response_cross_block_max_error']<1e-12 and derivative['frequency_weight_error']<1e-12
    assert derivative['constant_column_max_error']<1e-12 and derivative['duplicate_column_max_error']<1e-12
    checks.append('centered covariance Hessian, PSD, null columns and global140episode response weighting verified independently')
    timeout=successful('timeout')
    assert timeout['solvermetadata']['limit']=='runtime_limit' and timeout['solvermetadata']['accepted_steps']==0
    assert all(v==0 for row in timeout['weights'] for v in row) and not timeout['adequate']
    stalled=successful('numerical_stall')
    assert stalled['accepted'] is False and stalled['reason']=='numerical_stall'
    checks.append('runtime and unrepresentable line-search steps preserve the last accepted feasible endpoint')
    capped=successful('armijo_cap')
    assert capped['accepted'] is False and capped['trials']==40
    repaired=successful('armijo_roundoff')
    assert repaired['accepted'] and repaired['roundoff_repairs']>=1
    assert abs(repaired['actual_directional_derivative']-repaired['independent_actual_slope'])<1e-30
    assert repaired['actual_directional_derivative']<0 and repaired['actual_directional_derivative']!=repaired['directional_derivative']
    fallback=successful('fallback')
    assert fallback['solvermetadata']['fallbacks']>=1 and fallback['solvermetadata']['accepted_steps']>=1
    assert fallback['certificate']['adequate'] and all(s['method']=='projected_gradient' for s in fallback['step_diagnostics'])
    checks.append('forty-trial cap, repaired-displacement Armijo slope and CLI-only synthetic QP-failure recovery verified')
    assert invoke('infeasible_start').returncode!=0
    checks.append('infeasible warm starts are refused before optimization')
    receipt = dict(status='passed', check_count=len(checks), checks=checks,
                   synthetic_only=True, real_data_access=False, model_calls=0)
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--output', required=True, type=Path)
    print(json.dumps(run(p.parse_args().output.resolve()), indent=2))
