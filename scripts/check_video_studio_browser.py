"""One Terminal command for the browser/TCP acceptance blocked in agent sandboxes.

Uses generated media, a fresh isolated browser profile and fixture predictions.
Does not load models, read participant/browser storage or publish anything.
"""
import argparse
import json
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src')]
from clarify_video.studio_runtime import permitted,write_new


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--browser',type=Path,default=Path('/Applications/Brave Browser.app/Contents/MacOS/Brave Browser'))
    parser.add_argument('--puppeteer-module',default=str(Path.home()/'.agents/skills/hallmark/node_modules/puppeteer-core'))
    args=parser.parse_args();output=permitted(args.output);output.mkdir(parents=True,exist_ok=False)
    if 'Confidential' in args.browser.parts or not args.browser.is_file():
        raise ValueError('An explicitly installed supported browser executable is required')
    prepared=output/'prepared';ready=output/'ready.json';cli=ROOT/'scripts/video_studio.py'
    prepare=[sys.executable,'-B',str(cli),'prepare','--output',str(prepared),'--mode','synthetic']
    result=subprocess.run(prepare,capture_output=True,text=True,timeout=30)
    (output/'prepare.log').write_text(result.stdout+result.stderr)
    if result.returncode:raise RuntimeError('Studio preparation failed; see prepare.log')
    with (output/'server.log').open('x') as log:
        server=subprocess.Popen([sys.executable,'-B',str(cli),'serve','--prepared',str(prepared),'--port','0','--ready-file',str(ready)],stdout=log,stderr=log)
        try:
            until=time.monotonic()+15
            while not ready.exists():
                if server.poll() is not None:raise RuntimeError('Local server did not start; see server.log')
                if time.monotonic()>=until:raise TimeoutError('Local server readiness')
                time.sleep(.05)
            url=json.loads(ready.read_text())['url']
            command=['node',str(ROOT/'tests/e2e_studio_browser.mjs'),'--output',str(output/'browser'),'--url',url,
                     '--browser',str(args.browser),'--puppeteer-module',args.puppeteer_module]
            with (output/'browser.log').open('x') as browser_log:
                result=subprocess.run(command,stdout=browser_log,stderr=subprocess.STDOUT,timeout=120)
            if result.returncode:raise RuntimeError('Browser acceptance failed; see browser.log and browser/failure.json')
            downloaded=output/'browser/downloaded-trace.json'
            replay=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/video_studio_session.py'),'replay','--input',str(downloaded),'--output',str(output/'replay.json')],capture_output=True,text=True,timeout=15)
            (output/'replay.log').write_text(replay.stdout+replay.stderr)
            if replay.returncode:raise RuntimeError('Downloaded trace replay failed')
        finally:
            if server.poll() is None:server.send_signal(signal.SIGTERM)
            server.wait(timeout=15)
    verified=subprocess.run([sys.executable,'-B',str(cli),'verify','--prepared',str(prepared)],capture_output=True,text=True,timeout=15)
    (output/'verification.log').write_text(verified.stdout+verified.stderr)
    if verified.returncode:raise RuntimeError('Final worker/ledger verification failed')
    receipt=dict(status='passed',browser=json.loads((output/'browser/receipt.json').read_text()),closure=json.loads(verified.stdout),replay=json.loads((output/'replay.json').read_text()),real_model_calls=0)
    write_new(output/'receipt.json',receipt);print(json.dumps(dict(status='passed',output=str(output),screenshots=str(output/'browser'),real_model_calls=0),indent=2))


if __name__=='__main__':main()
