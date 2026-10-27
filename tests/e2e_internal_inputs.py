"""Metadata-only process checks of the fixed70/24 internal TRAIN derivative."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
RUNNER=ROOT/'scripts/prepare_intent_internal_study.py'
EXPECTED_HOLDOUT=['synthetic-8','synthetic-9','synthetic-13','synthetic-22','synthetic-25','synthetic-29',
                  'synthetic-32','synthetic-33','synthetic-40','synthetic-42','synthetic-54','synthetic-58',
                  'synthetic-63','synthetic-64','synthetic-68','synthetic-69','synthetic-70','synthetic-71',
                  'synthetic-74','synthetic-75','synthetic-80','synthetic-82','synthetic-86','synthetic-90']


def load(path):return json.loads(path.read_text())
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def run(output,representation):
    output.mkdir(parents=True,exist_ok=False)
    env=os.environ|dict(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2')
    checks=[]
    def invoke(name,*args):
        r=subprocess.run([sys.executable,'-B',str(RUNNER),*map(str,args)],env=env,capture_output=True,text=True,timeout=30)
        (output/(name+'.log')).write_text(r.stdout+r.stderr);return r
    prepared=output/'valid'
    result=invoke('fixture','fixture','--output',prepared,'--representation',representation)
    assert result.returncode==0,result.stderr
    descriptor=load(prepared/'preparation.json');folder=prepared/'inputs';inputs=load(folder/'method-inputs.json')
    fit=load(folder/'fit-supervision.json');hold_inputs=load(folder/'holdout-method-inputs.json');hold=load(folder/'holdout-supervision.json')
    split=load(folder/'split.json');crops=load(folder/'crop-controls.json')
    assert descriptor['synthetic'] and descriptor['scenario']=='integration'
    assert descriptor['source_order']==['synthetic-'+str(i) for i in range(94)]
    assert split['holdout']==EXPECTED_HOLDOUT and len(split['fit'])==70 and set(split['fit']).isdisjoint(split['holdout'])
    assert set(split['representation_sources'])==set(descriptor['representation_sources'])=={'synthetic-0','synthetic-1','synthetic-2','synthetic-3'}
    assert set(split['representation_sources'])<=set(split['fit'])
    assert len(inputs)==188 and len(fit)==140 and len(hold_inputs)==len(hold)==48 and len(crops)==188
    assert set(fit).isdisjoint(hold) and set(fit)|set(hold)==set(inputs) and set(hold_inputs)==set(hold)
    assert {label['split'] for label in [*fit.values(),*hold.values()]}=={'train'}
    for selected in [fit,hold]:assert {inputs[i]['response'] for i in selected}=={'earlier','later','overlap'}
    assert all(set(c)=={'start','end','score'} for c in crops.values())
    teacher_inputs=load(representation/'method-inputs.json');teacher_labels=load(representation/'training-supervision.json')
    assert all(inputs[i]==item and fit[i]==teacher_labels[i] for i,item in teacher_inputs.items())
    checks+=['fixed94source order and known70/24split with four teacher sources forced into fit',
             'all188paired episodes retained with140fit/48holdout TRAINlabels and all response categories',
             'teacher method/target choices exact and crop controls target-free']
    assert len(descriptor['cache_rows'])==94 and len({r['cache_path'] for r in descriptor['cache_rows']})==94
    for row in descriptor['cache_rows']:
        path=Path(row['cache_path']);assert path.parent==prepared/'fixture-caches' and digest(path)==row['cache_sha256']
    assert digest(Path(descriptor['representation_path']))==descriptor['representation_sha256']
    assert invoke('validate','validate','--prepared',prepared).returncode==0
    checks.append('94independent cache copies and representation/projection/input bindings verified')
    before=(prepared/'preparation.json').read_bytes()
    assert invoke('overwrite','fixture','--output',prepared,'--representation',representation).returncode!=0
    assert (prepared/'preparation.json').read_bytes()==before
    checks.append('existing prepared derivative refused without overwriting')
    original=(folder/'crop-controls.json').read_bytes();(folder/'crop-controls.json').write_bytes(original+b' ')
    assert invoke('changed-crop','validate','--prepared',prepared).returncode!=0
    (folder/'crop-controls.json').write_bytes(original);checks.append('changed bound leaf refused')
    for scenario in ['target_input','development','confirmation','redraw']:
        case=output/scenario
        assert invoke(scenario+'-prepare','fixture','--output',case,'--representation',representation).returncode==0
        desc=load(case/'preparation.json')
        if scenario=='target_input':
            path=case/'inputs/method-inputs.json';x=load(path);x[next(iter(x))]['target']=[0.,2.]
        elif scenario in ['development','confirmation']:
            path=case/'inputs/fit-supervision.json';x=load(path);x[next(iter(x))]['split']=scenario
        else:
            path=case/'inputs/split.json';x=load(path);x['fit'][0],x['holdout'][0]=x['holdout'][0],x['fit'][0]
        path.write_text(json.dumps(x));desc['input_sha256'][str(path)]=digest(path)
        (case/'preparation.json').write_text(json.dumps(desc))
        r=invoke(scenario+'-validate','validate','--prepared',case)
        assert r.returncode!=0 and 'AssertionError' not in r.stderr,scenario
        checks.append(scenario+' refused by semantic validation without redraw')
    failure=output/'certificate_failure'
    assert invoke('certificate-failure','fixture','--output',failure,'--representation',representation,'--scenario','certificate_failure').returncode==0
    failure_descriptor=load(failure/'preparation.json')
    assert failure_descriptor['scenario']=='certificate_failure'
    assert (failure/'inputs/method-inputs.json').read_bytes()==(prepared/'inputs/method-inputs.json').read_bytes()
    assert (failure/'inputs/fit-supervision.json').read_bytes()==(prepared/'inputs/fit-supervision.json').read_bytes()
    checks.append('certificate-failure flag preserves exact synthetic methods and supervision')
    case=output/'parent-binding'
    assert invoke('parent-binding-prepare','fixture','--output',case,'--representation',representation).returncode==0
    desc=load(case/'preparation.json');desc['parent_provenance_sha256'][next(iter(desc['parent_provenance_sha256']))]='0'*64
    (case/'preparation.json').write_text(json.dumps(desc))
    assert invoke('parent-binding-validate','validate','--prepared',case).returncode!=0
    checks.append('changed expected parent provenance binding refused')
    receipt=dict(status='passed',check_count=len(checks),checks=checks,synthetic_only=True,model_calls=0,
                 quality_scores_computed=0,development_scored=False,confirmation_scored=False,representation=str(representation))
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True,type=Path);p.add_argument('--representation',required=True,type=Path)
    args=p.parse_args();print(json.dumps(run(args.output.resolve(),args.representation.resolve()),indent=2))
