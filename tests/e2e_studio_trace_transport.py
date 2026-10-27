"""Fetch response -> saved artifact -> Python replay, including JS number coercion.

This is an offline transport reproduction, not a new browser/download capture.
The actual browser regression is the full e2e_studio_browser/parent replay check.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src')]
from clarify_video.studio_session import start,respond


def run(output):
    output.mkdir(parents=True,exist_ok=False)
    prediction=dict(query='Synthetic float-preservation fixture',duration=12.0,video_sha256='a'*64,
                    checkpoint_sha256='b'*64,backend='synthetic',region=[0.0,12.0],
                    candidates=[dict(start=4.0,end=6.0,score=.8)])
    trace=respond(start(prediction,'filter',1),'unsure')
    source=output/'response.json';source.write_text(json.dumps(trace,allow_nan=False))
    source_sha=hashlib.sha256(source.read_bytes()).hexdigest()
    script="""
import {readFile,writeFile} from 'node:fs/promises';
const [source,raw,normalized]=process.argv.slice(1);
const bytes=await readFile(source);
const url='data:application/json;base64,'+bytes.toString('base64');
const response=await fetch(url);
await writeFile(raw,await response.text(),{flag:'wx'});
const reparsed=await (await fetch(url)).json();
await writeFile(normalized,JSON.stringify(reparsed,null,2),{flag:'wx'});
"""
    raw=output/'raw-response.json';normalized=output/'normalized-response.json'
    result=subprocess.run(['node','--input-type=module','-e',script,str(source),str(raw),str(normalized)],capture_output=True,text=True,timeout=15)
    (output/'node.log').write_text(result.stdout+result.stderr);assert result.returncode==0,result.stderr
    assert raw.read_bytes()==source.read_bytes() and json.loads(raw.read_text())==json.loads(normalized.read_text())
    checks=[]
    for path,expected in [(normalized,False),(raw,True)]:
        command=[sys.executable,'-B',str(ROOT/'scripts/video_studio_session.py'),'replay','--input',str(path),'--output',str(output/(path.stem+'-replay.json'))]
        result=subprocess.run(command,capture_output=True,text=True,timeout=15,env=os.environ|dict(PYTHONDONTWRITEBYTECODE='1'))
        (output/(path.stem+'.log')).write_text(result.stdout+result.stderr)
        assert (result.returncode==0)==expected,result.stdout+result.stderr
        if not expected:assert 'Event hash differs' in result.stderr
    assert hashlib.sha256(source.read_bytes()).hexdigest()==source_sha
    checks=['JavaScript parsed/reserialized trace reproduces typed-number hash failure',
            'raw Fetch response text preserves bytes and passes the actual replay CLI']
    receipt=dict(status='passed',checks=checks,scope='Offline Fetch transport reproduction; no new browser capture',synthetic_only=True,real_model_calls=0)
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');return receipt


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    print(json.dumps(run(parser.parse_args().output.resolve()),indent=2))
