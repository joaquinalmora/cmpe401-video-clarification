"""Sample only verified owned process trees using Darwin's parent-scoped public API.

No global PID inventory. API counts/errno follow Apple's libproc wrapper:
https://github.com/apple-oss-distributions/xnu/blob/main/libsyscall/wrappers/libproc/libproc.c
This is sampled resource supervision of trusted workers, not adversarial containment.
"""
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import psutil


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + '.tmp')
    with temporary.open('w') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def identity(process):
    return dict(pid=process.pid, created=process.create_time(), ppid=process.ppid(), pgid=os.getpgid(process.pid))


def alive(item):
    try:
        process = psutil.Process(item['pid'])
        return (abs(process.create_time()-item['created']) < .01 and process.is_running()
                and process.status() != psutil.STATUS_ZOMBIE)
    except psutil.NoSuchProcess:
        return False


def child_identities(parent, initial_capacity=16, max_capacity=4096):
    if not alive(parent):
        return []
    if sys.platform != 'darwin':
        raise RuntimeError('This source freeze requires the Darwin scoped process API')
    library = ctypes.CDLL('/usr/lib/libproc.dylib', use_errno=True)
    function = library.proc_listchildpids
    function.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
    function.restype = ctypes.c_int
    capacity = initial_capacity
    while True:
        buffer = (ctypes.c_int * capacity)()
        ctypes.set_errno(0)
        count = function(parent['pid'], buffer, ctypes.sizeof(buffer))
        error = ctypes.get_errno()
        if count < 0 or error:
            if not alive(parent):
                return []
            raise OSError(error, 'Parent-scoped child discovery failed')
        if not alive(parent):
            return []
        if count < capacity:
            break
        if capacity >= max_capacity:
            raise BufferError('Owned child inventory reached capacity; refuse truncation')
        capacity = min(capacity * 2, max_capacity)
    result = []
    for pid in buffer[:count]:
        try:
            child = psutil.Process(pid)
            record = identity(child)
            if record['ppid'] == parent['pid'] and alive(record) and alive(parent):
                result.append(record)
        except (psutil.NoSuchProcess, ProcessLookupError):
            pass  # Child exited between the scoped query and identity capture.
    return result


def capture(owned, output):
    queue = list(owned.values())
    visited = set()
    while queue:
        parent = queue.pop()
        key = (parent['pid'], parent['created'])
        if key in visited or not alive(parent):
            continue
        visited.add(key)
        for record in child_identities(parent):
            key = (record['pid'], record['created'])
            owned[key] = record
            queue.append(record)
    save(output / 'owned-processes.json', list(owned.values()))


def signal_owned(owned, signum, inspect=alive):
    groups, errors = {}, []
    for item in owned.values():
        try:
            if not inspect(item):
                continue
            group = os.getpgid(item['pid'])
            if group == item['pgid'] and group != os.getpgrp():
                groups.setdefault(group, []).append(item)
            elif inspect(item):
                os.kill(item['pid'], signum)
        except (psutil.NoSuchProcess, ProcessLookupError):
            pass
        except Exception as error:
            errors.append(dict(pid=item['pid'], phase='signal_identity', type=type(error).__name__, reason=str(error)))
    for group, vouchers in groups.items():
        for item in vouchers:
            try:
                if inspect(item) and os.getpgid(item['pid']) == group:
                    os.killpg(group, signum)
                    break
            except (psutil.NoSuchProcess, ProcessLookupError):
                pass
            except Exception as error:
                errors.append(dict(pid=item['pid'], phase='signal_group', type=type(error).__name__, reason=str(error)))
    return errors


