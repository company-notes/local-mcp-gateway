# SPDX-License-Identifier: Apache-2.0
import asyncio
import time
from contextlib import contextmanager

import aiohttp
from aiohttp import web

from .Authorization import AccessDecision, Authorization
from .Logging import Logging
from .Proxy import Proxy
from .ResourceLimits import LimitExceeded, ResourceLimits
from .STDIOTransport import STDIOTransport


class Gateway:
    def __init__(self, settings, registry):
        self._settings = settings
        self._registry = registry
        self._authorization = Authorization(settings, registry)
        self._proxy = Proxy(settings)
        self._stdio = STDIOTransport(settings, registry)
        self._limits = ResourceLimits()
        self._logger = Logging.getLogger(__name__)
        self._session = None

    async def _start(self, app):
        self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self._settings.requestTimeout,
                                                                             connect=5),
                                              auto_decompress=False, cookie_jar=aiohttp.DummyCookieJar(),
                                              trust_env=False)

    async def _stop(self, app):
        await self._session.close()

    def _validateRequest(self, request):
        # Remote clients authenticate with explicit bearer credentials, never cookies, so a cloud AI connector's
        # own web Origin is not a cross-site request; access depends on the credential, not the Origin.
        if request.host.lower() != self._settings.publicHost:
            raise web.HTTPBadRequest(text='Invalid Host')

    def _findService(self, request):
        self._validateRequest(request)

        service = self._registry.find(request.match_info['name'])
        if service is None:
            raise web.HTTPNotFound()

        return service

    def _requirePath(self, request, expectedPath):
        # The router matches decoded paths; an encoded variant such as api%2Fsignal is not the published path.
        if request.rel_url.raw_path != expectedPath:
            raise web.HTTPNotFound()

    @contextmanager
    def _trackRequest(self, service, request):
        started = time.monotonic()
        try:
            yield
        except LimitExceeded as error:
            self._logger.info('Service %s reached its request capacity', service.name)
            raise web.HTTPTooManyRequests(headers={'Retry-After': '60'}) from error
        except asyncio.CancelledError:
            self._logger.debug('Service %s request cancelled', service.name)
            raise
        finally:
            self._logger.info('Service %s %s request ended in %.3fs', service.name, request.method,
                              time.monotonic() - started)

    async def _metadata(self, request):
        service = self._findService(request)
        self._requirePath(request, self._authorization.metadataPath(service))
        if not service.enabled or not service.oauthEnabled:
            raise web.HTTPNotFound()

        return web.json_response(self._authorization.metadata(service), headers={'Cache-Control': 'no-store'})

    async def _handle(self, request):
        service = self._findService(request)
        self._requirePath(request, f'/{service.name}/mcp')
        if request.method not in ('GET', 'POST', 'DELETE'):
            raise web.HTTPMethodNotAllowed(request.method, ('GET', 'POST', 'DELETE'))

        with self._trackRequest(service, request):
            with self._limits.reserve(service.serviceID, request.method == 'GET'):
                headers = request.headers.getall('Authorization', [])
                decision = await self._authorization.authorize(self._session, service,
                                                               headers[0] if len(headers) == 1 else '')

                if decision == AccessDecision.UNAUTHENTICATED:
                    raise web.HTTPUnauthorized(headers={'WWW-Authenticate': self._authorization.challenge(service)})
                if decision == AccessDecision.FORBIDDEN:
                    raise web.HTTPForbidden()
                if decision == AccessDecision.INSUFFICIENT_SCOPE:
                    raise web.HTTPForbidden(headers={'WWW-Authenticate': self._authorization.challenge(
                        service, insufficientScope=True)})
                if decision == AccessDecision.UNAVAILABLE:
                    raise web.HTTPServiceUnavailable(text='Authorization service is unavailable')

                if not service.enabled:
                    raise web.HTTPServiceUnavailable(text='Service is disabled')

                if service.usesSTDIO:
                    return await self._stdio.forward(request, service)

                return await self._proxy.forward(self._session, request, service)

    async def _handlePublic(self, request):
        service = self._findService(request)
        route = self._registry.findRoute(service, request.match_info['path'])
        if route is None:
            raise web.HTTPNotFound()

        self._requirePath(request, f'/{service.name}/{route.path}')
        if not service.enabled:
            raise web.HTTPServiceUnavailable(text='Service is disabled')

        with self._trackRequest(service, request):
            if route.requestsPerMinute is not None:
                self._limits.limitRate((service.serviceID, route.path), route.requestsPerMinute)

            return await self._proxy.forwardPublic(self._session, request, service, route)

    def createApplication(self):
        app = web.Application(client_max_size=self._settings.requestLimit)
        app.router.add_get('/.well-known/oauth-protected-resource/{name}/mcp', self._metadata)
        app.router.add_route('*', '/{name}/mcp', self._handle)
        app.router.add_route('*', '/{name}/{path:.+}', self._handlePublic)

        app.cleanup_ctx.append(self._stdio.lifecycle)
        app.on_startup.append(self._start)
        app.on_cleanup.append(self._stop)

        return app

    def run(self):
        web.run_app(self.createApplication(), host='127.0.0.1', port=self._settings.port,
                    handler_cancellation=True, access_log=None, print=None)
