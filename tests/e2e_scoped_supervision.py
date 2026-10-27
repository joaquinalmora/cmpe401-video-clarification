"""Real owned-process acceptance without models, broad process inventory or benchmark data."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT.parent), str(ROOT.parent / 'time-series-benchmark/scripts')]


def write(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')


def worker(output):
    cfg = json.loads((output / 'config.json').read_text())
    scenario = cfg['scenario']
    memory = 100_000_000 if scenario == 'memory' else 2_000_000
    # A fixture child remains alive long enough to be discovered before parent exit.
    code = ('import signal,time; ' +
            ('signal.signal(signal.SIGTERM,signal.SIG_IGN); ' if scenario == 'forced' else '') +
            f'payload=bytearray({memory}); time.sleep(' + ('.5)' if scenario in ['complete', 'cleanup_inspection_error'] else '60)'))
    if scenario == 'complete':
        code = ('import subprocess,sys,time; leaf=subprocess.Popen([sys.executable,"-B","-c",'
                '"import time; payload=bytearray(2000000); time.sleep(.3)"]); '
                'payload=bytearray(2000000); time.sleep(.5); leaf.wait()')
    child = subprocess.Popen([sys.executable, '-B', '-c', code],
                             start_new_session=scenario in ['detached', 'parent_exit', 'forced', 'leaked_complete', 'cleanup_inspection_error'])
    write(output / 'fixture-child.json', dict(pid=child.pid))
    if scenario == 'parent_exit':
        time.sleep(.5)
        os._exit(7)
    if scenario == 'leaked_complete':
        time.sleep(.4)
        write(output / 'result.json', dict(status='complete'))
        os._exit(0)
    if scenario == 'cleanup_inspection_error':
        subprocess.Popen([sys.executable, '-B', '-c', 'import time; time.sleep(60)'], start_new_session=True)
    if scenario == 'complete':
        child.wait(timeout=3)
        write(output / 'result.json', dict(status='complete'))
    else:
        time.sleep(60)


def run(output):
    from clarify_video import scoped_supervision as supervisor
    import psutil
    output.mkdir(parents=True, exist_ok=False)
    checks = []
    sentinel = subprocess.Popen([sys.executable, '-B', '-c', 'import time; time.sleep(60)'], start_new_session=True)
    sentinel_identity = supervisor.identity(psutil.Process(sentinel.pid))
    try:
        source = Path(__file__).resolve()
        bindings = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in
                    [source, ROOT / 'src/clarify_video/scoped_supervision.py', ROOT / 'scripts/run_intent_audit.py']}
        for scenario in ['complete', 'timeout', 'detached', 'parent_exit', 'memory', 'forced', 'discovery_error', 'supervisor_stop', 'leaked_complete', 'identity_error', 'cleanup_inspection_error', 'api_errno']:
            course = output / scenario
            ledger = course / 'ledger'
            ledger.mkdir(parents=True)
            (course / 'protocol.md').write_text('Synthetic scoped process supervision. No model execution.\n')
            plan = dict(research_memo='protocol.md', research_memo_sha256=supervisor.digest(course / 'protocol.md'),
                        session_max_seconds=8, aggregate_heavy_process_wall_seconds=8,
                        sampled_process_tree_memory_bytes=60_000_000 if scenario == 'memory' else 3000000000,
                        cpu_threads=2)
            write(ledger / 'plan.json', plan)
            write(ledger / 'state.json', dict(plan_sha256=supervisor.digest(ledger / 'plan.json'), active_stage=None,
                  heavy_process_wall_seconds_used=0., stage_receipts=[], status='idle'))
            stage = course / 'video-clarification/outputs/fixture'
            recipe = dict(worker_script=str(source), qa=True, scenario=scenario, source_sha256=bindings)
            import signal
            import threading
            timer = threading.Timer(.5, lambda: os.kill(os.getpid(), signal.SIGTERM)) if scenario == 'supervisor_stop' else None
            if timer is not None:
                timer.start()
            original_cdll = supervisor.ctypes.CDLL
            if scenario == 'api_errno':
                from types import SimpleNamespace
                import errno
                def fail_scoped_query(*unused):
                    supervisor.ctypes.CDLL = original_cdll
                    supervisor.ctypes.set_errno(errno.EACCES)
                    return 0  # Apple's wrapper can encode a syscall error as zero plus errno.
                supervisor.ctypes.CDLL = lambda *args, **kwargs: SimpleNamespace(proc_listchildpids=fail_scoped_query)
            try:
                receipt = supervisor.run_stage(stage, recipe, 4 if scenario == 'complete' else 2.5,
                             sys.executable, course, ledger, inject_discovery_error=scenario == 'discovery_error',
                             inject_identity_error=scenario == 'identity_error',
                             inject_cleanup_inspection_error=scenario == 'cleanup_inspection_error')
            finally:
                supervisor.ctypes.CDLL = original_cdll
                if timer is not None:
                    timer.cancel()
            assert sentinel.poll() is None, 'Unrelated harness-owned sentinel was signalled'
            identities = json.loads((stage / 'owned-processes.json').read_text())
            if scenario == 'cleanup_inspection_error':
                assert not receipt['cleanup']['clean'], receipt
                assert receipt['cleanup']['inspection_errors'], receipt
            else:
                assert receipt['cleanup']['clean'], receipt
            for identity in identities:
                assert not supervisor.alive(identity), identity
            if scenario not in ['identity_error', 'api_errno']:
                assert receipt['peak_tree_rss_bytes'] > 0
            if scenario == 'complete':
                assert receipt['status'] == 'complete', receipt
                child_pid = json.loads((stage / 'fixture-child.json').read_text())['pid']
                assert child_pid in {r['pid'] for r in identities}
                assert len(identities) >= 3, 'Nested worker/child/grandchild not captured'
            else:
                assert receipt['status'] == 'failed', receipt
                if scenario == 'memory':
                    assert receipt['termination_reason'] == 'memory', receipt
                    assert receipt['peak_tree_rss_bytes'] > plan['sampled_process_tree_memory_bytes']
                elif scenario == 'discovery_error':
                    assert receipt['termination_reason'] == 'supervisor_exception', receipt
                if scenario == 'forced':
                    assert receipt['cleanup']['forced'], receipt
                if scenario == 'supervisor_stop':
                    assert receipt['termination_reason'] == 'parent_signal', receipt
                if scenario == 'leaked_complete':
                    assert receipt['termination_reason'] == 'surviving_child', receipt
                if scenario == 'api_errno':
                    assert receipt['termination_reason'] == 'supervisor_exception', receipt
                    assert 'Parent-scoped child discovery failed' in receipt['error']['reason'], receipt
            state = json.loads((ledger / 'state.json').read_text())
            assert abs(state['heavy_process_wall_seconds_used']-sum(r['wall_seconds'] for r in state['stage_receipts'])) < 1e-6
            checks.append(scenario)
        # Refuse a forged start time without signalling an unrelated live process.
        child = subprocess.Popen([sys.executable, '-B', '-c', 'import time; time.sleep(.8)'])
        try:
            identity = dict(pid=child.pid, created=psutil.Process(child.pid).create_time()-10, pgid=os.getpgid(child.pid))
            assert not supervisor.alive(identity)
            assert supervisor.child_identities(identity) == []
            supervisor.signal_owned({(identity['pid'], identity['created']): identity}, signal.SIGTERM)
            assert child.poll() is None
        finally:
            child.wait(timeout=3)
        checks.append('forged_start_refused')
        # Force scoped buffer growth while all queried children belong to this harness.
        extra = [subprocess.Popen([sys.executable, '-B', '-c', 'import time; time.sleep(.5)']) for _ in range(2)]
        try:
            parent = supervisor.identity(psutil.Process())
            found = supervisor.child_identities(parent, initial_capacity=1)
            assert {p.pid for p in extra} <= {r['pid'] for r in found}
            try:
                supervisor.child_identities(parent, initial_capacity=1, max_capacity=1)
            except BufferError:
                pass
            else:
                raise AssertionError('Full child buffer was silently truncated')
        finally:
            for process in extra:
                process.wait(timeout=3)
        checks.extend(['scoped_buffer_growth', 'full_buffer_refused', 'unrelated_sentinel_untouched'])
        assert supervisor.child_identities(sentinel_identity) == []
        checks.append('empty_owned_parent')
        assert supervisor.alive(sentinel_identity)
        sentinel.terminate()
        sentinel.wait(timeout=3)
        receipt = dict(status='passed', checks=checks, source_sha256=bindings,
                       created_at=datetime.now(timezone.utc).isoformat(),
                       broad_pid_inventory_used=False, real_models_loaded=False,
                       backend='darwin_parent_scoped_libproc', resource_tree_sampling_exercised=True,
                       runtime_versions=dict(python=sys.version.split()[0], psutil=psutil.__version__))
        write(output / 'supervision.json', receipt)
        return receipt
    finally:
        if sentinel.poll() is None:
            assert supervisor.alive(sentinel_identity)
            sentinel.terminate()
            sentinel.wait(timeout=3)



if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', action='store_true')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--stop-at', type=float)
    a = parser.parse_args()
    if a.worker:
        worker(a.output)
    else:
        print(json.dumps(run(a.output.resolve()), indent=2))
