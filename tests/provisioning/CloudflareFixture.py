# SPDX-License-Identifier: Apache-2.0
import json
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit


class CloudflareFixture:
    API_TOKEN = 'isolated-test-api-secret'
    CONNECTOR_TOKEN = 'isolated-connector-secret'
    ZONE = 'example.com'
    ACCOUNT = 'test-account'
    ZONE_ID = 'test-zone'

    def __init__(self):
        self.tunnels = {}
        self.records = []
        self.writes = []
        self.failDNSOnce = False
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), self._handler())
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    @property
    def url(self):
        return f'http://127.0.0.1:{self.server.server_port}'

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def _handler(self):
        fixture = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                return

            def _dispatch(self):
                if self.headers.get('Authorization') != f'Bearer {fixture.API_TOKEN}':
                    self._send(403, None)
                    return

                parsed = urlsplit(self.path)
                length = int(self.headers.get('Content-Length', 0))
                data = json.loads(self.rfile.read(length)) if length else None
                status, result = fixture.dispatch(self.command, parsed.path, parse_qs(parsed.query), data)
                self._send(status, result)

            def _send(self, status, result):
                payload = json.dumps({'success': status < 400, 'result': result,
                                      'result_info': {'total_pages': 1}}).encode()
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            do_GET = _dispatch
            do_POST = _dispatch
            do_PUT = _dispatch

        return Handler

    def dispatch(self, method, path, query, data):
        if method != 'GET':
            self.writes.append((method, path))

        if path == '/zones' and method == 'GET':
            return 200, [{'id': self.ZONE_ID, 'name': self.ZONE, 'status': 'active',
                          'account': {'id': self.ACCOUNT}}]

        tunnelPath = f'/accounts/{self.ACCOUNT}/cfd_tunnel'
        if path == tunnelPath:
            if method == 'GET':
                return 200, [tunnel for tunnel in self.tunnels.values()
                             if tunnel['name'] == query['name'][0]]

            tunnelID = str(uuid.uuid4())
            tunnel = {'id': tunnelID, 'name': data['name'], 'config_src': data['config_src'],
                      'deleted_at': None, 'config': {}}
            self.tunnels[tunnelID] = tunnel
            return 200, tunnel

        dnsPath = f'/zones/{self.ZONE_ID}/dns_records'
        if path == dnsPath:
            if method == 'GET':
                return 200, [record for record in self.records if record['name'] == query['name'][0]]

            if self.failDNSOnce:
                self.failDNSOnce = False
                return 503, None

            self.records.append(data)
            return 200, data

        if path.startswith(tunnelPath + '/'):
            tunnelID, action = path[len(tunnelPath) + 1:].split('/')
            tunnel = self.tunnels[tunnelID]
            if action == 'configurations':
                if method == 'PUT':
                    tunnel['config'] = data['config']

                return 200, {'config': tunnel['config']}
            if action == 'token' and method == 'GET':
                return 200, self.CONNECTOR_TOKEN

        return 404, None
