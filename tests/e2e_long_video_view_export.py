"""Closed-run -> standalone recorded-view HTML -> exact pure replay.

No browser is implied by this process proof. The separate browser test checks
playback/layout. Failure cases: open/incomplete run, rewritten trace bytes,
synthetic evidence presented as real, source mutation and output replacement.
"""
import argparse
import base64
from datetime import datetime,timedelta,timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
CLI=ROOT/'scripts/export_long_video_view.py'
RUNTIME=ROOT/'scripts/run_long_video.py'


def run(output):
    output.mkdir(parents=True,exist_ok=False)

    def process(name,script,*args,success=True):
        result=subprocess.run([sys.executable,'-B',str(script),*map(str,args)],capture_output=True,text=True,timeout=90,
                              env=os.environ|{'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2'})
        (output/(name+'.log')).write_text(result.stdout+result.stderr)
        assert (result.returncode==0)==success,result.stdout+result.stderr
        return result

    prepared=output/'run'
    process('prepare',RUNTIME,'prepare','--output',prepared)
    cutoff=(datetime.now(timezone.utc)+timedelta(minutes=12)).isoformat()
    process('execute',RUNTIME,'execute','--prepared',prepared,'--instruction','Synthetic viewer-export process test; zero model calls','--hard-stop-at',cutoff)
    original={name:hashlib.sha256((prepared/name).read_bytes()).hexdigest() for name in ['manifest.json','ending.json','ledger/state.json','final-trace.json']}
    destination=output/'view'
    process('export',CLI,'--prepared',prepared,'--output',destination)
    page=(destination/'index.html').read_text()
    assert not any(token in page for token in ['__VIEW_CSS__','__VIEW_JS__','__RUN_DATA__'])
    match=re.search(r'<script[^>]*id=[\"\']run-data[\"\'][^>]*>(.*?)</script>',page,re.S)
    assert match,'Inert run-data script is missing'
    data=json.loads(match[1])
    assert data['evidenceMode']=='synthetic_fixture' and data['metrics']['localizerCalls']==0
    raw=base64.b64decode(data['traceBase64'])
    assert raw==(prepared/'final-trace.json').read_bytes()
    assert hashlib.sha256(base64.b64decode(data['videoBase64'])).hexdigest()==json.loads((prepared/'manifest.json').read_text())['video_sha256']
    downloaded=output/'downloaded.json';downloaded.write_bytes(raw)
    process('raw-replay',ROOT/'scripts/long_video.py','replay','--input',downloaded,'--output',output/'replay.json')
    assert json.loads((output/'replay.json').read_text())['state']['selected']==data['selected']
    process('portable-feature-replay',destination/'replay/replay.py','--output',output/'portable-replay.json')
    portable=json.loads((output/'portable-replay.json').read_text())
    assert portable['status']=='verified' and portable['coarse_frames']==150 and portable['events']==5
    assert portable['new_model_calls']==0 and portable['selected']==data['selected']
    assert all(hashlib.sha256((prepared/name).read_bytes()).hexdigest()==value for name,value in original.items())
    old=(destination/'index.html').read_bytes()
    process('overwrite-denied',CLI,'--prepared',prepared,'--output',destination,success=False)
    assert (destination/'index.html').read_bytes()==old
    incomplete=output/'incomplete';process('incomplete-prepare',RUNTIME,'prepare','--output',incomplete)
    process('incomplete-denied',CLI,'--prepared',incomplete,'--output',output/'refused',success=False)
    assert not (output/'refused').exists()
    receipt=dict(status='passed',checks=['Closed synthetic run exports a self-contained labelled view without mutating frozen evidence',
        'Embedded original media and trace preserve exact bytes; extracted trace and copied feature/decision bundle replay',
        'Incomplete runs and existing output directories refuse publication/replacement'],
        browser_verified=False,synthetic_fixture=True,real_model_calls=0,
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [CLI,Path(__file__).resolve(),*sorted((ROOT/'web/long-video').glob('*'))] if p.is_file()})
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return receipt


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    result=run(parser.parse_args().output.resolve());print(json.dumps({k:v for k,v in result.items() if k!='source_sha256'},indent=2))
