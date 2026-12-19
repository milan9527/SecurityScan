"""One asynchronous scan per AgentCore Runtime session."""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from models import model_environment

ROOT = Path(os.environ.get('STRIX_JOB_ROOT', '/workspace/job'))
ACTIVE = {'running', 'exporting'}


class ScanJob:
    def __init__(self):
        self.lock = threading.RLock()
        self.state = {'status': 'idle'}
        self.process = None

    def dispatch(self, data):
        action = data.get('action', 'start')
        with self.lock:
            if action in ('status', 'result'):
                return dict(self.state)
            if action == 'cancel':
                if self.state['status'] == 'running':
                    self.state['status'] = 'cancelling'
                    self.terminate()
                return dict(self.state)
            if action != 'start':
                raise ValueError('Unknown action')
            request_id = str(uuid.UUID(data['request_id']))
            if self.state['status'] != 'idle':
                if self.state['request_id'] == request_id:
                    return dict(self.state)
                raise ValueError('This session already has a scan; use a new runtimeSessionId')
            targets = data.get('targets')
            if not isinstance(targets, list) or not 1 <= len(targets) <= 10:
                raise ValueError('targets must contain 1–10 HTTP(S) URLs')
            for target in targets:
                if not isinstance(target, str) or len(target) > 4096:
                    raise ValueError('Invalid target')
                parsed = urlparse(target)
                if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
                    raise ValueError('Only HTTP(S) target URLs without credentials are supported')
            mode = data.get('scan_mode', 'quick')
            if mode not in ('quick', 'standard', 'deep'):
                raise ValueError('Invalid scan_mode')
            timeout = int(data.get('timeout_seconds', 3600))
            if not 60 <= timeout <= 25200:
                raise ValueError('timeout_seconds must be between 60 and 25200')
            instruction = data.get('instruction', '')
            if not isinstance(instruction, str) or len(instruction) > 16000:
                raise ValueError('Invalid instruction')
            if 'provider' in data and 'model_provider' in data and data['provider'] != data['model_provider']:
                raise ValueError('Conflicting model provider parameters')
            provider = data.get('model_provider', data.get('provider', 'gpu'))
            env = model_environment(provider, os.environ)
            ROOT.mkdir(parents=True, exist_ok=True)
            command = [sys.executable, str(Path(__file__).with_name('scan.py')), '-n', '--scan-mode', mode]
            for target in targets:
                command.extend(['--target', target])
            command.extend(['--instruction', 'Tools execute inside an AgentCore microVM. Use unprivileged TCP scans (nmap -sT); Docker and raw sockets are unavailable. ' + instruction])
            with (ROOT / 'scan.log').open('wb') as log:
                self.process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            self.state = {'status': 'running', 'request_id': request_id, 'model_provider': provider, 'provider': provider}
            threading.Thread(target=self.watch, args=(timeout,), daemon=True).start()
            return dict(self.state)

    def terminate(self):
        # UnixLocal PTYs create separate process groups; kill descendants too.
        import psutil
        try:
            parent = psutil.Process(self.process.pid)
            children = parent.children(recursive=True)
            for child in reversed(children):
                try:
                    child.kill()
                except psutil.NoSuchProcess:
                    pass
            parent.kill()
        except psutil.NoSuchProcess:
            pass

    def watch(self, timeout):
        try:
            try:
                code = self.process.wait(timeout=timeout)
                with self.lock:
                    outcome = 'cancelled' if self.state['status'] == 'cancelling' else ('completed' if code in (0, 2) else 'failed')
            except subprocess.TimeoutExpired:
                self.terminate()
                code = self.process.wait()
                outcome = 'timed_out'
            with self.lock:
                self.state.update(status='exporting', exit_code=code)
            artifacts = []
            bucket = os.environ.get('REPORT_BUCKET')
            if bucket:
                import boto3
                s3 = boto3.client('s3')
                for path in sorted((ROOT / 'strix_runs').rglob('*')):
                    if path.is_file() and not path.is_symlink() and '.state' not in path.parts:
                        relative = path.relative_to(ROOT)
                        key = f"strix/{self.state['request_id']}/{relative}"
                        s3.upload_file(str(path), bucket, key)
                        artifacts.append(f's3://{bucket}/{key}')
            with self.lock:
                self.state.update(status=outcome, artifacts=artifacts, persisted=bool(bucket))
        except Exception as error:
            # Keep the control endpoint alive, but make background failures visible.
            with self.lock:
                self.state.update(status='failed', error_type=type(error).__name__)
            import traceback
            traceback.print_exc()


JOB = ScanJob()


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, payload):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != '/ping':
            return self.reply(404, {'error': 'Not found'})
        with JOB.lock:
            busy = JOB.state['status'] in ACTIVE | {'cancelling'}
        self.reply(200, {'status': 'HealthyBusy' if busy else 'Healthy'})

    def do_POST(self):
        if self.path != '/invocations':
            return self.reply(404, {'error': 'Not found'})
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 65536:
                raise ValueError('Invalid request size')
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError('Expected a JSON object')
            self.reply(200, JOB.dispatch(data))
        except (ValueError, KeyError, TypeError) as error:
            self.reply(400, {'error': str(error)})


if __name__ == '__main__':
    ThreadingHTTPServer(('0.0.0.0', 8080), Handler).serve_forever()
