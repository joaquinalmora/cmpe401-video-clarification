"""Public smoke command must refuse unverified real work and retain a full fixture run."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def run(output):
    output.mkdir(parents=True,exist_ok=False)
    script=ROOT/'scripts/check_video_studio_pipeline.py'
    rejected=output/'unverified-real'
    result=subprocess.run([sys.executable,'-B',str(script),'--mode','live','--output',str(rejected)],capture_output=True,text=True,timeout=15)
    (output/'refusal.log').write_text(result.stdout+result.stderr)
    assert result.returncode!=0 and not rejected.exists()
    assert 'readiness' in result.stderr.lower(),result.stderr
    result=subprocess.run([sys.executable,'-B',str(script),'--mode','synthetic','--output',str(output/'synthetic')],capture_output=True,text=True,timeout=40)
    (output/'pipeline.log').write_text(result.stdout+result.stderr)
    assert result.returncode==0,result.stdout+result.stderr
    receipt=json.loads((output/'synthetic/pipeline-receipt.json').read_text())
    assert receipt['status']=='complete' and receipt['real_model_calls']==0
    assert receipt['closure']['controls']==2 and receipt['replay']['status']=='verified'
    assert receipt['scripted_reply']=='overlap' and receipt['strategy']=='always_search'
    checks=['real mode requires current QA readiness before creating or processing a workspace',
            'one public command completes the fixed generated-video pipeline, replay and owned-resource closure']
    final=dict(status='passed',checks=checks,synthetic_only=True,real_model_calls=0)
    (output/'receipt.json').write_text(json.dumps(final,indent=2)+'\n');return final


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    print(json.dumps(run(parser.parse_args().output.resolve()),indent=2))
