# SPDX-License-Identifier: Apache-2.0
"""A live HTTP MCP fixture with JSON and streaming responses."""
import asyncio
import json
import sys
from pathlib import Path

from aiohttp import web


class MCPServer:
    def __init__(self, name, credentialPath=None):
        self._name = name
        self._streamRelease = asyncio.Event()
        self._token = Path(credentialPath).read_text(encoding='utf-8').strip() if credentialPath else None

    async def health(self, request):
        return web.Response(text='ready')

    async def release(self, request):
        self._streamRelease.set()
        return web.Response(status=204)

    async def handle(self, request):
        expected = f'Bearer {self._token}' if self._token else None
        if request.headers.get('Authorization') != expected:
            raise web.HTTPUnauthorized()

        if request.method == 'GET':
            response = web.StreamResponse(headers={'Content-Type': 'text/event-stream'})
            await response.prepare(request)
            await response.write(b'data: first\n\n')
            await asyncio.wait_for(self._streamRelease.wait(), timeout=8)
            await response.write(b'data: second\n\n')
            await response.write_eof()
            return response

        if request.method == 'DELETE':
            return web.Response(status=204)

        payload = await request.json()
        method = payload['method']
        if method == 'initialize':
            result = {'protocolVersion': payload['params']['protocolVersion'], 'capabilities': {'tools': {}},
                      'serverInfo': {'name': self._name, 'version': '1.0'}}
        elif method == 'tools/list':
            result = {'tools': [{'name': 'identify', 'description': 'Identify this server',
                                 'inputSchema': {'type': 'object'}}]}
        elif method == 'tools/call':
            result = {'content': [{'type': 'text', 'text': self._name}]}
        else:
            return web.Response(status=202)

        return web.json_response({'jsonrpc': '2.0', 'id': payload['id'], 'result': result},
                                 headers={'Mcp-Session-Id': 'fixture-session'})

    def run(self, port):
        app = web.Application()
        app.router.add_get('/health', self.health)
        app.router.add_post('/release', self.release)
        app.router.add_route('*', '/mcp/', self.handle)
        web.run_app(app, host='127.0.0.1', port=port, print=None)


if __name__ == '__main__':
    MCPServer(*sys.argv[2:]).run(int(sys.argv[1]))
