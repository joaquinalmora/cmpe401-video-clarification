"""Fixed generated-video operational pipeline, with no quality scoring or training."""
import argparse
import base64
from datetime import datetime,timedelta,timezone
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src')]
from clarify_video import studio_runtime as runtime
from clarify_video.studio_session import replay


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--mode',choices=['synthetic','live'],default='synthetic')
    parser.add_argument('--readiness',type=Path)
    args=parser.parse_args()
    if args.mode=='live':
        if args.readiness is None:raise ValueError('Current QA readiness receipt is required before real processing')
        readiness=runtime.read_json(runtime.permitted(args.readiness))
        expected=runtime.bindings()|{str(path):runtime.digest(path) for path in (ROOT/'web/studio').glob('*') if path.is_file()}
        if readiness['status']!='ready_for_generated_operational_smoke' or readiness['source_sha256']!=expected:
            raise ValueError('QA readiness does not bind the current runtime and interface')
        runtime.check_bindings(readiness['source_sha256'])
        runtime.check_bindings(readiness['asset_sha256'])
        for item in readiness['receipts']:
            if runtime.digest(item['path'])!=item['sha256'] or runtime.read_json(item['path'])['status']!='passed':
                raise ValueError('QA receipt differs or did not pass')
    prepared=runtime.permitted(args.output)
    runtime.prepare(prepared,args.mode)
    if args.mode=='live':
        frozen=runtime.read_json(prepared/'manifest.json')
        if any(frozen['source_sha256'].get(path)!=sha for path,sha in readiness['asset_sha256'].items()):
            raise ValueError('Prepared model assets differ from verified readiness')
        runtime.activate(prepared,'Current user continuation authority; Astra-reviewed fixed generated12s operational smoke only; one initial and at most one crop; no quality scoring or training.',
                         (datetime.now(timezone.utc)+timedelta(minutes=12)).isoformat())
    query='A light flashes in the center of the screen.'
    runtime.write_new(prepared/'invocation.json',dict(command=[sys.executable,'-B',str(Path(__file__).resolve()),*sys.argv[1:]],query=query,scripted_reply='overlap',strategy='always_search',transport='HTTP over socketpair/stdio; not browser/TCP'))
    cli=ROOT/'scripts/video_studio.py'
    with (prepared/'operational-server.log').open('x') as log:
        process=subprocess.Popen([sys.executable,'-B',str(cli),'serve','--prepared',str(prepared),'--transport','stdio'],
                                 stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,text=True)
        try:
            line=process.stdout.readline()
            if not line:raise RuntimeError('Studio server did not start; see operational-server.log')
            if json.loads(line)['transport']!='stdio':raise ValueError('Wrong operational transport')
            def request(path,body=None):
                frame=dict(method='GET' if body is None else 'POST',path=path,headers={'Content-Type':'application/json'},
                           body_base64='' if body is None else base64.b64encode(json.dumps(body).encode()).decode())
                process.stdin.write(json.dumps(frame)+'\n');process.stdin.flush()
                line=process.stdout.readline()
                if not line:raise RuntimeError('Studio transport ended; inspect preserved worker receipts')
                response=json.loads(line);payload=json.loads(base64.b64decode(response['body_base64']))
                if response['status']>=400:raise RuntimeError(payload['error'])
                return payload
            def settled(identifier):
                until=time.monotonic()+165
                while True:
                    state=request('/api/session/'+identifier)
                    if state['status'] not in ['searching','searching_again','pending_recovery']:return state
                    if time.monotonic()>=until:raise TimeoutError('Owned stage did not settle')
                    time.sleep(.1)
            initial=request('/api/search',dict(query=query,strategy='always_search'))
            initial=settled(initial['id'])
            runtime.write_new(prepared/'initial-state.json',initial)
            if initial['status']!='awaiting_reply':raise RuntimeError('Initial retrieval did not complete; no retry')
            request('/api/session/'+initial['id']+'/reply',dict(reply='overlap'))
            final=settled(initial['id'])
            runtime.write_new(prepared/'final-state.json',final)
            if final['status'] not in ['complete','unresolved'] or final['metrics']['completed_workers']!=2:
                raise RuntimeError('Operational recovery did not complete; no retry')
            trace=request('/api/session/'+initial['id']+'/trace')
            runtime.write_new(prepared/'downloaded-trace.json',trace)
            verified=dict(status='verified',state=replay(trace),events=len(trace['events']))
            runtime.write_new(prepared/'replay.json',verified)
        except Exception as error:
            runtime.write_new(prepared/'operational-failure.json',dict(type=type(error).__name__,reason=str(error)))
            raise
        finally:
            process.stdin.close()
            process.wait(timeout=20)
    closure=runtime.verify(prepared)
    results=[runtime.read_json(path) for path in (prepared/'sessions').glob('*/*/result.json')]
    receipt=dict(status='complete',mode=args.mode,query=query,scripted_reply='overlap',strategy='always_search',
                 terminal_state=final['status'],closure=closure,replay=verified,
                 real_model_calls=sum(r['real_model_calls'] for r in results),
                 model_call_unit='localizer retrieval forward; encoder requests are counted separately',
                 workers=[dict(resources=r['resources'],provenance=r['provenance']) for r in results],
                 quality_scoring=False,training=False,human_answers=False,browser_tcp_verified=False)
    runtime.write_new(prepared/'pipeline-receipt.json',receipt)
    print(json.dumps(dict(status='complete',mode=args.mode,terminal_state=final['status'],closure=closure,
                         localizer_calls=receipt['real_model_calls'],quality_scoring=False),indent=2))


if __name__=='__main__':main()
