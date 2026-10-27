"""Browser-harness cleanup fixtures; does not launch a browser or any model."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
CLI=ROOT/'scripts/verify_portfolio_browser.py'


def run(output):
    output.mkdir(parents=True,exist_ok=False)
    checks=[]
    for kind in ['timeout','failure']:
        destination=output/kind
        result=subprocess.run([sys.executable,'-B',str(CLI),'--output',str(destination),'--qa-fixture',kind],capture_output=True,text=True,timeout=20)
        (output/(kind+'.log')).write_text(result.stdout+result.stderr)
        assert result.returncode!=0
        receipt=json.loads((destination/'receipt.json').read_text())
        control=receipt['tasks'][0]
        assert control['status']=='failed' and control['reason']==('timeout' if kind=='timeout' else 'child_failed')
        assert control['cleanup']['clean'] and not control['cleanup']['forced']
        assert control['owned_processes_remaining']==0 and control['recorded_identities']>=2
        checks.append(kind+' stops and reaps its recorded helper/descendant identities')
    receipt=dict(status='passed',checks=checks,browser_launched=False,new_model_calls=0)
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return receipt


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    print(json.dumps(run(parser.parse_args().output.resolve()),indent=2))