def cleanup(child, owned, output, allowance, inspect=alive):
    until = time.monotonic()+allowance
    errors, forced = [], False
    # Popen ownership remains meaningful even when initial identity/receipt capture failed.
    if child.poll() is None and not any(item['pid'] == child.pid for item in owned.values()):
        try:
            record = identity(psutil.Process(child.pid))
            owned[(record['pid'], record['created'])] = record
        except Exception as error:
            errors.append(dict(pid=child.pid, phase='recover_direct_identity', type=type(error).__name__, reason=str(error)))
    def capture_available():
        # A failed branch does not prevent independently verified branches from cleanup.
        for parent in list(owned.values()):
            try:
                if alive(parent):
                    branch = {(parent['pid'], parent['created']): parent}
                    capture(branch, output)
                    owned.update(branch)
            except Exception as error:
                errors.append(dict(pid=parent['pid'], phase='cleanup_discovery', type=type(error).__name__, reason=str(error)))
        try:
            save(output / 'owned-processes.json', list(owned.values()))
        except Exception as error:
            errors.append(dict(phase='cleanup_identity_receipt', type=type(error).__name__, reason=str(error)))
    def remaining():
        unresolved = []
        for item in owned.values():
            try:
                if inspect(item):
                    unresolved.append(item['pid'])
            except Exception as error:
                unresolved.append(item['pid'])
                errors.append(dict(pid=item['pid'], phase='cleanup_inspection', type=type(error).__name__, reason=str(error)))
        if child.poll() is None and child.pid not in unresolved:
            unresolved.append(child.pid)
        return unresolved
    capture_available()
    errors.extend(signal_owned(owned, signal.SIGTERM, inspect))
    graceful_until = until-min(.5, allowance/3)
    while time.monotonic() < graceful_until:
        capture_available()
        if not remaining():
            return dict(clean=not errors, forced=False, remaining_pids=[], inspection_errors=errors)
        time.sleep(.02)
    forced = bool(remaining())
    if forced:
        errors.extend(signal_owned(owned, signal.SIGKILL, inspect))
    while time.monotonic() < until:
        if not remaining():
            break
        time.sleep(.02)
    unresolved = remaining()
    return dict(clean=not unresolved and not errors, forced=forced,
                remaining_pids=unresolved, inspection_errors=errors)


