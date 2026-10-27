"""Single-use scientific stage clipped to the original laptop deadline."""
import argparse
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
COURSE=ROOT.parent
sys.path[:0]=[str(ROOT/'src'),str(COURSE)]


def main():
    started=time.monotonic()
    from clarify_video.reranker_data import sha
    from clarify_video.reranker_nested_control import validate
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared',type=Path,required=True)
    parser.add_argument('--activation',type=Path,required=True)
    args=parser.parse_args()
    manifest,request=validate(ROOT,args.prepared,args.activation)
    prepared=args.prepared.resolve()
    import psutil
    import research_stage as stage
    from run_weather import atomic_json
    guard=None
    with (COURSE/'outputs/phase2-pilots-20261015/compute.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        # Exclusive creation precedes every actual launch; failures consume this activation.
        with (prepared/'activation-consumed.json').open('x') as out:
            json.dump(dict(request,activation_sha256=sha(args.activation),consumed_at=datetime.now(timezone.utc).isoformat(),supervisor_pid=os.getpid(),supervisor_create_time=psutil.Process().create_time()),out,indent=2)
        ledger=prepared/'ledger';ledger.mkdir(exist_ok=False)
        deadline=datetime.fromisoformat(manifest['hard_stop_at']).timestamp()
        available=deadline-time.time()-45
        if available<150:raise ValueError('Insufficient original window for measured projection and cleanup')
        protocol=ROOT/'docs/reranker-nested-execution-20261019.md'
        plan=dict(research_memo=str(protocol.relative_to(COURSE)),research_memo_sha256=sha(protocol),session_max_seconds=min(1800,available),aggregate_heavy_process_wall_seconds=1800,sampled_process_tree_memory_bytes=3000000000,cpu_threads=2,scientific_cv_authorized=True,hard_stop_at=manifest['hard_stop_at'])
        atomic_json(ledger/'plan.json',plan)
        setup_debit=max(5.,time.monotonic()-started+2.)
        atomic_json(ledger/'state.json',dict(status='idle',plan_sha256=sha(ledger/'plan.json'),active_stage=None,heavy_process_wall_seconds_used=setup_debit,stage_receipts=[dict(kind='conservative_controller_setup_debit',status='complete',wall_seconds=setup_debit)]))
        stage.BATCH=ledger
        recipe=dict(worker_script=str(ROOT/'scripts/run_reranker_nested.py'),qa=False,source_sha256=manifest['source_sha256'],prepared=str(prepared),manifest_sha256=sha(prepared/'manifest.json'),activation_sha256=sha(prepared/'activation-consumed.json'),experiment='cmpe401-reranker-v1-nested-scientific')
        environment=dict(os.environ,OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2',CUDA_VISIBLE_DEVICES='-1',PYTHONDONTWRITEBYTECODE='1')
        os.environ.update(environment)
        try:
            guard=subprocess.Popen(['/usr/bin/caffeinate','-i','-w',str(os.getpid())],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            guard_identity=dict(pid=guard.pid,create_time=psutil.Process(guard.pid).create_time(),bound_to_supervisor=os.getpid())
            atomic_json(prepared/'sleep-guard.json',guard_identity)
            control=stage.run_stage(prepared/'experiment',recipe,min(1800-setup_debit,deadline-time.time()-45),ROOT/'.venv/bin/python')
            result_path=prepared/'experiment/result.json'
            worker_result=json.loads(result_path.read_text()) if result_path.exists() else None
            passed=control['status']=='complete' and worker_result is not None and worker_result['status']=='complete'
            atomic_json(prepared/'scientific-ending.json',dict(control=control,resource_control_completed=control['status']=='complete',scientific_complete=passed,worker_result=worker_result,scientific_run_started=True,automatic_followup=False))
        finally:
            if guard is not None and guard.poll() is None:
                guard.terminate();guard.wait(timeout=3)


if __name__=='__main__':
    main()
