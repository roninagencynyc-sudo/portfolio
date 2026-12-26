import json
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from .storage import safe_id
from .input_gate import redact

DEFAULT_CLIENT = 'default'


def _count(value):
    """Treat non-numeric or boolean metric values as zero so one bad record cannot crash the team view."""
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


LOOPBACK_HOSTS = frozenset({'127.0.0.1', 'localhost', '[::1]'})


@dataclass
class Response:
    status: int
    body: dict


class DashboardService:
    """In-memory synthetic demo records, partitioned by client."""

    def __init__(self, data_dir, department='[COMPANY DEPARTMENT]'):
        self.path = Path(data_dir)
        self.path.mkdir(parents=True, exist_ok=True)
        self.department = department
        self._employees = {}

    def seed_employee(self, learner_id, team, metrics, transcript=None, transcript_opt_in=False, client_id=DEFAULT_CLIENT):
        safe_id(learner_id)
        safe_id(team)
        safe_id(client_id)
        self._employees[(client_id, learner_id)] = {'team': team, 'metrics': redact(metrics), 'transcript': redact(transcript), 'transcript_opt_in': transcript_opt_in is True}

    def employees(self, client_id):
        return {learner: record for (client, learner), record in self._employees.items() if client == client_id}

    def _audit_path(self, client_id, create):
        try:
            client = safe_id(client_id) if client_id is not None else DEFAULT_CLIENT
        except ValueError:
            client = 'invalid-client'
        folder = self.path / client
        if self.path.is_symlink() or folder.is_symlink():
            raise ValueError('Symlinks forbidden')
        if create:
            folder.mkdir(parents=True, exist_ok=True)
        path = folder / 'dashboard-audit.jsonl'
        if path.is_symlink():
            raise ValueError('Symlinks forbidden')
        return path

    def audit_log(self, client_id=None):
        """Audit events for one client, or for every client when client_id is None."""
        if client_id is not None:
            path = self._audit_path(client_id, create=False)
            paths = [path] if path.exists() else []
        else:
            paths = sorted(self.path.glob('*/dashboard-audit.jsonl'))
            legacy = self.path / 'dashboard-audit.jsonl'
            if legacy.exists() and not legacy.is_symlink():
                paths.append(legacy)
        events = []
        for path in paths:
            if path.is_symlink():
                continue
            events.extend(json.loads(x) for x in path.read_text().splitlines())
        return events

    def audit(self, event):
        client_id = event.get('client_id') if isinstance(event, dict) else None
        with self._audit_path(client_id, create=True).open('a') as f:
            f.write(json.dumps(redact(event)) + '\n')

    def employee_view(self, learner_id, client_id=DEFAULT_CLIENT):
        user = self.employees(client_id)[learner_id]
        # Seeded metrics go first so they can never overwrite the fixed identity and notice fields.
        result = {**user['metrics'], 'employee_id': learner_id, 'team': user['team'], 'client_id': client_id, 'department': self.department, 'notice': 'Progress is for learning, not HR scoring.'}
        if user['transcript_opt_in']:
            result['transcript'] = user['transcript']
        return result


