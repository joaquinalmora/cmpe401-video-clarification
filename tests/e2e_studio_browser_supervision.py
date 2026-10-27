"""Process proof that browser acceptance closes detached children on failure/timeout."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def run(output):
    output.mkdir(parents=True,exist_ok=False)
    checks=[]
    for kind in ['timeout','failure']:
        target=output/kind
        result=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/verify_studio_browser.py'),'--output',str(target),'--qa-fixture',kind],capture_output=True,text=True,timeout=20)
        (output/(kind+'.log')).write_text(result.stdout+result.stderr)
        assert result.returncode==1,result.stdout+result.stderr
        control=json.loads((target/'control.json').read_text())
        assert control['status']=='failed' and control['cleanup']['clean'] and not control['cleanup']['forced']
        assert control['recorded_identities']>=2 and control['owned_processes_remaining']==0
        assert control['reason']==('timeout' if kind=='timeout' else 'child_failed')
        checks.append('detached acceptance descendants close after '+kind)
    receipt=dict(status='passed',checks=checks,synthetic_only=True,real_browser_launches=0,real_model_calls=0)
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');return receipt


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    print(json.dumps(run(parser.parse_args().output.resolve()),indent=2))
