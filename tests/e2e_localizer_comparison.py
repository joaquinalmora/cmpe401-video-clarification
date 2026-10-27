"""Real CLI/inference acceptance test, on historical cases only; never fresh evaluation."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / 'scripts/localizer_comparison.py'

def run(*args, success=True):
    result = subprocess.run([sys.executable, str(CLI), *map(str,args)], cwd=ROOT,
                            capture_output=True, text=True)
    assert (result.returncode == 0) == success, result.stdout + result.stderr
    return result

with tempfile.TemporaryDirectory(prefix='localizer-comparison-e2e-') as tmp:
    out = Path(tmp)/'qa'
    run('prepare', '--output', out, '--qa')
    frozen = (out/'freeze.json').read_bytes()
    plan = json.loads(frozen)
    assert plan['qa'] and len(plan['queries']) == 2
    run('prepare', '--output', out, '--qa', success=False)
    run('run', '--output', out)
    result = json.loads((out/'result.json').read_text())
    assert result['status'] == 'complete' and len(result['pairs']) == 2
    assert result['failures'] == [] and result['unattempted'] == []
    baseline = json.loads((ROOT/'reports/baseline_validation.json').read_text())
    old = {x['qid']:x for x in baseline['rows']}
    for pair in result['pairs']:
        assert pair['baseline']['checkpoint_sha256'] == plan['baseline_sha256']
        assert pair['adapted']['checkpoint_sha256'] == plan['adapted_sha256']
        assert pair['baseline']['video_sha256'] == pair['adapted']['video_sha256']
        assert pair['baseline']['feature_cache_hit'] and pair['adapted']['feature_cache_hit']
        for actual,expected in zip(pair['baseline']['candidates'],old[pair['qid']]['candidates'],strict=True):
            for key in ['start','end','score']:
                assert abs(actual[key]-expected[key]) < 1e-4,(key,actual,expected)
    run('summarize', '--output', out)
    metrics = json.loads((out/'metrics.json').read_text())
    assert metrics['paired_count'] == 2
    assert sum(metrics['transitions'].values()) == 2
    run('run', '--output', out, success=False)
    assert (out/'freeze.json').read_bytes() == frozen
    # A changed frozen checkpoint identity must be rejected before inference.
    bad = Path(tmp)/'bad'
    run('prepare','--output',bad,'--qa')
    changed=json.loads((bad/'freeze.json').read_text())
    changed['adapted_sha256']='0'*64
    (bad/'freeze.json').write_text(json.dumps(changed))
    run('run','--output',bad,success=False)
    assert not (bad/'result.json').exists()
    # Independently derive source leakage constraints from the original manifests.
    fresh=Path(tmp)/'fresh'
    run('prepare','--output',fresh)
    plan=json.loads((fresh/'freeze.json').read_text())
    old_sources={x['vid'].rsplit('_',2)[0] for x in baseline['manifest']['queries']}
    adaptation=json.loads((ROOT/'reports/cpu-adaptation-v1/manifest.json').read_text())
    old_sources|={x['vid'].rsplit('_',2)[0] for x in adaptation['train']+adaptation['dev']}
    sources=[x['vid'].rsplit('_',2)[0] for x in plan['queries']]
    assert len(sources)==len(set(sources))==30
    assert not set(sources)&old_sources
    receipt={'status':'passed','real_historical_pairs':2,'baseline_predictions_reproduced':True,
             'no_overwrite':True,'tampered_freeze_rejected':True,'fresh_source_exclusions_verified':True,
             'fresh_evaluation_inference_performed':False,
             'script_sha256':hashlib.sha256(CLI.read_bytes()).hexdigest(),
             'qa_metrics':metrics}
    path=ROOT/'outputs/localizer-comparison-e2e-receipt.json'
    path.write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({'status':'passed','receipt':str(path)}))
