"""Local-only studio HTTP API; no participant workflow or browser persistence."""
import base64
import fcntl
import http.client
import http.server
import json
from pathlib import Path
import signal
import socket
import subprocess
import sys
import threading
import time
from types import SimpleNamespace
from urllib.parse import unquote, urlsplit
import uuid

from . import studio_session as engine
from .review import parse_byte_range
from .studio_runtime import (ROOT, digest, manifest_at, permitted, read_json,
                             strict_json, write_new, check_activation)


class Studio:
    def __init__(self, prepared):
        self.prepared = permitted(prepared)
        self.workspace_lock = (self.prepared / 'studio-server.lock').open('a')
        fcntl.flock(self.workspace_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.manifest = manifest_at(self.prepared)
        import psutil
        from .scoped_supervision import identity
        self.owner = identity(psutil.Process())
        self.sessions = {}
        self.lock = threading.RLock()
        self.active = None
        self.stopping = False
        (self.prepared / 'sessions').mkdir(exist_ok=True)
        (self.prepared / 'session-claims').mkdir(exist_ok=True)

    def config(self):
        m = self.manifest
        return dict(app_name='Moment', mode=m['mode'], video=dict(name=m['video_name'], duration=m['duration'], media_url='/media/video'),
                    default_query=m['default_query'], strategies=[dict(id=k, label=v) for k, v in
                       [('recover_if_empty', 'Search again if needed'), ('filter', 'Use existing moments'), ('always_search', 'Always search again')]],
                    limits=dict(max_recovery_calls=1, call_seconds=m['call_seconds']))

    def state(self, session):
        trace = session['trace']
        state = dict(trace['state']) if trace is not None else dict(query=session['query'], duration=self.manifest['duration'],
                      backend='synthetic' if self.manifest['mode'] == 'synthetic' else 'moment_detr', shown=None, selected=None,
                      reply=None, region=None, recovery_attempts=0, retrieval_calls=1, reason='search_requested')
        if state['shown'] is not None:
            start, end = state['shown']
            state['shown'] = dict(start=start, end=end, score=trace['events'][0]['payload']['prediction']['candidates'][0]['score'])
        state.update(id=session['id'], status=session['status'], strategy=session['strategy'],
                     metrics=dict(session['metrics']), video_url='/media/video', trace_url='/api/session/' + session['id'] + '/trace',
                     events=[] if trace is None else [dict(seq=e['seq'], type=e['type']) for e in trace['events']])
        if session['error']:
            state['error'] = session['error']
        return state

    def get(self, identifier):
        if identifier not in self.sessions:
            raise KeyError('Unknown session')
        return self.sessions[identifier]

    def save_trace(self, session, trace):
        engine.replay(trace)
        version = session['versions']
        write_new(session['folder'] / f'trace-{version:03}.json', trace)
        session['versions'] += 1
        session['trace'] = trace
        session['status'] = trace['state']['status']

    def start(self, query, strategy):
        with self.lock:
            if self.stopping or self.active is not None:
                raise RuntimeError('A search is already running')
            if not isinstance(query, str) or not query.strip() or len(query) > 500:
                raise ValueError('Enter a query of at most500characters')
            if strategy not in ['filter', 'recover_if_empty', 'always_search']:
                raise ValueError('Unknown recovery strategy')
            check_activation(self.prepared)
            if len(list((self.prepared / 'session-claims').glob('*.json'))) >= self.manifest['max_sessions']:
                raise RuntimeError('This finite workspace has used its session allowance')
            identifier = uuid.uuid4().hex
            folder = self.prepared / 'sessions' / identifier
            folder.mkdir()
            write_new(self.prepared / 'session-claims' / (identifier + '.json'),
                      dict(id=identifier, query=query.strip(), strategy=strategy, owner=self.owner,
                           manifest_sha256=digest(self.prepared / 'manifest.json')))
            session = dict(id=identifier, folder=folder, query=query.strip(), strategy=strategy, trace=None, versions=0,
                           status='searching', error=None, cancel=threading.Event(), started=time.monotonic(),
                           metrics=dict(wall_seconds=0., peak_rss_bytes=0, completed_workers=0), worker=None)
            self.sessions[identifier] = session
            self.active = identifier
            self.launch(session, 'initial')
            return self.state(session)

    def launch(self, session, operation):
        thread = threading.Thread(target=self.perform, args=(session, operation), daemon=False)
        session['worker'] = thread
        thread.start()

    def perform(self, session, operation):
        phase = session['folder'] / operation
        m = self.manifest
        region = [0., m['duration']] if operation == 'initial' else session['trace']['state']['region']
        request = dict(backend='synthetic' if m['mode'] == 'synthetic' else 'moment_detr', operation=operation,
                       query=session['query'], duration=m['duration'], media_path=m['video_path'],
                       video_sha256=m['video_sha256'], checkpoint_sha256=m['checkpoint_sha256'], region=region,
                       cache_directory=str(self.prepared / 'feature-cache'), fixture_scenario=m['fixture_scenario'], fixture_delay=m['fixture_delay'])
        request_path = session['folder'] / (operation + '-request.json')
        write_new(request_path, request)
        failure = None
        control = None
        result = None
        try:
            with (session['folder'] / (operation + '-controller.log')).open('x') as log:
                process = subprocess.Popen([sys.executable, '-B', str(ROOT / 'scripts/video_studio.py'), 'stage',
                                            '--prepared', str(self.prepared), '--output', str(phase), '--request', str(request_path)],
                                           stdout=log, stderr=log, stdin=subprocess.DEVNULL)
                while process.poll() is None:
                    if session['cancel'].is_set() and phase.exists() and not (phase / 'controller-stop.json').exists():
                        write_new(phase / 'controller-stop.json', dict(reason='user_cancel'))
                    time.sleep(.025)
                if (phase / 'control.json').exists():
                    control = read_json(phase / 'control.json')
                if process.returncode != 0 or control is None or control['status'] != 'complete':
                    raise RuntimeError('The bounded worker did not complete; its local receipt was preserved')
                result = read_json(phase / 'result.json')
        except Exception as error:
            failure = str(error)
        with self.lock:
            if control is not None:
                session['metrics']['wall_seconds'] += control['wall_seconds']
                session['metrics']['peak_rss_bytes'] = max(session['metrics']['peak_rss_bytes'], control['peak_tree_rss_bytes'])
                session['metrics']['completed_workers'] += int(control['status'] == 'complete')
            if session['cancel'].is_set():
                session['status'] = 'cancelled'
                if session['trace'] is not None and session['trace']['state']['status'] in ['awaiting_reply', 'pending_recovery']:
                    self.save_trace(session, engine.cancel(session['trace']))
            elif failure:
                session['error'] = failure
                if operation == 'recovery':
                    self.save_trace(session, engine.fail_recovery(session['trace'], 'bounded_worker_failed'))
                else:
                    session['status'] = 'failed'
            else:
                try:
                    if operation == 'initial':
                        self.save_trace(session, engine.start(result['prediction'], session['strategy'], 1))
                    else:
                        self.save_trace(session, engine.recover(session['trace'], result['prediction']))
                except (ValueError, TypeError, KeyError) as error:
                    session['status'] = 'failed'
                    session['error'] = 'Worker prediction failed its session contract'
                    write_new(session['folder'] / (operation + '-validation-error.json'), dict(type=type(error).__name__, reason=str(error)))
            self.active = None
            self.seal(session)

    def seal(self, session):
        if self.active == session['id']:
            return  # Pending workers still own mutable progress/log/identity files.
        files = [path for path in session['folder'].rglob('*') if path.is_file() and not path.name.startswith('receipt-')]
        write_new(session['folder'] / f"receipt-{session['versions']:03}-{uuid.uuid4().hex[:8]}.json",
                  dict(status=session['status'], artifact_sha256={str(path): digest(path) for path in files}, metrics=session['metrics']))

    def action(self, identifier, action, reply=None):
        with self.lock:
            session = self.get(identifier)
            if action == 'cancel' and session['status'] in ['searching', 'searching_again', 'pending_recovery']:
                session['cancel'].set()
                return self.state(session)
            if session['trace'] is None:
                raise RuntimeError('Wait for the initial search result')
            if action == 'reply':
                if self.active is not None:
                    raise RuntimeError('A search is already running')
                updated = engine.respond(session['trace'], reply)
            elif action == 'cancel':
                updated = engine.cancel(session['trace'])
            elif action == 'finish':
                updated = engine.finish(session['trace'])
            else:
                raise ValueError('Unknown action')
            self.save_trace(session, updated)
            if updated['state']['status'] == 'pending_recovery':
                try:
                    check_activation(self.prepared)
                except ValueError:
                    self.save_trace(session, engine.fail_recovery(updated, 'workspace_budget_or_window_exhausted'))
                else:
                    self.active = identifier
                    session['status'] = 'searching_again'
                    self.launch(session, 'recovery')
            self.seal(session)
            return self.state(session)

    def close(self):
        self.stopping = True
        for session in self.sessions.values():
            session['cancel'].set()
        for session in self.sessions.values():
            if session['worker'] is not None:
                session['worker'].join(timeout=12)
                if session['worker'].is_alive():
                    raise RuntimeError('Studio worker controller did not close')
        write_new(self.prepared / ('server-closure-' + uuid.uuid4().hex + '.json'),
                  dict(status='closed', sessions=len(self.sessions), active_worker_threads=0))
        self.workspace_lock.close()


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *_):
        pass

    def authorized(self):
        hosts = self.headers.get_all('Host', [])
        if len(hosts) != 1 or hosts[0] not in self.server.allowed_hosts:
            raise PermissionError('Local host required')
        origin = self.headers.get('Origin')
        if origin is not None and origin != 'http://' + hosts[0]:
            raise PermissionError('Same-origin request required')
        if self.headers.get('Sec-Fetch-Site') == 'cross-site':
            raise PermissionError('Cross-site request refused')

    def send_bytes(self, status, body, content_type='application/json', headers=None):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; connect-src 'self'; media-src 'self'; style-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.send_header('Connection', 'close')
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def json(self, status, value, headers=None):
        self.send_bytes(status, json.dumps(value, allow_nan=False).encode(), headers=headers)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        try:
            self.authorized()
            path = unquote(urlsplit(self.path).path)
            studio = self.server.studio
            if path == '/api/config':
                return self.json(200, studio.config())
            parts = path.strip('/').split('/')
            if len(parts) in [3, 4] and parts[:2] == ['api', 'session']:
                with studio.lock:
                    session = studio.get(parts[2])
                    if len(parts) == 3:
                        return self.json(200, studio.state(session))
                    if parts[3] == 'trace' and session['trace'] is not None:
                        return self.json(200, session['trace'], headers={'Content-Disposition': f'attachment; filename="moment-{parts[2]}.json"'})
                raise KeyError('Unknown trace')
            if path == '/media/video':
                return self.media()
            assets = {'/': ('index.html', 'text/html; charset=utf-8'), '/app.mjs': ('app.mjs', 'text/javascript'),
                      '/studio.css': ('studio.css', 'text/css'), '/tokens.css': ('tokens.css', 'text/css'), '/base.css': ('base.css', 'text/css')}
            if path in assets:
                name, mime = assets[path]
                file = ROOT / 'web/studio' / name
                if file.is_file():
                    return self.send_bytes(200, file.read_bytes(), mime)
            raise KeyError('Unknown route')
        except PermissionError as error:
            self.json(403, dict(error=str(error)))
        except (KeyError, ValueError):
            self.json(404, dict(error='Resource not found'))
        except (BrokenPipeError, ConnectionResetError):
            pass

    def media(self):
        path = Path(self.server.studio.manifest['video_path'])
        size = path.stat().st_size
        start, end = 0, size - 1
        header = self.headers.get('Range')
        if header:
            try:
                start, end = parse_byte_range(header, size)
            except ValueError:
                return self.send_bytes(416, b'', headers={'Content-Range': f'bytes */{size}'})
        self.send_response(206 if header else 200)
        self.send_header('Content-Type', 'video/mp4')
        self.send_header('Content-Length', str(end - start + 1))
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Connection', 'close')
        if header:
            self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        self.end_headers()
        if self.command == 'HEAD':
            return
        with path.open('rb') as stream:
            stream.seek(start)
            remaining = end - start + 1
            while remaining:
                chunk = stream.read(min(65536, remaining))
                self.wfile.write(chunk)
                remaining -= len(chunk)

    def do_POST(self):
        try:
            self.authorized()
            lengths = self.headers.get_all('Content-Length', [])
            if len(lengths) != 1 or self.headers.get('Transfer-Encoding') is not None:
                raise ValueError('One bounded JSON body required')
            length = int(lengths[0])
            if not 0 <= length <= 16384 or self.headers.get_content_type() != 'application/json':
                raise ValueError('Small application/json body required')
            body = strict_json(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError('JSON object required')
            path = unquote(urlsplit(self.path).path)
            studio = self.server.studio
            if path == '/api/search':
                if set(body) != {'query', 'strategy'}:
                    raise ValueError('Only query and strategy are accepted')
                return self.json(202, studio.start(body['query'], body['strategy']))
            parts = path.strip('/').split('/')
            if len(parts) == 4 and parts[:2] == ['api', 'session'] and parts[3] in ['reply', 'cancel', 'finish']:
                expected = {'reply'} if parts[3] == 'reply' else set()
                if set(body) != expected:
                    raise ValueError('Unexpected action fields')
                return self.json(202, studio.action(parts[2], parts[3], body.get('reply')))
            raise KeyError('Unknown route')
        except PermissionError as error:
            self.json(403, dict(error=str(error)))
        except (ValueError, TypeError) as error:
            self.json(400, dict(error=str(error)))
        except (RuntimeError, FileNotFoundError) as error:
            self.json(409, dict(error=str(error)))
        except KeyError:
            self.json(404, dict(error='Resource not found'))
        except (BrokenPipeError, ConnectionResetError):
            pass


def exchange(studio, frame):
    """Real HTTP framing/handler over an anonymous local socketpair for QA."""
    left, right = socket.socketpair()
    context = SimpleNamespace(studio=studio, allowed_hosts={'127.0.0.1:4018', 'localhost:4018'})
    def handle():
        try:
            Handler(left, ('127.0.0.1', 0), context)
        finally:
            left.close()
    thread = threading.Thread(target=handle)
    thread.start()
    try:
        body = base64.b64decode(frame.get('body_base64', ''), validate=True)
        headers = {'Host': '127.0.0.1:4018', **frame.get('headers', {})}
        headers.setdefault('Content-Length', str(len(body)))
        request = f"{frame['method']} {frame['path']} HTTP/1.1\r\n" + ''.join(f'{key}: {value}\r\n' for key, value in headers.items()) + '\r\n'
        try:
            right.sendall(request.encode() + body)
        except BrokenPipeError:
            pass  # The handler may already have sent a refusal for an oversized body.
        response = http.client.HTTPResponse(right, method=frame['method'])
        response.begin()
        data = response.read()
        return dict(status=response.status, headers=dict(response.getheaders()), body_base64=base64.b64encode(data).decode())
    finally:
        right.close()
        thread.join(timeout=5)


def serve(prepared, port=4018, ready_file=None, transport='tcp'):
    studio = Studio(prepared)
    try:
        if transport == 'stdio':
            def stop_stdio(*_):
                raise KeyboardInterrupt('Studio transport stopped')
            signal.signal(signal.SIGTERM, stop_stdio)
            signal.signal(signal.SIGINT, stop_stdio)
            ready = dict(status='ready', transport='stdio', url='http://127.0.0.1:4018')
            if ready_file:
                write_new(permitted(ready_file), ready)
            print(json.dumps(ready), flush=True)
            try:
                for line in sys.stdin:
                    frame = strict_json(line)
                    print(json.dumps(exchange(studio, frame)), flush=True)
            except KeyboardInterrupt:
                pass
            return
        server = http.server.ThreadingHTTPServer(('127.0.0.1', port), Handler)
        server.studio = studio
        server.allowed_hosts = {f'127.0.0.1:{server.server_port}', f'localhost:{server.server_port}'}
        ready = dict(status='ready', transport='tcp', url=f'http://127.0.0.1:{server.server_port}')
        if ready_file:
            write_new(permitted(ready_file), ready)
        print(json.dumps(ready), flush=True)
        def stop(*_):
            threading.Thread(target=server.shutdown, daemon=True).start()
        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
        try:
            server.serve_forever(poll_interval=.1)
        finally:
            server.server_close()
    finally:
        studio.close()
