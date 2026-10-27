"""Prospective target-free natural-demo coordinator with shared prediction calls."""
import argparse
import base64
from datetime import datetime,timedelta,timezone
import fcntl
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from clarify_video import studio_runtime as runtime,studio_session as engine
from clarify_video.studio_natural_selection import select_demo

PROTOCOL=ROOT/'docs/video-studio-natural-20261026.md'
SELECTOR_RECEIPT=ROOT/'outputs/studio-natural-selection-final-QA-20261026/receipt.json'
REGRESSION_RECEIPT=ROOT/'reports/studio-browser-fix-20261026/regressions.json'
POLICIES=['original','filter','recover_if_empty','always_search']
SCOPE='video-studio-natural-demo-v1'


def permitted(value):
    path=Path(value)
    if 'Confidential' in path.parts:raise ValueError('Confidential lexical path forbidden')
    return runtime.permitted(path)


def outer_source_bindings():
    paths=[Path(__file__).resolve(),PROTOCOL,ROOT/'src/clarify_video/studio_natural_selection.py',ROOT/'tests/e2e_studio_natural_demo.py']
    paths += [p for p in (ROOT/'web/studio').glob('*') if p.is_file()]
    return runtime.bindings()|{str(p):runtime.digest(p) for p in paths}


def readiness_at(path):
    path=permitted(path);ready=runtime.read_json(path);sources=outer_source_bindings()
    if set(ready)!={'scope','source_sha256','selector_receipt','regressions_receipt','coordinator_receipt'} or ready['scope']!='video-studio-natural-readiness-v1' or ready['source_sha256']!=sources:raise ValueError('Current exact natural-demo source readiness required')
    evidence={str(path):runtime.digest(path)}
    for key,known in [('selector_receipt',SELECTOR_RECEIPT),('regressions_receipt',REGRESSION_RECEIPT),('coordinator_receipt',None)]:
        item=ready[key]
        if set(item)!={'path','sha256'}:raise ValueError('Exact readiness evidence reference required')
        source=Path(item['path'])
        if known is not None:
            if source!=known:raise ValueError('Named selector/regression evidence required')
        else:source=permitted(source)
        if runtime.digest(source)!=item['sha256']:raise ValueError('Readiness evidence changed')
        record=runtime.read_json(source)
        if record['status']!='passed':raise ValueError('Passed readiness evidence required')
        if key=='regressions_receipt' and (record['tests']!=62 or record['exit_code']!=0):raise ValueError('Required62 regressions must pass')
        if key=='coordinator_receipt' and (record['synthetic_only'] is not True or record['source_sha256']!=sources):raise ValueError('Source-bound synthetic coordinator E2E required')
        evidence[str(source)]=item['sha256']
    return evidence


def prepare(output,mode='synthetic',readiness=None):
    output=permitted(output)
    if output.exists():raise ValueError('Fresh outer contract/workspace required')
    if mode not in ['synthetic','live']:raise ValueError('Unknown mode')
    sources=outer_source_bindings();evidence={}
    if mode=='live':
        if readiness is None:raise ValueError('Live preparation requires current source-bound readiness')
        evidence=readiness_at(readiness);selection=select_demo()
    elif readiness is not None:raise ValueError('Synthetic mode does not consume live readiness')
    output.mkdir(parents=True);workspace=output/'workspace'
    if mode=='live':runtime.prepare(workspace,'live',Path(selection['media_path']))
    else:runtime.prepare(workspace,'synthetic')
    m=runtime.manifest_at(workspace)
    if mode=='synthetic':
        media=workspace/'assets/video.mp4'
        selection=dict(scope='explicit-generated-synthetic-fixture-not-natural-media',selection=dict(source_video_id='synthetic-fixture',vid='synthetic-fixture_0_12',qid='synthetic',query='A synthetic object moves to the right.',duration=12.),
                       media_path=str(media),media_sha256=m['video_sha256'],media_bytes=media.stat().st_size,provenance_sha256={},scripted_reply='later',annotation_targets_read=False,quality_scoring=False,no_redraw=True)
    if m['video_sha256']!=selection['media_sha256'] or abs(m['duration']-selection['selection']['duration'])>.05:raise ValueError('Copied source media hash/duration identity differs')
    inputs={str(workspace/'manifest.json'):runtime.digest(workspace/'manifest.json'),str(workspace/'source-freeze.json'):runtime.digest(workspace/'source-freeze.json'),m['video_path']:m['video_sha256'],**selection['provenance_sha256'],**evidence}
    if mode=='live':inputs[selection['media_path']]=selection['media_sha256']
    contract=dict(scope=SCOPE,mode=mode,workspace=str(workspace),workspace_manifest_sha256=runtime.digest(workspace/'manifest.json'),selection=selection,query=selection['selection']['query'],scripted_reply='later',policies=POLICIES,
                  max_initial_calls=1,max_shared_recovery_calls=1,source_sha256=sources|m['source_sha256'],input_sha256=inputs,readiness_path=str(permitted(readiness)) if readiness is not None else None,
                  seconds_cap=600,qa_debit_seconds=180,report_reserve_seconds=120,worker_seconds_cap=300,stage_seconds_cap=150,cpu_threads=2,memory_bytes=3000000000,
                  annotation_targets_read=False,quality_scoring=False,no_redraw=True,legacy_generated_default_query_used=False)
    runtime.write_new(output/'contract.json',contract);runtime.write_new(output/'contract-freeze.json',dict(contract_sha256=runtime.digest(output/'contract.json')))
    return dict(status='prepared',mode=mode,prepared=str(output),query=contract['query'],scripted_reply='later',quality_scoring=False)


