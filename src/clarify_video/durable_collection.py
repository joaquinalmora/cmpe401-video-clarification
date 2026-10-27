"""Crash-safe, bounded case collection for new experiments.

The processor receives (row, ledger, persist). It must persist every network
reservation before I/O. An interrupted case is never attempted a second time.
"""
import hashlib
import json
import os
import shutil
import tempfile
import time
from pathlib import Path


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode()).hexdigest()


def _write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.' + path.name + '-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(value, stream, sort_keys=True, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def _read(path):
    return json.loads(Path(path).read_text())


def collect(planned, identity, state_path, result_path, config, process, max_cases=None):
    """Collect unique qids with one durable state file and a final result file.

    `max_cases` is a resumable between-case pause. Byte/time limits terminate the
    run and write unattempted cases. Disk pressure pauses until space is freed.
    """
    planned = list(planned)
    qids = [row['qid'] for row in planned]
    if len(qids) != len(set(qids)) or not qids:
        raise ValueError('Planned cases need unique qids')
    if max_cases is not None and (not isinstance(max_cases, int) or max_cases < 0):
        raise ValueError('max_cases must be nonnegative')
    for key in ('network_payload_cap', 'active_seconds_cap', 'min_free_disk_bytes', 'per_clip_cap'):
        if key not in config or not isinstance(config[key], (int, float)) or config[key] < 0:
            raise ValueError('Invalid collection limit: ' + key)
    state_path, result_path = Path(state_path), Path(result_path)
    if state_path == result_path:
        raise ValueError('State and result paths must differ')
    provenance = dict(identity_sha256=_hash(identity), planned_sha256=_hash(planned),
                      config_sha256=_hash(config))
    if state_path.exists():
        state = _read(state_path)
        if any(state.get(k) != v for k, v in provenance.items()):
            raise ValueError('Collection identity, plan, or limits changed')
    elif result_path.exists():
        raise ValueError('Result exists without recovery state')
    else:
        state = dict(provenance, rows=[], failures=[], budget={'network_bytes': 0, 'active_seconds': 0.0},
                     in_flight=None, status='paused', stop_reason='not_started')
        _write(state_path, state)
    ledger = state['budget']
    if ledger['network_bytes'] < 0 or ledger['active_seconds'] < 0:
        raise ValueError('Invalid saved budget')
    seen = [r['qid'] for r in state['rows'] + state['failures']]
    if len(seen) != len(set(seen)) or not set(seen) <= set(qids):
        raise ValueError('Invalid saved outcomes')
    if state['in_flight'] is not None:
        qid = state['in_flight']
        if qid not in qids or qid in seen:
            raise ValueError('Invalid interrupted case marker')
        row = planned[qids.index(qid)]
        state['failures'].append({'qid': qid, 'vid': row.get('vid'), 'error': 'failed_interrupted'})
        # A crash may hide unreported I/O or CPU time. Exhaust the remaining time.
        ledger['active_seconds'] = config['active_seconds_cap']
        state['in_flight'] = None
        state['status'] = 'collection_stopped'
        state['stop_reason'] = 'interrupted_case'
        _write(state_path, state)
    if result_path.exists():
        result = _read(result_path)
        if any(result.get(k) != v for k, v in provenance.items()) or result != _report(state, planned):
            raise ValueError('Final result differs from durable state')
        return result
    if state['status'] == 'collection_stopped':
        result = _report(state, planned)
        _write(result_path, result)
        return result
    attempted = 0
    while True:
        seen = {r['qid'] for r in state['rows'] + state['failures']}
        remaining = [row for row in planned if row['qid'] not in seen]
        if not remaining:
            state['status'], state['stop_reason'] = 'collection_complete', None
            break
        if ledger['network_bytes'] >= config['network_payload_cap']:
            state['status'], state['stop_reason'] = 'collection_stopped', 'network_payload_cap'
            break
        if ledger['active_seconds'] >= config['active_seconds_cap']:
            state['status'], state['stop_reason'] = 'collection_stopped', 'active_seconds_cap'
            break
        if shutil.disk_usage(config.get('disk_root', state_path.parent)).free < config['min_free_disk_bytes']:
            state['status'], state['stop_reason'] = 'paused', 'low_disk_space'
            break
        if max_cases is not None and attempted >= max_cases:
            state['status'], state['stop_reason'] = 'paused', 'max_cases'
            break
        row = remaining[0]
        state['in_flight'] = row['qid']
        state['status'], state['stop_reason'] = 'running', None
        _write(state_path, state)
        started = time.perf_counter()
        previous_seconds = ledger['active_seconds']
        highwater_network = ledger['network_bytes']
        def persist():
            nonlocal highwater_network
            # Retain the high-water network reservation. This is conservative
            # when the existing reader refunds unused bytes after a short read.
            highwater_network = max(highwater_network, ledger['network_bytes'])
            ledger['network_bytes'] = highwater_network
            ledger['active_seconds'] = max(ledger['active_seconds'], previous_seconds + time.perf_counter() - started)
            _write(state_path, state)
        try:
            completed = process(row, ledger, persist)
            if completed['qid'] != row['qid']:
                raise ValueError('Processor returned a different qid')
        except Exception as exc:
            outcome = {'qid': row['qid'], 'vid': row.get('vid'),
                       'error': str(exc), 'error_type': type(exc).__name__}
            target = state['failures']
        except BaseException:
            # Keep the marker durable. Recovery will charge unknown elapsed time
            # and will not retry this qid.
            raise
        else:
            outcome, target = completed, state['rows']
        ledger['active_seconds'] = max(ledger['active_seconds'], previous_seconds + time.perf_counter() - started)
        target.append(outcome)
        state['in_flight'] = None
        state['status'] = 'paused'
        # Outcome and marker clearing are one atomic replacement.
        _write(state_path, state)
        attempted += 1
    _write(state_path, state)
    report = _report(state, planned)
    if state['status'] != 'paused':
        _write(result_path, report)
    return report


def _report(state, planned):
    seen = {r['qid'] for r in state['rows'] + state['failures']}
    return {key: state[key] for key in ('identity_sha256', 'planned_sha256', 'config_sha256',
                                       'rows', 'failures', 'budget', 'status', 'stop_reason')} | {
        'unattempted': [row for row in planned if row['qid'] not in seen]}