def run_stage(output, recipe, seconds, python, course, ledger, on_stop=None,
              inject_discovery_error=False, inject_launch_error=False, stop_check=None,
              inject_identity_error=False, inject_cleanup_inspection_error=False):
    """One owned worker, immutable ledger, finally cleanup; no broad PID searches."""
    output, course, ledger = map(Path, (output, course, ledger))
    if output.exists():
        raise ValueError('Refuse replacing stage evidence')
    if not output.is_relative_to(course / 'video-clarification/outputs'):
        raise ValueError('Stage must stay in its implementation output directory')
    if (inject_discovery_error or inject_launch_error or inject_identity_error or inject_cleanup_inspection_error) and recipe['qa'] is not True:
        raise ValueError('Failure injection is synthetic-only')
    locks = []
    for path in [ledger / 'compute.lock', course / 'time-series-benchmark/outputs/forda-study-training.lock',
                 course / 'time-series-benchmark/outputs/forda-pooling-training.lock']:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle = path.open('a')
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        locks.append(handle)
    plan = json.loads((ledger / 'plan.json').read_text())
    state = json.loads((ledger / 'state.json').read_text())
    if digest(ledger / 'plan.json') != state['plan_sha256'] or digest(course / plan['research_memo']) != plan['research_memo_sha256'] or state['active_stage'] is not None:
        raise ValueError('Ledger/protocol differs or earlier stage has no ending')
    prior = state['heavy_process_wall_seconds_used']
    if abs(prior-sum(r['wall_seconds'] for r in state['stage_receipts'])) > 1e-6:
        raise ValueError('Ledger arithmetic differs')
    window = min(seconds, plan['session_max_seconds'], plan['aggregate_heavy_process_wall_seconds']-prior)
    if window <= 0:
        raise ValueError('No remaining immutable resource budget')
    for path, expected in recipe['source_sha256'].items():
        if digest(path) != expected:
            raise ValueError('Frozen source changed: ' + path)
    output.mkdir(parents=True)
    recipe = dict(recipe, cpu_threads=2, sampled_memory_bytes=plan['sampled_process_tree_memory_bytes'],
                  window_seconds=window, supervision_backend='darwin_parent_scoped_libproc')
    save(output / 'config.json', recipe)
    started = time.monotonic()
    interrupted = False
    def stop(*unused):
        nonlocal interrupted
        interrupted = True
        if on_stop is not None:
            on_stop()
    previous = {s: signal.getsignal(s) for s in [signal.SIGTERM, signal.SIGINT]}
    for signum in previous:
        signal.signal(signum, stop)
    child, owned, cleanup_result = None, {}, None
    result = {'status': 'incomplete'}
    peak, reason, error_record = 0, None, None
    denied_cleanup_pid = None
    reserve = min(20., window / 3)
    launch = dict(supervisor_pid=os.getpid(), supervisor_create_time=psutil.Process().create_time(),
                  config_sha256=digest(output / 'config.json'), started_at=time.time())
    state.update(status='running', active_stage=launch)
    save(ledger / 'state.json', state)
    try:
        with (output / 'worker.log').open('w') as log:
            child = subprocess.Popen([str(python), '-B', recipe['worker_script'], '--worker',
                       '--output', str(output), '--stop-at', str(time.time()+window-reserve)],
                       stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                       start_new_session=True, cwd=course)
            if inject_identity_error:
                raise PermissionError('synthetic_initial_identity_error')
            record = identity(psutil.Process(child.pid))
            owned[(record['pid'], record['created'])] = record
            launch.update(worker_pid=child.pid, worker_create_time=record['created'])
            save(output / 'launch.json', launch)
            save(output / 'owned-processes.json', list(owned.values()))
            if inject_launch_error:
                raise RuntimeError('synthetic_monitor_failure_after_launch')
            while child.poll() is None:
                capture(owned, output)
                rss = 0
                for item in owned.values():
                    if alive(item):
                        try:
                            rss += psutil.Process(item['pid']).memory_info().rss
                        except psutil.NoSuchProcess:
                            pass
                peak = max(peak, rss)
                if inject_cleanup_inspection_error and len(owned) >= 3:
                    denied_cleanup_pid = json.loads((output / 'fixture-child.json').read_text())['pid']
                    raise PermissionError('synthetic_child_inspection_failure')
                if inject_discovery_error and (output / 'fixture-child.json').exists():
                    raise PermissionError('synthetic_scoped_discovery_error')
                if interrupted:
                    reason = 'parent_signal'
                elif rss > plan['sampled_process_tree_memory_bytes']:
                    reason = 'memory'
                elif time.monotonic()-started >= window-reserve:
                    reason = 'timeout'
                # Controller watcher communicates failures through a committed file, not a hidden thread error.
                control_stop = output / 'controller-stop.json'
                if control_stop.exists():
                    reason = json.loads(control_stop.read_text())['reason']
                if stop_check is not None:
                    reason = stop_check() or reason
                save(output / 'progress.json', dict(peak_tree_rss_bytes=peak,
                     elapsed_seconds=time.monotonic()-started, discovered_identities=len(owned)))
                if reason:
                    break
                time.sleep(.05)
            result_path = output / 'result.json'
            if result_path.exists():
                result = json.loads(result_path.read_text())
            if reason is None and child.poll() is not None and any(alive(item) for item in owned.values() if item['pid'] != child.pid):
                reason = 'surviving_child'
    except Exception as error:
        reason = 'supervisor_exception'
        error_record = dict(type=type(error).__name__, reason=str(error))
    finally:
        try:
            if child is not None:
                def inspect_cleanup(item):
                    if item['pid'] == denied_cleanup_pid:
                        raise psutil.AccessDenied(item['pid'])
                    return alive(item)
                cleanup_result = cleanup(child, owned, output, max(.2, min(5., window-(time.monotonic()-started))), inspect_cleanup)
                child.poll()
        finally:
            for signum, handler in previous.items():
                signal.signal(signum, handler)
            for handle in locks:
                handle.close()
    code = child.returncode if child is not None else None
    complete = code == 0 and reason is None and result['status'] == 'complete' and cleanup_result['clean']
    receipt = dict(status='complete' if complete else 'failed', returncode=code,
                   termination_reason=reason or (None if complete else 'incomplete_worker'), error=error_record,
                   wall_seconds=time.monotonic()-started, peak_tree_rss_bytes=peak,
                   cleanup=cleanup_result, config_sha256=digest(output / 'config.json'),
                   qa=recipe['qa'], backend='darwin_parent_scoped_libproc',
                   limits=dict(window_seconds=window, memory_bytes=plan['sampled_process_tree_memory_bytes'], cpu_threads=2))
    save(output / 'control.json', receipt)
    state['stage_receipts'].append(receipt)
    state.update(status='idle' if complete else 'failed', active_stage=None,
                 heavy_process_wall_seconds_used=prior+receipt['wall_seconds'])
    save(ledger / 'state.json', state)
    return receipt