def contract_at(prepared):
    prepared=permitted(prepared);c=runtime.read_json(prepared/'contract.json')
    if runtime.read_json(prepared/'contract-freeze.json')!={'contract_sha256':runtime.digest(prepared/'contract.json')}:raise ValueError('Outer contract freeze changed')
    if c['scope']!=SCOPE or c['workspace']!=str(prepared/'workspace') or c['policies']!=POLICIES or c['scripted_reply']!='later' or c['query']!=c['selection']['selection']['query'] or c['max_initial_calls']!=1 or c['max_shared_recovery_calls']!=1:raise ValueError('Fixed source/query/reply/policy contract differs')
    runtime.check_bindings(c['source_sha256']);runtime.check_bindings(c['input_sha256'])
    if c['workspace_manifest_sha256']!=runtime.digest(prepared/'workspace/manifest.json') or c['input_sha256'].get(str(prepared/'workspace/manifest.json'))!=c['workspace_manifest_sha256']:raise ValueError('Exact outer-bound workspace manifest required')
    m=runtime.manifest_at(prepared/'workspace')
    if c['mode']!=m['mode'] or m['video_sha256']!=c['selection']['media_sha256'] or abs(m['duration']-c['selection']['selection']['duration'])>.05:raise ValueError('Workspace media/source identity differs')
    if c['mode']=='live':readiness_at(c['readiness_path'])
    return c,m


def activate_live(prepared,c,m,instruction,cutoff):
    from clarify_video import scoped_supervision as supervisor
    workspace=prepared/'workspace';sha=runtime.digest(prepared/'contract.json')
    if (workspace/'activation-consumed.json').exists() or (workspace/'ledger').exists():raise ValueError('Workspace activation consumed; no reset')
    runtime.write_new(workspace/'activation-consumed.json',dict(manifest_sha256=runtime.digest(workspace/'manifest.json'),outer_contract_sha256=sha,instruction=instruction,created_at=datetime.now(timezone.utc).isoformat(),hard_stop_at=cutoff.isoformat()))
    ledger=workspace/'ledger';ledger.mkdir()
    runtime.write_new(ledger/'plan.json',dict(research_memo=str(PROTOCOL.relative_to(ROOT.parent)),research_memo_sha256=runtime.digest(PROTOCOL),outer_contract_sha256=sha,
                      session_max_seconds=600,aggregate_heavy_process_wall_seconds=600,sampled_process_tree_memory_bytes=3000000000,cpu_threads=2))
    supervisor.save(ledger/'state.json',dict(status='idle',active_stage=None,plan_sha256=runtime.digest(ledger/'plan.json'),heavy_process_wall_seconds_used=300.,stage_receipts=[dict(kind='setup_QA',wall_seconds=180.),dict(kind='verification_report_reserve',wall_seconds=120.)]))


