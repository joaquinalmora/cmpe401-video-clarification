"""Synthetic JSON-process verification of one-question temporal decision value.

Potential failures: mistaking informativeness for accuracy, ignoring unsure cost,
crediting no-question reranking to clarification, identity versus IoU utility,
undefined posteriors on zero evidence, unstable ties/duplicates, target leakage,
and inconsistent reply enumeration. Known mathematical fixtures precede code.
"""
import argparse
import hashlib
from fractions import Fraction
import itertools
import json
import math
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / 'scripts/explain_question_value.py'


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    inputs = dict(duration=12., shown=[0., 2.],
                  candidates=[dict(start=0., end=2., weight=.5),
                              dict(start=8., end=10., weight=.5)],
                  informative_weight=.5, unsure_probability=.2, question_cost=.1)
    source = output / 'balanced-input.json'
    source.write_text(json.dumps(inputs, indent=2, allow_nan=False) + '\n')
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    result = output / 'balanced-result.json'
    command = [sys.executable, '-B', str(CLI), '--input', str(source), '--output', str(result)]
    r = subprocess.run(command, capture_output=True, text=True,
                       env=os.environ | dict(PYTHONDONTWRITEBYTECODE='1'), timeout=20)
    (output / 'balanced.log').write_text(r.stdout + r.stderr)
    assert r.returncode == 0, r.stdout + r.stderr
    value = json.loads(result.read_text())
    assert math.isclose(value['prior_value'], .5, abs_tol=1e-12)
    assert math.isclose(value['expected_after_question'], .7, abs_tol=1e-12)
    assert math.isclose(value['information_value'], .2, abs_tol=1e-12)
    assert math.isclose(value['net_value'], .1, abs_tol=1e-12) and value['ask']
    assert math.isclose(value['conditional_category_accuracy'], 2/3, abs_tol=1e-12)
    assert value['no_question_action'] == 0
    assert math.isclose(sum(v['probability'] for v in value['reply_decisions'].values()), 1., abs_tol=1e-12)
    unsure = value['reply_decisions']['unsure']
    assert unsure['status'] == 'defined' and unsure['posterior'] == [.5, .5]
    assert hashlib.sha256(source.read_bytes()).hexdigest() == before
    checks = ['balanced disjoint analytical value and immutable input']

    def process(name, data, reply=None, valid=True):
        src, dst = output / (name+'-input.json'), output / (name+'-result.json')
        src.write_text(json.dumps(data, allow_nan=False)+'\n')
        cmd = [sys.executable, '-B', str(CLI), '--input', str(src), '--output', str(dst)]
        if reply: cmd += ['--reply', reply]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        (output / (name+'.log')).write_text(proc.stdout+proc.stderr)
        assert (proc.returncode == 0) == valid, proc.stdout+proc.stderr
        if not valid:
            assert not dst.exists()
            return
        return json.loads(dst.read_text())

    geom = dict(duration=12, shown=[5,6], candidates=[dict(start=5,end=6,weight=.4),dict(start=0,end=5,weight=.3),dict(start=0,end=6,weight=.3)], informative_weight=1, unsure_probability=0, question_cost=.2)
    g = process('geometry',geom,'unsure')
    for key, expected in [('prior_value',.6),('expected_after_question',.7),('information_value',.1),('identity_information_value',.3)]:
        assert math.isclose(g[key],expected,abs_tol=1e-12), (key,g)
    assert not g['ask'] and g['chosen_reply']['status']=='model_mismatch'
    assert g['chosen_reply']['posterior'] is None and g['chosen_reply']['action'] is None
    checks.append('geometry utility differs from identity; zero evidence refuses posterior')
    for name, changed in [('uninformative',dict(informative_weight=0)),('always-unsure',dict(unsure_probability=1)),('cost-tie',dict(question_cost=.2))]:
        got=process(name, inputs|changed)
        assert not got['ask']
    checks.append('zero information and numerical cost ties skip')
    duplicate=geom|dict(candidates=[geom['candidates'][0],dict(start=0,end=5,weight=.1),dict(start=0,end=5,weight=.2),geom['candidates'][2]])
    d=process('duplicate',duplicate)
    for key in ['prior_value','expected_after_question','information_value','net_value']:
        assert math.isclose(d[key],g[key],abs_tol=1e-12)
    for reply in g['reply_decisions']:
        x,y=g['reply_decisions'][reply],d['reply_decisions'][reply]
        if x['action'] is not None:
            assert [geom['candidates'][x['action']][k] for k in ['start','end']] == [duplicate['candidates'][y['action']][k] for k in ['start','end']]
    checks.append('duplicate hypothesis weight splitting preserves temporal decisions')
    # Exact Fraction oracle independently enumerates channel, intervals and actions.
    for serial,(rho,u) in enumerate(itertools.product([Fraction(0),Fraction(1,2),Fraction(1)],[Fraction(0),Fraction(1,3),Fraction(1)])):
        data=geom|dict(informative_weight=float(rho),unsure_probability=float(u),question_cost=0)
        got=process('oracle-'+str(serial),data)
        windows=[(5,6),(0,5),(0,6)]; prior=[Fraction(2,5),Fraction(3,10),Fraction(3,10)]
        cats=['overlap','earlier','overlap']
        utility=[]
        for a,b in windows:
            row=[]
            for c,e in windows:
                overlap=max(0,min(b,e)-max(a,c))
                row.append(Fraction(overlap,b-a+e-c-overlap)>=Fraction(1,2))
            utility.append(row)
        base=max(sum(p*h for p,h in zip(prior,row)) for row in utility)
        after=Fraction(0)
        for reply in ['earlier','later','overlap','unsure']:
            joint=[p*(u if reply=='unsure' else (1-u)*(rho*(cat==reply)+(1-rho)/3)) for p,cat in zip(prior,cats)]
            evidence=sum(joint); vals=[sum(p*h for p,h in zip(joint,row)) for row in utility]
            after+=max(vals)
            dec=got['reply_decisions'][reply]
            assert math.isclose(dec['probability'],float(evidence),abs_tol=1e-12)
            if evidence:
                assert dec['action']==vals.index(max(vals))
                assert all(math.isclose(x,float(y/evidence),abs_tol=1e-12) for x,y in zip(dec['posterior'],joint))
            else: assert dec['status']=='model_mismatch' and dec['action'] is None
        assert math.isclose(got['prior_value'],float(base),abs_tol=1e-12)
        assert math.isclose(got['information_value'],float(after-base),abs_tol=1e-12)
    checks.append('nine exhaustive rational channel/original geometry oracle fixtures')
    for name,data in [('target',inputs|dict(target=[0,2])),('candidate-label',inputs|dict(candidates=[inputs['candidates'][0]|dict(label=True)])),('zero-weights',inputs|dict(candidates=[dict(start=0,end=2,weight=0)])),('negative',inputs|dict(candidates=[dict(start=0,end=2,weight=-1)])),('shown-mismatch',inputs|dict(shown=[1,2]))]:
        process(name,data,valid=False)
    checks.append('unknown target/candidate labels, invalid weights and shown identity refused')
    for name, candidates, shown in [
        ('same-category',[dict(start=0,end=4,weight=.5),dict(start=1,end=5,weight=.5)],[0,4]),
        ('one-covering-action',[dict(start=0,end=6,weight=.5),dict(start=0,end=5,weight=.5)],[0,6])]:
        got=process(name,inputs|dict(candidates=candidates,shown=shown,informative_weight=1,question_cost=0))
        assert abs(got['information_value'])<1e-12 and not got['ask']
    boundary=process('touching',inputs|dict(shown=[2,4],candidates=[dict(start=2,end=4,weight=.4),dict(start=0,end=2,weight=.3),dict(start=4,end=6,weight=.3)],informative_weight=1,unsure_probability=0))
    assert boundary['reply_decisions']['earlier']['posterior']==[0,1,0]
    assert boundary['reply_decisions']['later']['posterior']==[0,0,1]
    checks.append('same category, covering action and exact touching-boundary semantics')
    for name,data in [('fake-id',inputs|dict(source_id='fake')),('nonfinite',inputs|dict(question_cost=float('inf'))),('bad-channel',inputs|dict(informative_weight=1.1))]:
        if name=='nonfinite':
            src=output/'nonfinite-input.json'; src.write_text(json.dumps(data)+'\n')
            proc=subprocess.run([sys.executable,'-B',str(CLI),'--input',str(src),'--output',str(output/'nonfinite-result.json')],capture_output=True,text=True)
            (output/'nonfinite.log').write_text(proc.stdout+proc.stderr)
            assert proc.returncode and not (output/'nonfinite-result.json').exists()
        else: process(name,data,valid=False)
    repeat=subprocess.run(command,capture_output=True,text=True)
    assert repeat.returncode and json.loads(result.read_text())==value
    forbidden=subprocess.run([sys.executable,'-B',str(CLI),'--input',str(output/'Confidential'/'unopened.json'),'--output',str(output/'forbidden-result.json')],capture_output=True,text=True)
    assert forbidden.returncode and 'Confidential paths are forbidden' in forbidden.stderr
    checks.append('nonfinite/ID fields rejected; fresh outputs and lexical Confidential refusal preserve artifacts')
    duplicate_source = output / 'duplicate-key-input.json'
    duplicate_source.write_text(source.read_text().replace('"question_cost": 0.1', '"question_cost": 0.9, "question_cost": 0.1'))
    duplicate_result = output / 'duplicate-key-result.json'
    proc = subprocess.run([sys.executable, '-B', str(CLI), '--input', str(duplicate_source),
                           '--output', str(duplicate_result)], capture_output=True, text=True)
    (output / 'duplicate-key.log').write_text(proc.stdout + proc.stderr)
    assert proc.returncode != 0 and not duplicate_result.exists(), 'Ambiguous duplicate JSON fields must be refused'
    checks.append('duplicate JSON keys cannot silently replace declared channel or cost assumptions')
    receipt = dict(status='passed', check_count=len(checks), checks=checks,
                   synthetic_only=True, real_data_access=False, real_model_calls=0,
                   empirical_performance_claim=False, command=command)
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True, type=Path)
    print(json.dumps(run(parser.parse_args().output.resolve()), indent=2))
