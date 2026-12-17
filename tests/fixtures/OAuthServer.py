# SPDX-License-Identifier: Apache-2.0
import ssl
import sys
import time

from aiohttp import BasicAuth, web


class OAuthServer:
    """Isolated HTTPS substitute for an external token introspection provider."""

    CLIENT_ID = 'test-gateway'
    CLIENT_SECRET = 'test-client-secret'

    def __init__(self, port, publicURL):
        self._issuer = f'https://127.0.0.1:{port}'
        self._publicURL = publicURL

    async def health(self, request):
        return web.Response(text='ready')

    async def introspect(self, request):
        if request.headers.get('Authorization') != BasicAuth(self.CLIENT_ID, self.CLIENT_SECRET).encode():
            raise web.HTTPUnauthorized()

        form = await request.post()
        grant = {'oauth-desktop': ('desktop', 'mcp:invoke'),
                 'oauth-other': ('other', 'mcp:invoke'),
                 'oauth-no-scope': ('desktop', None),
                 'oauth-read-only': ('desktop', 'mcp:read')}.get(form.get('token'))
        if grant is None:
            return web.json_response({'active': False})

        service, scope = grant
        response = {'active': True, 'sub': 'test-user', 'iss': self._issuer,
                    'aud': f'{self._publicURL}/{service}/mcp', 'exp': int(time.time()) + 60}
        if scope is not None:
            response['scope'] = scope

        return web.json_response(response)

    def run(self, port, certificate, key):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(certificate, key)

        app = web.Application()
        app.router.add_get('/health', self.health)
        app.router.add_post('/introspect', self.introspect)

        web.run_app(app, host='127.0.0.1', port=port, ssl_context=context, print=None)


if __name__ == '__main__':
    port = int(sys.argv[1])
    OAuthServer(port, sys.argv[2]).run(port, *sys.argv[3:])
