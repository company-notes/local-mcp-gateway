# SPDX-License-Identifier: Apache-2.0
import asyncio
import hashlib
import hmac
import json
import os
import secrets
import subprocess
import time
import webbrowser
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener

from aiohttp import web

from .Logging import Logging
from .Management import Management
from .ManagementPage import ManagementPage
from .ManagementTranslations import ManagementTranslations
from .Settings import SecretFile
from .TunnelProviders import TunnelProviders


class ManagementServer:
    """A separate, authenticated loopback-only administration plane."""

    DEFAULT_PORT = 9001

    def __init__(self, directory, port, providerDirectory=None):
        if not 1 <= port <= 65535:
            raise ValueError('Invalid management port')

        self._management = Management(directory)
        self._providers = TunnelProviders(directory, providerDirectory)
        self._configurationLock = asyncio.Lock()

        self._keyPath = directory.path / 'management.key'
        self._origin = f'http://127.0.0.1:{port}'
        self._port = port
        self._logger = Logging.getLogger(__name__)
        self._shutdown = None
        self._key = None

    def _loadKey(self):
        if not self._keyPath.exists():
            try:
                with os.fdopen(os.open(self._keyPath, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as output:
                    output.write(secrets.token_urlsafe(32))
            except FileExistsError as error:
                self._logger.debug('Management key was initialized concurrently: %s', type(error).__name__)

        return SecretFile.read(self._keyPath)

    def _sign(self, nonce):
        return hmac.new(self._key.encode(), nonce.encode(), hashlib.sha256).hexdigest()

    def _request(self, path, method='GET', authenticated=False):
        headers = {'Authorization': f'Bearer {self._key}'} if authenticated else {}
        request = Request(self._origin + path, headers=headers, method=method)
        with build_opener(ProxyHandler({})).open(request, timeout=2) as response:
            return json.load(response)

    def _isExisting(self):
        nonce = secrets.token_hex(32)
        try:
            result = self._request(f'/identity?nonce={nonce}')
        except (URLError, TimeoutError, ValueError) as error:
            self._logger.debug('Management endpoint unavailable: %s', type(error).__name__)
            return False

        proof = result.get('proof') if isinstance(result, dict) else None
        if not isinstance(proof, str) or not secrets.compare_digest(proof, self._sign(nonce)):
            raise RuntimeError('Management port is occupied by another application')

        return True

    def _openBrowser(self):
        if not webbrowser.open(f'{self._origin}/#{self._key}'):
            self._logger.warning('Unable to open the browser; visit %s', self._origin)

    @web.middleware
    async def _guard(self, request, handler):
        if request.headers.getall('Host', []) != [f'127.0.0.1:{self._port}']:
            raise web.HTTPForbidden(text='Invalid management host')

        origins = request.headers.getall('Origin', [])
        if origins and origins != [self._origin]:
            raise web.HTTPForbidden(text='Invalid management origin')

        if request.headers.get('Sec-Fetch-Site') == 'cross-site':
            raise web.HTTPForbidden(text='Cross-site access is prohibited')

        if request.path.startswith('/api/'):
            credentials = request.headers.getall('Authorization', [])
            if len(credentials) != 1 or not secrets.compare_digest(credentials[0], f'Bearer {self._key}'):
                raise web.HTTPUnauthorized(text='Management key required')

        try:
            response = await handler(request)
        except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as error:
            self._logger.warning('Management operation failed: %s', type(error).__name__)
            response = web.json_response({'error': str(error) if isinstance(error, ValueError)
                                          else 'Operation failed; see management.log'}, status=400)

        response.headers.update({'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
                                 'Referrer-Policy': 'no-referrer', 'X-Frame-Options': 'DENY',
                                 'Content-Security-Policy': "default-src 'none'; script-src 'self'; style-src 'self'; "
                                                            "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
                                                            "form-action 'none'"})
        return response

    async def _identity(self, request):
        nonce = request.query.get('nonce', '')
        if len(nonce) != 64 or any(character not in '0123456789abcdef' for character in nonce):
            raise web.HTTPBadRequest()

        return web.json_response({'proof': self._sign(nonce)})

    async def _state(self, request):
        return web.json_response(await asyncio.to_thread(self._management.describe))

    def _validatePort(self, port):
        if type(port) is not int or not 1 <= port <= 65535 or port == self._port:
            raise ValueError('Select a valid gateway port different from the management port')

    def _oauthOptions(self, data):
        return {key: data.get(key) or None for key in ('oauthIssuer', 'oauthIntrospectionURL',
                                                      'oauthClientID', 'oauthSecretFile')}

    async def _configuration(self, request):
        data = await request.json()
        port = data.get('port', 9000)

        self._validatePort(port)

        async with self._configurationLock:
            self._management.configure(data.get('publicURL', ''), port, **self._oauthOptions(data))

        return web.json_response(await asyncio.to_thread(self._management.describe))

    async def _tunnelProviders(self, request):
        return web.json_response(self._providers.descriptions)

    async def _tunnelDeployment(self, request):
        data = await request.json()
        port = data.get('port', 9000)
        self._validatePort(port)

        async with self._configurationLock:
            expected = None
            if self._management.configured:
                settings = self._management.settings
                if settings.port != port:
                    raise ValueError('Keep the configured gateway port when reconnecting a provider')

                expected = settings.publicURL
            else:
                self._management.createSettings('https://validation.invalid', port, **self._oauthOptions(data))
                if await asyncio.to_thread(self._management.isPortListening, port):
                    raise ValueError('The gateway data port is occupied; select an unused port before publishing it')

            result = await asyncio.to_thread(self._providers.provision, request.match_info['providerID'],
                                             data.get('fields', {}), port, expected)

            if not self._management.configured:
                self._management.configure(result['publicURL'], result['gatewayPort'], **self._oauthOptions(data))

        return web.json_response(result)

    async def _register(self, request):
        data = await request.json()
        result = self._management.register(data.get('name', ''), data.get('endpoint', ''),
                                           data.get('oauth', False), data.get('upstreamSecretFile') or None,
                                           data.get('displayName'), data.get('stdio'))
        return web.json_response(result, status=201)

    async def _stdioSettings(self, request):
        return web.json_response(self._management.registry.editorData(request.match_info['name']))

    async def _update(self, request):
        data = await request.json()
        name = request.match_info['name']
        if 'enabled' in data:
            self._management.registry.setEnabled(name, data['enabled'])
        else:
            self._management.update(name, data.get('endpoint', ''), data.get('upstreamSecretFile') or None,
                                    data.get('displayName'), data.get('stdio'))

        return web.json_response(self._management.describe())

    async def _unregister(self, request):
        self._management.registry.unregister(request.match_info['name'])
        return web.json_response(self._management.describe())

    async def _publishRoute(self, request):
        data = await request.json()
        self._management.publishRoute(request.match_info['name'], data.get('path', ''),
                                      data.get('upstreamPath') or None, data.get('requestsPerMinute'))
        return web.json_response(self._management.describe())

    async def _unpublishRoute(self, request):
        self._management.unpublishRoute(request.match_info['name'], request.query.get('path', ''))
        return web.json_response(self._management.describe())

    async def _issueToken(self, request):
        data = await request.json()
        token = self._management.registry.issueToken(request.match_info['name'], data.get('days', 90))
        return web.json_response({'token': token}, status=201)

    async def _revokeToken(self, request):
        self._management.registry.revokeToken(request.match_info['name'])
        return web.json_response(self._management.describe())

    async def _installService(self, request):
        await asyncio.to_thread(self._management.installService)
        return web.json_response(self._management.describe())

    async def _uninstallService(self, request):
        await asyncio.to_thread(self._management.uninstallService)
        return web.json_response(self._management.describe())

    async def _stop(self, request):
        asyncio.get_running_loop().call_later(0.2, self._shutdown.set)
        return web.json_response({'stopping': True})

    def _application(self):
        app = web.Application(middlewares=[self._guard], client_max_size=32 * 1024)
        app.router.add_get('/', ManagementPage.index)
        app.router.add_get('/assets/management.css', ManagementPage.styles)
        app.router.add_get('/assets/management.js', ManagementPage.script)
        app.router.add_get('/assets/translations.js', ManagementTranslations.script)
        app.router.add_get('/identity', self._identity)
        app.router.add_get('/api/state', self._state)
        app.router.add_put('/api/configuration', self._configuration)
        app.router.add_get('/api/tunnel-providers', self._tunnelProviders)
        app.router.add_put('/api/tunnel-providers/{providerID}/deployment', self._tunnelDeployment)
        app.router.add_post('/api/services', self._register)
        app.router.add_get('/api/services/{name}/stdio', self._stdioSettings)
        app.router.add_patch('/api/services/{name}', self._update)
        app.router.add_delete('/api/services/{name}', self._unregister)
        app.router.add_put('/api/services/{name}/public-routes', self._publishRoute)
        app.router.add_delete('/api/services/{name}/public-routes', self._unpublishRoute)
        app.router.add_post('/api/services/{name}/token', self._issueToken)
        app.router.add_delete('/api/services/{name}/token', self._revokeToken)
        app.router.add_put('/api/background-service', self._installService)
        app.router.add_delete('/api/background-service', self._uninstallService)
        app.router.add_delete('/api/management', self._stop)

        return app

    async def _serve(self, openBrowser):
        self._shutdown = asyncio.Event()
        runner = web.AppRunner(self._application(), access_log=None)
        await runner.setup()

        try:
            await web.TCPSite(runner, '127.0.0.1', self._port).start()
            self._logger.info('Management interface: %s', self._origin)
            if openBrowser:
                await asyncio.to_thread(self._openBrowser)

            await self._shutdown.wait()
        finally:
            await runner.cleanup()

    def _waitForShutdown(self):
        # The authenticated stop has been acknowledged. Observe listener shutdown
        # at the TCP layer; HTTP requests can be reset during graceful cleanup.
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if not self._management.isPortListening(self._port):
                return

            time.sleep(0.1)

        raise RuntimeError('Management server did not stop')

    def run(self, openBrowser=False, stop=False):
        if stop and not self._keyPath.exists():
            return

        self._key = self._loadKey()
        existing = self._isExisting()
        if existing:
            if stop:
                self._request('/api/management', method='DELETE', authenticated=True)
                self._waitForShutdown()
            elif openBrowser:
                self._openBrowser()

            return

        if not stop:
            asyncio.run(self._serve(openBrowser))
