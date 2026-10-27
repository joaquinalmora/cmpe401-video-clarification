"""Supervise the isolated browser acceptance, including failure/timeout cleanup."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src')]
import psutil
from clarify_video import scoped_supervision as supervisor
from clarify_video.studio_runtime import permitted,write_new,digest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    if '--fixture-worker' in sys.argv:
        parser.add_argument('--fixture-worker',type=Path,required=True)
        parser.add_argument('--fixture-kind',choices=['timeout','failure'],required=True)
        args=parser.parse_args()
        child=subprocess.Popen([sys.executable,'-B','-c','import time;time.sleep(30)'],start_new_session=True)
        write_new(permitted(args.fixture_worker),supervisor.identity(psutil.Process(child.pid)))
        time.sleep(.5)
        if args.fixture_kind=='failure':raise SystemExit(3)
        time.sleep(30)
        return
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--browser',type=Path)
    parser.add_argument('--puppeteer-module')
    parser.add_argument('--qa-fixture',choices=['timeout','failure'])
    args=parser.parse_args();output=permitted(args.output);output.mkdir(parents=True,exist_ok=False)
    if args.qa_fixture:
        command=[sys.executable,'-B',str(Path(__file__).resolve()),'--fixture-worker',str(output/'fixture-child.json'),'--fixture-kind',args.qa_fixture]
    else:
        command=[sys.executable,'-B',str(ROOT/'scripts/check_video_studio_browser.py'),'--output',str(output/'task')]
        if args.browser is not None:command+=['--browser',str(args.browser)]
        if args.puppeteer_module is not None:command+=['--puppeteer-module',args.puppeteer_module]
    interrupted=False
    def stop(*_):
        nonlocal interrupted
        interrupted=True
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    child=None;owned={};peak=0;reason=None;error=None;began=time.monotonic()
    timeout=2 if args.qa_fixture else 180
    try:
        with (output/'acceptance.log').open('x') as log:
            child=subprocess.Popen(command,stdout=log,stderr=log,stdin=subprocess.DEVNULL,start_new_session=True)
            item=supervisor.identity(psutil.Process(child.pid));owned[item['pid'],item['created']]=item
            while child.poll() is None:
                supervisor.capture(owned,output)
                rss=0
                for item in owned.values():
                    if supervisor.alive(item):
                        try:rss+=psutil.Process(item['pid']).memory_info().rss
                        except psutil.NoSuchProcess:pass
                peak=max(peak,rss)
                if interrupted:reason='user_cancel'
                elif rss>3_000_000_000:reason='memory'
                elif time.monotonic()-began>=timeout:reason='timeout'
                if reason:break
                time.sleep(.05)
    except Exception as problem:
        reason='supervisor_error';error=dict(type=type(problem).__name__,reason=str(problem))
    finally:
        cleanup=supervisor.cleanup(child,owned,output,5) if child is not None else dict(clean=True,forced=False,remaining_pids=[],inspection_errors=[])
        if child is not None:child.wait(timeout=5)
    if reason is None and child.returncode!=0:reason='child_failed'
    remaining=[item for item in owned.values() if supervisor.alive(item)]
    passed=reason is None and cleanup['clean'] and not cleanup['forced'] and not remaining
    receipt=dict(status='passed' if passed else 'failed',reason=reason,error=error,returncode=child.returncode if child is not None else None,
                 cleanup=cleanup,recorded_identities=len(owned),owned_processes_remaining=len(remaining),
                 wall_seconds=time.monotonic()-began,peak_tree_rss_bytes=peak,timeout_seconds=timeout,
                 synthetic_only=True,real_model_calls=0,source_sha256={str(p):digest(p) for p in [Path(__file__).resolve(),ROOT/'scripts/check_video_studio_browser.py',ROOT/'src/clarify_video/scoped_supervision.py']})
    write_new(output/'control.json',receipt)
    if passed:
        accepted=json.loads((output/'task/receipt.json').read_text())
        if accepted['status']!='passed':raise ValueError('Browser acceptance receipt did not pass')
        write_new(output/'receipt.json',dict(status='passed',acceptance=accepted,supervision=receipt))
    print(json.dumps(dict(status=receipt['status'],reason=reason,output=str(output),owned_processes_remaining=len(remaining),screenshots=str(output/'task/browser'),real_model_calls=0),indent=2))
    if not passed:raise SystemExit(1)


if __name__=='__main__':main()
