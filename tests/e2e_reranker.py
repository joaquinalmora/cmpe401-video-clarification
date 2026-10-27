"""Synthetic public-CLI E2E: no benchmark caches, weights or human records."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]

def run():
    with tempfile.TemporaryDirectory(prefix='reranker-synthetic-') as tmp:
        directory = Path(tmp)
        rows = []
        for i in range(8):
            early = i % 2 == 0
            rows.append(dict(source=f'synthetic-{i}', duration=4., video=[[1.,0.],[1.,0.],[0.,1.],[0.,1.]], text=[[0.,0.],[1.,0.] if early else [0.,1.]], candidates=[dict(start=0.,end=2.,score=.8,rank=1),dict(start=2.,end=4.,score=.7,rank=2),dict(start=2.1,end=4.,score=.6,rank=3)], references=[[0.,2.]] if early else [[2.,4.]]))
        fixture = dict(synthetic=True, projection=[[1.,0.],[0.,1.]], train=rows[:6], heldout=rows[6:])
        path = directory/'fixture.json'
        path.write_text(json.dumps(fixture))
        env = dict(os.environ, OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2', VECLIB_MAXIMUM_THREADS='2', PYTHONDONTWRITEBYTECODE='1')
        base = [sys.executable, '-B', str(ROOT/'scripts/run_reranker_pilot.py')]
        def invoke(output):
            return subprocess.run(base+['fixture','--input',str(path),'--output',str(directory/output)],env=env,capture_output=True,text=True)
        completed = invoke('first')
        assert completed.returncode == 0, completed.stderr
        result = json.loads((directory/'first/result.json').read_text())
        assert result['status'] == 'synthetic_pass'
        assert result['first_original_ranks'] == [1,2]
        assert result['reload_exact']
        assert result['eot_projection_probe']==[0.,1.]
        assert result['tie_original_ranks']==[1,2,3]
        assert result['source_weight_totals'] == [1.]*6
        assert result['feature_dimensions'] == dict(geometry=5,semantic=7)
        assert result['nms_original_ranks'][1] == [2,1]
        assert abs(result['fractional_pool'][0]-2**-.5) < 1e-12
        assert abs(result['fractional_pool'][1]-2**-.5) < 1e-12
        timing = subprocess.run(base+['timing-fixture','--input',str(path),'--output',str(directory/'timing')],env=env,capture_output=True,text=True)
        assert timing.returncode == 0, timing.stderr
        timed = json.loads((directory/'timing/result.json').read_text())
        assert timed['status']=='complete' and timed['synthetic_only'] and not timed['quality_metrics_computed']
        assert len(timed['fit_seconds'])==3 and timed['reload_exact']
        expected=2*(timed['load_seconds']+399/32*timed['feature_seconds']+104*max(timed['fit_seconds'])+8*timed['json_seconds'])+90
        assert abs(timed['projected_scientific_seconds']-expected)<1e-9
        assert (directory/'timing/features.npz').exists()
        original_model = (directory/'first/model.json').read_bytes()
        fixture['heldout'][0]['candidates'][0]['score']=999.
        path.write_text(json.dumps(fixture))
        assert invoke('changed-heldout-features').returncode==0
        assert (directory/'changed-heldout-features/model.json').read_bytes()==original_model, 'heldout features affected training scaler'
        fixture['heldout'][0]['candidates'][0]['score']=.8
        fixture['heldout'][0]['references'] = [[2.,4.]]
        fixture['heldout'][1]['references'] = [[0.,2.]]
        path.write_text(json.dumps(fixture))
        assert invoke('changed-heldout').returncode == 0
        assert (directory/'changed-heldout/model.json').read_bytes() == original_model, 'heldout targets influenced fit'
        assert invoke('first').returncode != 0, 'existing evidence overwritten'
        refusal = subprocess.run(base+['pilot','--prepared',str(directory/'missing')],env=env,capture_output=True,text=True)
        assert refusal.returncode != 0 and 'activation' in refusal.stderr.lower()
        fixture['heldout'][0]['source'] = fixture['train'][0]['source']
        path.write_text(json.dumps(fixture))
        assert invoke('source-leak').returncode != 0, 'source overlap accepted'
        return dict(status='passed',mode='synthetic_only',checks=['public CLI fit/rank/reload','query changes top choice','five geometry plus semantic products','fractional-overlap pooling and known EOT projection','source-equal weights','original NMS/intervals and stable ties','heldout-reference and heldout-feature mutations cannot change model/scaler','existing output and source leakage refused','pilot refuses absent activation','tiny timing worker retains features and measures conservative projection'],command='.venv/bin/python -B tests/e2e_reranker.py',test_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())

if __name__ == '__main__':
    report=run()
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open('x') as out:
            json.dump(report,out,indent=2);out.write('\n')
    print(json.dumps(report,indent=2))
