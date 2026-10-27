"""Process proof of search -> reply -> recovery -> replay over the local API.

Failures considered: leaked labels, incompatible recovery, unowned workers,
mutable traces, concurrent searches, malformed API inputs and browser storage.
Only generated media and scripted fixture predictions are used.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / 'scripts/video_studio.py'


def run(output, transport='stdio'):
    output.mkdir(parents=True, exist_ok=False)
    prepared = output / 'prepared'
    env = os.environ | dict(PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2')
    command = [sys.executable, '-B', str(CLI), 'prepare', '--output', str(prepared), '--mode', 'synthetic']
    result = subprocess.run(command, capture_output=True, text=True, env=env, timeout=30)
    (output / 'prepare.log').write_text(result.stdout + result.stderr)
    assert result.returncode == 0, result.stderr
    ready = output / 'ready.json'
    checks = []
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with (output / 'server.log').open('x') as log:
        process = subprocess.Popen([sys.executable, '-B', str(CLI), 'serve', '--prepared', str(prepared),
                                    '--port', '0', '--ready-file', str(ready), '--transport', transport],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True, env=env)
        try:
            deadline = time.monotonic() + 15
            while not ready.exists():
                assert process.poll() is None, (output / 'server.log').read_text()
                assert time.monotonic() < deadline, 'Server did not become ready'
                time.sleep(.05)
            origin = json.loads(ready.read_text())['url']
            greeting = json.loads(process.stdout.readline())
            assert greeting['transport'] == transport

            def raw_request(path, raw=None, headers=None, method=None):
                request_headers = {'Content-Type': 'application/json', **(headers or {})}
                if transport == 'stdio':
                    frame = dict(method=method or ('GET' if raw is None else 'POST'), path=path, headers=request_headers,
                                 body_base64='' if raw is None else base64.b64encode(raw).decode())
                    process.stdin.write(json.dumps(frame) + '\n');process.stdin.flush()
                    response = json.loads(process.stdout.readline())
                    return response['status'], response['headers'], base64.b64decode(response['body_base64'])
                req = urllib.request.Request(origin + path, data=raw, headers=request_headers, method=method)
                try:
                    response = opener.open(req, timeout=10)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    return response.status, dict(response.headers), response.read()

            def request(path, body=None, headers=None):
                status, _, raw = raw_request(path, None if body is None else json.dumps(body).encode(), headers)
                return status, json.loads(raw)

            def settled(session_id):
                until = time.monotonic() + 25
                while True:
                    _, state = request('/api/session/' + session_id)
                    if state['status'] not in ['searching', 'searching_again', 'pending_recovery']:
                        return state
                    assert time.monotonic() < until, state
                    time.sleep(.05)

            _, config = request('/api/config')
            assert config['mode'] == 'synthetic' and config['video']['duration'] == 12
            status, initial = request('/api/search', dict(query='Find the second flash', strategy='recover_if_empty'))
            assert status == 202
            initial = settled(initial['id'])
            assert initial['status'] == 'awaiting_reply' and initial['shown']['start'] == 4
            _, pending = request('/api/session/' + initial['id'] + '/reply', dict(reply='later'))
            final = settled(initial['id'])
            assert final['status'] == 'complete' and final['selected']['start'] == 8 and final['selected']['end'] == 10, final
            assert final['recovery_attempts'] == 1 and final['retrieval_calls'] == 2
            assert final['metrics']['completed_workers'] == 2 and final['metrics']['peak_rss_bytes'] > 0
            _, trace = request('/api/session/' + initial['id'] + '/trace')
            trace_path = output / 'downloaded-trace.json'
            trace_path.write_text(json.dumps(trace))
            verify = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/video_studio_session.py'), 'replay',
                                     '--input', str(trace_path), '--output', str(output / 'replay.json')], capture_output=True, text=True, env=env, timeout=15)
            (output / 'replay.log').write_text(verify.stdout + verify.stderr)
            assert verify.returncode == 0, verify.stderr
            replay = json.loads((output / 'replay.json').read_text())
            assert replay['status'] == 'verified' and replay['state']['selected'] == final['selected']
            checks.append('generated video search, one reply, bounded recovery and deterministic downloaded-trace replay')
            denied, _ = request('/api/config', headers={'Host': 'untrusted.invalid'})
            assert denied == 403
            checks.append('untrusted Host cannot address local studio')
            second = subprocess.run([sys.executable, '-B', str(CLI), 'serve', '--prepared', str(prepared), '--transport', 'stdio'],
                                    stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env, timeout=15)
            (output / 'concurrent-server.log').write_text(second.stdout + second.stderr)
            assert second.returncode != 0, 'Two servers accepted one workspace'
            checks.append('one workspace cannot have concurrent studio servers')
            folder = prepared / 'sessions' / initial['id']
            bypass = subprocess.run([sys.executable, '-B', str(CLI), 'stage', '--prepared', str(prepared),
                                     '--output', str(folder / 'manual-initial'), '--request', str(folder / 'initial-request.json')],
                                    capture_output=True, text=True, env=env, timeout=15)
            (output / 'stage-bypass.log').write_text(bypass.stdout + bypass.stderr)
            assert bypass.returncode != 0 and not (folder / 'manual-initial/result.json').exists()
            checks.append('internal stage entrypoint cannot bypass canonical session/call ownership')
            assert request('/api/config', headers={'Origin': 'https://untrusted.invalid'})[0] == 403
            assert request('/api/config', headers={'Sec-Fetch-Site': 'cross-site'})[0] == 403
            assert request('/%2e%2e/HANDOFF.md')[0] == 404
            assert request('/api/session/not-a-session')[0] == 404
            for body in [dict(query='x', strategy='filter', target=[0,2]), dict(query='', strategy='filter'),
                         dict(query=True, strategy='filter'), dict(query='x', strategy='unknown')]:
                assert request('/api/search', body)[0] == 400
            assert raw_request('/api/search', b'{"query":"x","query":"y","strategy":"filter"}')[0] == 400
            assert raw_request('/api/search', b'x' * 16385)[0] == 400
            assert raw_request('/api/search', b'{}', {'Content-Type': 'text/plain'})[0] == 400
            checks.append('same-origin exact bounded JSON API refuses traversal, duplicate fields and privileged injection')
            code, headers, data = raw_request('/media/video', headers={'Range': 'bytes=0-31'})
            assert code == 206 and data == (prepared/'assets/video.mp4').read_bytes()[:32] and headers['Content-Range'].startswith('bytes 0-31/')
            assert raw_request('/media/video', headers={'Range': 'bytes=999999999-1000000000'})[0] == 416
            code, headers, data = raw_request('/media/video', method='HEAD')
            assert code == 200 and data == b'' and int(headers['Content-Length']) == (prepared/'assets/video.mp4').stat().st_size
            assert raw_request('/')[0] == 200 and raw_request('/app.mjs')[0] == 200
            checks.append('configured video supports exact byte ranges/HEAD and assets expose only allowed files')
            receipt = dict(status='passed', checks=checks, synthetic_only=True, real_model_calls=0, participant_storage_access=False, transport=transport,
                           command=command, final_state=final)
            (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
        finally:
            if transport == 'stdio':
                process.stdin.close()
            else:
                process.send_signal(signal.SIGTERM)
            process.wait(timeout=15)
    verified = subprocess.run([sys.executable, '-B', str(CLI), 'verify', '--prepared', str(prepared)], capture_output=True, text=True, env=env, timeout=15)
    (output/'verification.log').write_text(verified.stdout+verified.stderr)
    assert verified.returncode == 0, verified.stderr
    closure = json.loads(verified.stdout)
    assert closure['controls'] == 2 and closure['sealed_receipts'] == 2 and closure['owned_processes_ended'] >= 4
    checks.append('sealed worker artifacts, replay versions, immutable ledger and ended identities verify')
    receipt['verification'] = closure
    receipt['checks'] = checks
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--transport', choices=['stdio', 'tcp'], default='stdio')
    args = parser.parse_args()
    print(json.dumps(run(args.output.resolve(), args.transport), indent=2))
