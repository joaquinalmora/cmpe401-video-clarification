"""Generated-media process checks for cancellation, parent death and durable quota.

All scenarios use the labelled synthetic backend. No model assets or participant
data enter this test. A failed verification after intentional QA corruption is
expected evidence, never a license to modify a completed scientific run.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / 'scripts/video_studio.py'


def command(output, *args, success=True):
    result = subprocess.run([sys.executable, '-B', str(CLI), *map(str, args)], capture_output=True, text=True, timeout=30)
    with output.open('x') as log:
        log.write(result.stdout + result.stderr)
    assert (result.returncode == 0) == success, result.stdout + result.stderr
    return json.loads(result.stdout) if success else result


class Client:
    def __init__(self, prepared, log):
        self.log = log.open('x')
        self.process = subprocess.Popen([sys.executable, '-B', str(CLI), 'serve', '--prepared', str(prepared), '--transport', 'stdio'],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.log, text=True,
                                        env=os.environ | dict(PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2'))
        assert json.loads(self.process.stdout.readline())['transport'] == 'stdio'

    def request(self, path, body=None):
        frame = dict(method='GET' if body is None else 'POST', path=path, headers={'Content-Type': 'application/json'},
                     body_base64='' if body is None else base64.b64encode(json.dumps(body).encode()).decode())
        self.process.stdin.write(json.dumps(frame) + '\n'); self.process.stdin.flush()
        raw = self.process.stdout.readline()
        assert raw, 'Studio transport ended unexpectedly'
        response = json.loads(raw)
        return response['status'], json.loads(base64.b64decode(response['body_base64']))

    def settled(self, identifier):
        until = time.monotonic() + 15
        while True:
            _, state = self.request('/api/session/' + identifier)
            if state['status'] not in ['searching', 'searching_again', 'pending_recovery']:
                return state
            assert time.monotonic() < until, state
            time.sleep(.05)

    def close(self):
        if self.process.poll() is None:
            self.process.stdin.close()
            self.process.wait(timeout=15)
        self.log.close()


def wait_file(path):
    until = time.monotonic() + 15
    while not path.exists():
        assert time.monotonic() < until, str(path)
        time.sleep(.05)


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    checks = []
    cancelled = output / 'cancelled'
    command(output/'prepare-cancel.log', 'prepare', '--output', cancelled, '--mode', 'synthetic', '--fixture-scenario', 'slow', '--fixture-delay', '3')
    client = Client(cancelled, output/'cancel-server.log')
    try:
        _, state = client.request('/api/search', dict(query='Scripted cancellation', strategy='recover_if_empty'))
        folder = cancelled/'sessions'/state['id']/'initial'
        wait_file(folder/'launch.json')
        client.request('/api/session/'+state['id']+'/cancel', {})
        final = client.settled(state['id'])
        assert final['status'] == 'cancelled' and final['selected'] is None
        assert final['retrieval_calls'] == 1 and final['metrics']['completed_workers'] == 0
    finally:
        client.close()
    closure = command(output/'cancel-verify.log', 'verify', '--prepared', cancelled)
    assert closure['controls'] == 1 and closure['owned_processes_ended'] >= 2
    control = json.loads((folder/'control.json').read_text())
    assert control['termination_reason'] == 'user_cancel' and control['cleanup']['clean'] and not control['cleanup']['forced']
    checks.append('cancellation closes the owned worker and accounts its issued request')

    orphan = output / 'parent-ended'
    command(output/'prepare-parent.log', 'prepare', '--output', orphan, '--mode', 'synthetic', '--fixture-scenario', 'slow', '--fixture-delay', '3')
    client = Client(orphan, output/'parent-server.log')
    _, state = client.request('/api/search', dict(query='Scripted parent death', strategy='recover_if_empty'))
    folder = orphan/'sessions'/state['id']/'initial'
    wait_file(folder/'launch.json')
    client.process.kill(); client.process.wait(timeout=5); client.close()
    wait_file(folder/'control.json')
    # The control is written before the controller returns; wait for ledger idle.
    until = time.monotonic()+10
    while json.loads((orphan/'ledger/state.json').read_text())['active_stage'] is not None:
        assert time.monotonic()<until
        time.sleep(.05)
    time.sleep(.15)
    closure = command(output/'parent-verify.log', 'verify', '--prepared', orphan)
    control = json.loads((folder/'control.json').read_text())
    assert control['termination_reason'] == 'studio_parent_ended' and control['cleanup']['clean'] and not control['cleanup']['forced']
    assert closure['controls']==1 and closure['owned_processes_ended']>=2
    checks.append('abrupt studio parent death stops descendants without orphaning the model stage')

    quota = output / 'quota'
    command(output/'prepare-quota.log', 'prepare', '--output', quota, '--mode', 'synthetic')
    client = Client(quota, output/'quota-server.log')
    try:
        for number in range(20):
            status, state = client.request('/api/search', dict(query=f'Quota fixture{number}', strategy='filter'))
            assert status == 202
            final = client.settled(state['id']); assert final['status']=='awaiting_reply'
            status, final = client.request('/api/session/'+state['id']+'/finish', {})
            assert status == 202 and final['status']=='complete'
        assert client.request('/api/search', dict(query='Over quota', strategy='filter'))[0] == 409
    finally:
        client.close()
    client = Client(quota, output/'quota-restarted-server.log')
    try:
        assert client.request('/api/search', dict(query='Restart cannot reset quota', strategy='filter'))[0] == 409
    finally:
        client.close()
    closure = command(output/'quota-verify.log', 'verify', '--prepared', quota)
    assert closure['controls'] == 20 and len(list((quota/'session-claims').glob('*.json'))) == 20
    checks.append('twenty synthetic sessions consume persistent quota across server restart')
    result = next((quota/'sessions').glob('*/initial/result.json'))
    with result.open('a') as stream:
        stream.write(' ')
    command(output/'tampered-result-verify.log', 'verify', '--prepared', quota, success=False)
    checks.append('a byte change to completed worker evidence refuses verification')
    receipt = dict(status='passed', checks=checks, synthetic_only=True, real_model_calls=0,
                   transport='actual HTTP handler over socketpair/stdio, not TCP/browser', participant_storage_access=False)
    with (output/'receipt.json').open('x') as out:
        json.dump(receipt,out,indent=2)
    return receipt


if __name__ == '__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    print(json.dumps(run(parser.parse_args().output.resolve()),indent=2))
