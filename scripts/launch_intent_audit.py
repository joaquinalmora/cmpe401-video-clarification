"""Launch today's authorized frozen audit from a network-enabled local Terminal.

Uses a fresh directory and activation every time. Never restarts an older run,
fits a model, or opens confirmation. The core executor owns supervision/limits.
"""
import argparse
from datetime import date, datetime, time, timedelta, timezone
import importlib.metadata
import json
import os
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
AUTHORIZED_DAY = date(2026, 10, 23)


def launch(output=None, prepare_only=False):
    from run_intent_audit import digest, load_json, prepare, run, verify_run, write_json
    now = datetime.now(timezone.utc)
    local = now.astimezone(ZoneInfo('America/Vancouver'))
    if not prepare_only and local.date() != AUTHORIZED_DAY:
        raise ValueError('The saved availability is for October23 only; new execution needs current availability')
    for name in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS']:
        os.environ[name] = '2'
    os.environ.update(PYTHONDONTWRITEBYTECODE='1', CUDA_VISIBLE_DEVICES='-1')
    freeze = ROOT / 'outputs/intent-audit-scoped-freeze-20261023'
    supervision = ROOT / 'outputs/scoped-supervision-frozen-20261023/supervision.json'
    accepted = load_json(supervision)
    actual = dict(python=sys.version.split()[0], psutil=importlib.metadata.version('psutil'))
    if actual != accepted['runtime_versions']:
        raise ValueError('Use ../time-series-benchmark/.venv/bin/python with the accepted supervisor runtime')
    output = (output or ROOT / 'outputs' / ('intent-audit-terminal-' + now.strftime('%Y%m%dT%H%M%S%fZ'))).resolve()
    day_end = datetime.combine(local.date()+timedelta(days=1), time.min, tzinfo=local.tzinfo).astimezone(timezone.utc)
    deadline = min(now+timedelta(minutes=45), day_end)
    if not prepare_only and (deadline-now).total_seconds() < 2400:
        raise ValueError('Insufficient time remains in the authorized day for this bounded stage')
    prepare(freeze, output, deadline.isoformat(), 2400, supervision)
    manifest_path = output / 'manifest.json'
    manifest = load_json(manifest_path)
    source = Path(__file__).resolve()
    write_json(output / 'terminal-launch.json', dict(scope=manifest['scope'],
               launcher_path=str(source), launcher_sha256=digest(source),
               manifest_sha256=digest(manifest_path), source_freeze_sha256=digest(freeze / 'freeze.json'),
               seconds_cap=2400, authorized_local_date=str(AUTHORIZED_DAY),
               hard_stop_at=deadline.isoformat(), prepare_only=prepare_only,
               supervisor_runtime=actual))
    with (output / 'launcher-source.py').open('x') as stream:
        stream.write(source.read_text())
    if prepare_only:
        result = dict(status='prepared_only', run_dir=str(output), activation_created=False,
                      activation_consumed=False, model_execution=False)
        write_json(output / 'launcher-ending.json', result)
        print(json.dumps(result, indent=2), flush=True)
        return 0
    activation = output / 'activation.json'
    write_json(activation, dict(authorized=True, scope=manifest['scope'],
               manifest_sha256=digest(manifest_path), authorized_at=datetime.now(timezone.utc).isoformat(),
               expires_at=deadline.isoformat(), seconds_cap=2400, cpu_threads=2,
               sampled_memory_bytes=3000000000,
               launcher_sha256=digest(source), authorized_local_date=str(AUTHORIZED_DAY),
               user_instruction='October23 user authorized this CMPE401 audit with laptop available all day; initial stage remains capped at40minutes. Later Astra-justified work requires a separate frozen stage. This activation is TRAIN/development cheap-control audit only; no fitting or confirmation.'))
    print(json.dumps(dict(status='starting_readiness_checks', run_dir=str(output),
          seconds_cap=2400, setup_QA_debit_seconds=600, report_reserve_seconds=45,
          cpu_threads=2, sampled_memory_bytes=3000000000)), flush=True)
    try:
        ending = run(output, activation)
        if ending['status'] == 'complete':
            verify_run(output)
        result = dict(status=ending['status'], run_dir=str(output),
                      support_gate_status=ending.get('support_gate_status'),
                      counts=ending.get('counts'), charged_seconds=ending['charged_seconds'],
                      failure=ending.get('failure'), automatic_retry=False,
                      fitting_activated=False, confirmation_outcomes_closed=True)
    except Exception as error:
        consumed = (output / 'activation-consumed.json').exists()
        result = dict(status='execution_error' if consumed else 'blocked_before_activation',
                      run_dir=str(output), activation_consumed=consumed,
                      worker_launch_recorded=bool(list(output.glob('*/launch.json'))),
                      error_type=type(error).__name__, reason=str(error), automatic_retry=False,
                      fitting_activated=False, confirmation_outcomes_closed=True)
    write_json(output / 'launcher-ending.json', result)
    print(json.dumps(result, indent=2), flush=True)
    return 0 if result['status'] == 'complete' else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare-only', action='store_true', help='Validate/freeze new metadata without activation, network or models')
    parser.add_argument('--output', type=Path, help='Fresh path under this project outputs; default is a unique timestamp')
    args = parser.parse_args()
    try:
        return launch(args.output, args.prepare_only)
    except (ValueError, importlib.metadata.PackageNotFoundError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    raise SystemExit(main())