def compare_policies(initial,crop,reply,folder):
    folder.mkdir();choices={};requested={}
    for policy in POLICIES:
        trace=engine.start(initial,'filter' if policy=='original' else policy)
        trace=engine.finish(trace) if policy=='original' else engine.respond(trace,reply)
        if trace['state']['status']=='pending_recovery':
            if crop is not None:
                if trace['state']['region']!=crop['region']:raise ValueError('Shared crop ROI differs from counterfactual locked request')
                trace=engine.recover(trace,crop)
            else:trace=engine.fail_recovery(trace,'Shared crop execution did not produce a prediction')
        state=engine.replay(trace);runtime.write_new(folder/(policy+'.json'),trace)
        requested[policy]=state['retrieval_calls'];choices[policy]=dict(status=state['status'],selected=state['selected'],reason=state['reason'],reply=state['reply'],replay_verified=True)
    return choices,requested


def execute(prepared,instruction,hard_stop_at):
    import psutil
    from clarify_video import scoped_supervision as supervisor
    prepared=permitted(prepared);c,m=contract_at(prepared);workspace=prepared/'workspace'
    if (prepared/'activation-consumed.json').exists():raise ValueError('Consumed outer activation; no retry')
    now=datetime.now(timezone.utc);cutoff=datetime.fromisoformat(hard_stop_at)
    if cutoff.tzinfo is None or not now+timedelta(seconds=180)<cutoff<=now+timedelta(minutes=15) or not instruction.strip():raise ValueError('Fresh bounded cutoff/instruction required')
    supervisor.child_identities(supervisor.identity(psutil.Process()))
    mutex=ROOT.parent/'outputs/phase2-pilots-20261015/compute.lock';mutex.parent.mkdir(parents=True,exist_ok=True)
    with mutex.open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        runtime.write_new(prepared/'activation-consumed.json',dict(contract_sha256=runtime.digest(prepared/'contract.json'),instruction=instruction,created_at=now.isoformat(),hard_stop_at=cutoff.isoformat()))
        if c['mode']=='live':activate_live(prepared,c,m,instruction,cutoff)
        else:runtime.check_activation(workspace)
    existing_activation=runtime.read_json(workspace/'activation-consumed.json');deadline=min(cutoff.timestamp(),datetime.fromisoformat(existing_activation['hard_stop_at']).timestamp())
    result=dict(status='failed',mode=c['mode'],query=c['query'],scripted_reply='later',quality_scoring=False,annotation_targets_read=False,no_redraw=True,
                independent_policy_latency_measured=False,shared_prediction_execution=True,browser_tcp_verified=False,transport='stdio_http_bridge',legacy_generated_default_query_used=False)
    process=None;cleanup=dict(clean=False,forced=False);buffer=bytearray();began=time.monotonic()
    def line():
        nonlocal buffer
        while b'\n' not in buffer:
            remaining=deadline-time.time()
            if remaining<=0 or not select.select([process.stdout],[],[],remaining)[0]:raise TimeoutError('Coordinator transport cutoff')
            chunk=os.read(process.stdout.fileno(),65536)
            if not chunk:raise RuntimeError('Studio transport ended; see preserved server log')
            buffer.extend(chunk)
        raw,_,rest=buffer.partition(b'\n');buffer=bytearray(rest);return json.loads(raw)
    def http(path,body=None):
        frame=dict(method='GET' if body is None else 'POST',path=path,headers={'Content-Type':'application/json'},body_base64='' if body is None else base64.b64encode(json.dumps(body).encode()).decode())
        process.stdin.write(json.dumps(frame).encode()+b'\n');process.stdin.flush();response=line();payload=json.loads(base64.b64decode(response['body_base64']))
        if response['status']>=400:raise RuntimeError(payload['error'])
        return payload
    def settled(identifier):
        while True:
            state=http('/api/session/'+identifier)
            if state['status'] not in ['searching','searching_again','pending_recovery']:return state
            if time.time()>=deadline:raise TimeoutError('Coordinator stage cutoff')
            time.sleep(.05)
    with (prepared/'server.log').open('x') as log:
        try:
            process=subprocess.Popen([sys.executable,'-B',str(ROOT/'scripts/video_studio.py'),'serve','--prepared',str(workspace),'--transport','stdio'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log)
            owner=supervisor.identity(psutil.Process(process.pid));runtime.write_new(prepared/'server-owner.json',owner)
            if line()['transport']!='stdio':raise ValueError('Owned stdio studio transport required')
            session=http('/api/search',dict(query=c['query'],strategy='always_search'));initial_state=settled(session['id']);runtime.write_new(prepared/'initial-state.json',initial_state)
            if initial_state['status']!='awaiting_reply':raise RuntimeError('Initial prediction did not complete; no retry')
            http('/api/session/'+session['id']+'/reply',dict(reply='later'));final=settled(session['id']);runtime.write_new(prepared/'final-state.json',final)
            folder=workspace/'sessions'/session['id'];initial=runtime.read_json(folder/'initial/result.json')['prediction'];crop=runtime.read_json(folder/'recovery/result.json')['prediction'] if (folder/'recovery/result.json').exists() else None
            pending=engine.respond(engine.start(initial,'always_search'),'later')['state']
            if crop is not None:
                actual_roi=runtime.read_json(folder/'recovery-request.json')['region']
                if pending['status']!='pending_recovery' or pending['region']!=actual_roi or crop['region']!=actual_roi:raise ValueError('Shared crop differs from actual locked request ROI')
                result['actual_shared_crop_region']=actual_roi
            result['policies'],result['requested_retrieval_calls_by_policy']=compare_policies(initial,crop,'later',prepared/'policy-traces')
            result.update(session_id=session['id'],terminal_state=final['status'])
            if pending['status']=='pending_recovery' and crop is None:raise RuntimeError('Required shared crop failed or was not executed; no retry')
            if final['status'] not in ['complete','unresolved']:raise RuntimeError('Studio session failed operationally; no retry')
            result['status']='complete'
        except Exception as error:result['error']=dict(type=type(error).__name__,reason=str(error))
        finally:
            if process is not None:
                process.stdin.close()
                try:process.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    cleanup['forced']=True;process.terminate()
                    try:process.wait(timeout=5)
                    except subprocess.TimeoutExpired:process.kill();process.wait(timeout=5)
                cleanup.update(clean=process.poll() is not None,returncode=process.returncode)
                if cleanup['forced'] or process.returncode!=0:result['status']='failed'
    result['server_cleanup']=cleanup
    try:
        result['closure']=runtime.verify(workspace);controls=[runtime.read_json(p) for p in (workspace/'sessions').glob('*/*/control.json')]
        workers=[runtime.read_json(p) for p in (workspace/'sessions').glob('*/*/result.json')]
        result.update(actual_shared_retrieval_calls=len(controls),real_model_calls=sum(w['real_model_calls'] for w in workers),
                      workers=[dict(resources=w['resources'],provenance=w['provenance']) for w in workers],execution_controller_seconds=time.monotonic()-began)
        if any(control['status']!='complete' for control in controls) or runtime.read_json(workspace/'ledger/state.json')['status']!='idle':result['status']='failed'
        if len(controls)>2:raise ValueError('At most one initial plus one shared crop permitted')
        if not cleanup['clean'] or supervisor.alive(runtime.read_json(prepared/'server-owner.json')):raise ValueError('Owned server did not end')
        contract_at(prepared)
    except Exception as error:result.update(status='failed',closure_error=dict(type=type(error).__name__,reason=str(error)))
    result['contract_sha256']=runtime.digest(prepared/'contract.json');runtime.write_new(prepared/'result.json',result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('prepare');p.add_argument('--output',required=True,type=Path);p.add_argument('--mode',choices=['synthetic','live'],default='synthetic');p.add_argument('--readiness',type=Path)
    p=sub.add_parser('execute');p.add_argument('--prepared',required=True,type=Path);p.add_argument('--hard-stop-at',required=True);p.add_argument('--instruction',required=True)
    a=parser.parse_args();result=prepare(a.output,a.mode,a.readiness) if a.command=='prepare' else execute(a.prepared,a.instruction,a.hard_stop_at)
    print(json.dumps(result,indent=2,allow_nan=False))
    if a.command=='execute' and result['status']!='complete':raise SystemExit(1)


if __name__=='__main__':main()
