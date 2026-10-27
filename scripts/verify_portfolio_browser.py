"""One bounded Terminal check for studio use and the recorded long-video view.

Only generated fixtures/closed saved evidence and fresh isolated browser
profiles are used. No model, participant storage or external service is used.
"""
import argparse
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
import psutil
from clarify_video import scoped_supervision as supervisor
from clarify_video.studio_runtime import permitted,write_new,digest


def watched(command,output,seconds,stop):
    output.mkdir(parents=True,exist_ok=False)
    child=None;owned={};peak=0;reason=None;error=None;cleanup=None;began=time.monotonic()
    try:
        with (output/'process.log').open('x') as log:
            child=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True,
                env=os.environ|{'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2'})
            identity=supervisor.identity(psutil.Process(child.pid));owned[identity['pid'],identity['created']]=identity
            while child.poll() is None:
                supervisor.capture(owned,output)
                rss=0
                for item in owned.values():
                    if supervisor.alive(item):
                        try:rss+=psutil.Process(item['pid']).memory_info().rss
                        except psutil.NoSuchProcess:pass
                peak=max(peak,rss)
                if stop():reason='user_cancel'
                elif rss>3_000_000_000:reason='memory'
                elif time.monotonic()-began>=seconds:reason='timeout'
                if reason:break
                time.sleep(.02)
    except Exception as problem:
        reason='supervisor_error';error=dict(type=type(problem).__name__,reason=str(problem))
    finally:
        if child is not None:
            cleanup=supervisor.cleanup(child,owned,output,5)
            child.wait(timeout=5)
        else:
            cleanup=dict(clean=True,forced=False,remaining_pids=[],inspection_errors=[])
    if reason is None and child.returncode!=0:reason='child_failed'
    remaining=[item for item in owned.values() if supervisor.alive(item)]
    passed=reason is None and cleanup['clean'] and not cleanup['forced'] and not remaining
    receipt=dict(status='passed' if passed else 'failed',reason=reason,error=error,command=command,
        returncode=child.returncode if child is not None else None,cleanup=cleanup,
        recorded_identities=len(owned),owned_processes_remaining=len(remaining),wall_seconds=time.monotonic()-began,
        timeout_seconds=seconds,peak_tree_rss_bytes=peak,new_model_calls=0)
    write_new(output/'control.json',receipt)
    return receipt


def main():
    if '--fixture-worker' in sys.argv:
        parser=argparse.ArgumentParser();parser.add_argument('--fixture-worker',choices=['timeout','failure'],required=True)
        args=parser.parse_args()
        subprocess.Popen([sys.executable,'-B','-c','import time;time.sleep(30)'],start_new_session=True)
        time.sleep(.5)
        if args.fixture_worker=='failure':raise SystemExit(3)
        time.sleep(30);return
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared',type=Path,default=ROOT/'outputs/long-video-generated-ready-20261027')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--browser',type=Path,default=Path('/Applications/Brave Browser.app/Contents/MacOS/Brave Browser'))
    parser.add_argument('--puppeteer-module',type=Path,default=Path.home()/'.agents/skills/hallmark/node_modules/puppeteer-core')
    parser.add_argument('--qa-fixture',choices=['timeout','failure'])
    args=parser.parse_args();output=permitted(args.output);output.mkdir(parents=True,exist_ok=False)
    interrupted=False
    def stop(*_):
        nonlocal interrupted
        interrupted=True
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    tasks=[];began=time.monotonic();error=None
    try:
        if args.qa_fixture:
            command=[sys.executable,'-B',str(Path(__file__).resolve()),'--fixture-worker',args.qa_fixture]
            tasks.append(watched(command,output/'fixture',2,lambda:interrupted))
        else:
            for path in [args.browser,args.puppeteer_module]:
                if 'Confidential' in path.parts or 'Confidential' in path.resolve().parts:raise ValueError('Confidential tooling forbidden')
            if not args.browser.is_file() or not args.puppeteer_module.is_dir():
                raise ValueError('Explicitly installed Chromium browser and Puppeteer Core are required')
            from export_long_video_view import export
            export(args.prepared,output/'view')
            page=(output/'view/index.html').read_text()
            match=re.search(r'<script[^>]*id=[\"\']run-data[\"\'][^>]*>(.*?)</script>',page,re.S)
            write_new(output/'run-data.json',json.loads(match[1]))
            commands=[('studio',[sys.executable,'-B',str(ROOT/'scripts/verify_studio_browser.py'),
                '--output',str(output/'studio'),'--browser',str(args.browser),'--puppeteer-module',str(args.puppeteer_module)],180),
                ('recorded-view',['node',str(ROOT/'tests/e2e_long_video_view.mjs'),'--html',str(output/'view/index.html'),
                '--fixture',str(output/'run-data.json'),'--output',str(output/'browser'),
                '--puppeteer',str(args.puppeteer_module/'lib/puppeteer/puppeteer-core.js'),'--browser',str(args.browser)],120)]
            for name,command,limit in commands:
                remaining=360-(time.monotonic()-began)
                if remaining<=5 or interrupted:break
                result=watched(command,output/(name+'-control'),min(limit,remaining-5),lambda:interrupted)
                result['name']=name;tasks.append(result)
                if not result['cleanup']['clean'] or result['reason'] in ['memory','user_cancel','supervisor_error']:break
    except Exception as problem:
        error=dict(type=type(problem).__name__,reason=str(problem))
    expected=1 if args.qa_fixture else 2
    passed=error is None and len(tasks)==expected and all(task['status']=='passed' for task in tasks)
    receipt=dict(status='passed' if passed else 'failed',tasks=tasks,error=error,wall_seconds=time.monotonic()-began,
        timeout_seconds=360,new_model_calls=0,existing_browser_or_participant_storage_access=False,
        qa_fixture=args.qa_fixture,source_sha256={str(p.relative_to(ROOT)):digest(p) for p in [Path(__file__).resolve(),ROOT/'tests/e2e_long_video_view.mjs',ROOT/'scripts/export_long_video_view.py']})
    write_new(output/'receipt.json',receipt)
    print(json.dumps(dict(status=receipt['status'],output=str(output),tasks=[dict(name=t.get('name','fixture'),status=t['status'],reason=t['reason']) for t in tasks],error=error,new_model_calls=0),indent=2))
    if not passed:raise SystemExit(1)


if __name__=='__main__':main()
