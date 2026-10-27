"""Actual nested CLI on tiny synthetic sources; no benchmark/model access."""
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
ROOT=Path(__file__).resolve().parents[1]


def run():
    with tempfile.TemporaryDirectory(prefix='reranker-nested-synthetic-') as tmp:
        directory=Path(tmp);rows=[]
        for i in range(32):
            early=i%2==0
            geometry=[[.8,0,.25,.5,4/150],[.7,1/9,.75,.5,4/150]]
            products=[[1.,0.],[0.,0.]] if early else [[0.,0.],[0.,1.]]
            rows.append(dict(source=f'synthetic-{i:03}',candidates=[dict(start=0.,end=2.,score=.8,rank=1),dict(start=2.,end=4.,score=.7,rank=2)],geometry=geometry,semantic=[g+p for g,p in zip(geometry,products)],cosine=[1.,0.] if early else [0.,1.],targets=[1.,0.] if early else [0.,1.]))
        fixture=dict(synthetic=True,groups=rows)
        path=directory/'fixture.json';path.write_text(json.dumps(fixture))
        env=dict(os.environ,OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2',PYTHONDONTWRITEBYTECODE='1')
        command=[sys.executable,'-B',str(ROOT/'scripts/run_reranker_nested.py'),'fixture','--input',str(path)]
        def invoke(name):return subprocess.run(command+['--output',str(directory/name)],env=env,capture_output=True,text=True)
        done=invoke('first');assert done.returncode==0,done.stderr
        result=json.loads((directory/'first/result.json').read_text())
        assert result['status']=='complete' and result['source_count']==32 and result['fits_completed']==104
        assert result['metrics']['original']['hits']==16
        assert result['metrics']['cosine']['hits']==32 and result['metrics']['semantic']['hits']==32
        assert result['strongest_control']=='cosine' and not result['advancement_pass']
        assert result['paired']['gained']==0 and result['paired']['lost']==0
        assert result['paired']['hit_difference_interval']==[0.,0.] and result['paired']['mean_iou_difference_interval']==[0.,0.]
        assert result['paired']['bootstrap_seed']==447 and result['paired']['resamples']==10000
        assert len(list((directory/'first/models').glob('*.json')))==8
        predictions=json.loads((directory/'first/predictions.json').read_text())
        for row in predictions:
            assert row['methods']['cosine']['first_iou']==1.
            assert row['raw_best_iou']==1.
        trace=json.loads((directory/'first/fit-trace.json').read_text())
        assert len(trace)==104
        for fit in trace:assert not set(fit['fit_sources'])&set(fit['heldout_sources'])
        folds=json.loads((directory/'first/folds.json').read_text())
        held0={s for s,f in folds['outer'].items() if f==0}
        original0={family:json.loads((directory/f'first/models/outer0-{family}.json').read_text()) for family in ['geometry','semantic']}
        for row in fixture['groups']:
            if row['source'] in held0:
                row['targets']=list(reversed(row['targets']))
                row['geometry'][0][0]=999.;row['semantic'][0][0]=999.
        path.write_text(json.dumps(fixture))
        changed=invoke('changed-heldout');assert changed.returncode==0,changed.stderr
        for family in ['geometry','semantic']:
            after=json.loads((directory/f'changed-heldout/models/outer0-{family}.json').read_text())
            for field in ['mean','scale','weights','bias','alpha','fit_sources']:
                assert after[field]==original0[family][field],field+' leaked from outer heldout'
        assert invoke('first').returncode!=0
        fixture['groups'][1]['source']=fixture['groups'][0]['source'];path.write_text(json.dumps(fixture))
        assert invoke('overlap').returncode!=0
        refusal=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/run_reranker_nested.py'),'run','--prepared',str(directory/'missing')],env=env,capture_output=True,text=True)
        assert refusal.returncode!=0 and 'activation' in refusal.stderr.lower()
        return dict(status='passed',mode='tiny_synthetic_only',checks=['actual CLI executes 104 source-group fits','eight outer JSON models and reload checks','known original/cosine/semantic counts','strongest-control selection and negative advancement gate','paired bootstrap uses known zero differences','all fitting/heldout memberships disjoint','outer heldout labels/features cannot change its model/scaler/alpha','duplicate sources and overwrite refused','missing scientific activation refuses'],command='.venv/bin/python -B tests/e2e_reranker_nested.py',test_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())

if __name__=='__main__':
    report=run()
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open('x') as out:json.dump(report,out,indent=2);out.write('\n')
    print(json.dumps(report,indent=2))