class DashboardHTTPHandler:
    def __init__(self, service):
        self.service = service

    def handle(self, method, path, role=None, actor_id=None, team=None, client_id=DEFAULT_CLIENT):
        status = 200
        body = {}
        parts = urlsplit(path).path.strip('/').split('/')
        try:
            safe_id(client_id)
        except ValueError:
            client_id = None
        users = self.service.employees(client_id) if client_id else {}
        if not role or not actor_id:
            status = 401
            body = {'error': 'Authentication required'}
        elif role not in ('employee', 'manager', 'admin'):
            status = 403
            body = {'error': 'Forbidden'}
        elif method != 'GET':
            status = 405
            body = {'error': 'Read-only'}
        elif len(parts) != 2 or parts[0] not in ('employees', 'teams'):
            status = 404
            body = {'error': 'Not found'}
        elif parts[0] == 'employees':
            target = parts[1]
            user = users.get(target)
            if not user:
                status = 404
                body = {'error': 'Not found'}
            elif role == 'employee' and actor_id != target or role == 'manager' and (not team or user['team'] != team):
                status = 403
                body = {'error': 'Forbidden'}
            else:
                body = self.service.employee_view(target, client_id)
        else:
            target = parts[1]
            if role == 'employee' or role == 'manager' and (not team or team != target):
                status = 403
                body = {'error': 'Forbidden'}
            else:
                members = [v for v in users.values() if v['team'] == target]
                body = {'team': target, 'client_id': client_id, 'department': self.service.department, 'employee_count': len(members), 'lessons_completed': sum(_count(v['metrics'].get('lessons_completed', 0)) for v in members), 'notice': 'Progress is for learning, not HR scoring.'}
        self.service.audit({'event': 'dashboard_view', 'method': method, 'path': path, 'role': role, 'actor_id': actor_id, 'client_id': client_id, 'status': status})
        return Response(status, body)


# HTTP demo uses an identity fixed by the server, never request headers or query parameters.
# It is intentionally loopback-only and must not be used as production authentication.
class LocalDashboardHandler(BaseHTTPRequestHandler):
    service = None

    @staticmethod
    def host_allowed(host_header):
        """Reject requests whose Host header is not loopback (basic DNS-rebinding defense)."""
        if not isinstance(host_header, str) or not host_header:
            return False
        host = host_header.strip().lower()
        if host.startswith('['):
            host = host.split(']')[0] + ']'
        elif ':' in host:
            host = host.rsplit(':', 1)[0]
        return host in LOOPBACK_HOSTS

    def _host_ok(self):
        if self.host_allowed(self.headers.get('Host')):
            return True
        body = json.dumps({'error': 'Forbidden host'}).encode()
        self.send_response(403)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        return False

    def do_GET(self):
        if not self._host_ok():
            return
        if urlsplit(self.path).path == '/':
            self.service.audit({'event': 'dashboard_view', 'path': '/', 'role': 'admin', 'actor_id': 'synthetic-demo', 'status': 200})
            content = b'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Employee Tutor Demo</title><style>body{font:16px system-ui;background:#f3f6fa;color:#17233a;margin:0}main{max-width:850px;margin:4rem auto;padding:2rem;background:white;border-radius:16px}h1{margin-bottom:.2em}button{background:#2356a0;color:white;border:0;border-radius:6px;padding:.7rem;cursor:pointer}pre{white-space:pre-wrap;background:#eef3fa;padding:1rem;border-radius:8px}</style><main><h1>Employee Tutor</h1><p>Synthetic local demo &middot; offline, no AI model &middot; [COMPANY DEPARTMENT]</p><p>Learning progress is not for HR scoring.</p><button id="load">View demo team</button><pre id="result">Select the button to view progress.</pre></main><script>document.querySelector('#load').onclick=async()=>{let r=await fetch('/teams/demo');document.querySelector('#result').textContent=JSON.stringify(await r.json(),null,2)}</script></html>'''
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return
        self._reply(DashboardHTTPHandler(self.service).handle('GET', self.path, role='admin', actor_id='synthetic-demo'))

    def _reply(self, response):
        data = json.dumps(response.body).encode()
        self.send_response(response.status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _reject(self):
        if not self._host_ok():
            return
        self._reply(DashboardHTTPHandler(self.service).handle(self.command, self.path, role='admin', actor_id='synthetic-demo'))

    do_POST = do_PUT = do_DELETE = do_PATCH = _reject

    def log_message(self, format, *args):
        pass


def serve(service, port=8080):
    class Handler(LocalDashboardHandler):
        pass
    Handler.service = service
    ThreadingHTTPServer(('127.0.0.1', port), Handler).serve_forever()
