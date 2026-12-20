# SPDX-License-Identifier: Apache-2.0
from http import HTTPStatus

import aiohttp
from aiohttp import web
from multidict import CIMultiDict
from yarl import URL

from .Logging import Logging
from .Settings import SecretFile


class Proxy:
    _HOP_HEADERS = frozenset(('connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization',
                              'te', 'trailer', 'transfer-encoding', 'upgrade'))
    # Host and Origin describe the public side; a loopback service that checks them must see a local request.
    # Every service shares the public origin, so cookies would cross from one service to another.
    _PUBLIC_SIDE_HEADERS = frozenset(('host', 'origin', 'cookie', 'content-length', 'forwarded', 'x-real-ip',
                                      'x-original-url', 'x-rewrite-url', 'accept-encoding'))

    @classmethod
    def _filterHeaders(cls, source, excluded):
        connectionHeaders = set()
        for value in source.getall('Connection', []):
            connectionHeaders.update(name.strip().lower() for name in value.split(','))

        blocked = cls._HOP_HEADERS | connectionHeaders | excluded
        return CIMultiDict((name, value) for name, value in source.items()
                            if name.lower() not in blocked and not name.lower().startswith(('cf-', 'x-forwarded-')))

    def __init__(self, settings):
        self._settings = settings
        self._logger = Logging.getLogger(__name__)

    def _requestHeaders(self, request, excluded):
        headers = self._filterHeaders(request.headers, self._PUBLIC_SIDE_HEADERS | excluded)
        headers['Accept-Encoding'] = 'identity'
        return headers

    async def _stream(self, request, upstream, excluded):
        limit = self._settings.responseLimit
        if upstream.content_length is not None and upstream.content_length > limit:
            raise web.HTTPBadGateway(text='Upstream response exceeds the size limit')

        headers = self._filterHeaders(upstream.headers, {'set-cookie', 'location'} | excluded)
        response = web.StreamResponse(status=upstream.status, headers=headers)
        await response.prepare(request)

        transferred = 0
        try:
            async for chunk in upstream.content.iter_any():
                transferred += len(chunk)
                if transferred > limit:
                    self._logger.warning('Upstream response exceeded the size limit')
                    if request.transport is not None:
                        request.transport.close()
                    return response

                await response.write(chunk)

            await response.write_eof()
        except (aiohttp.ClientError, TimeoutError, ConnectionError) as error:
            self._logger.warning('Streaming interrupted: %s', type(error).__name__)
            if request.transport is not None:
                request.transport.close()

        return response

    async def _send(self, session, request, service, endpoint, headers, credentialOwned):
        """Forward to endpoint; credentialOwned means the gateway authenticated the call with its own credential."""
        body = await request.read()
        query = request.rel_url.raw_query_string
        target = URL(endpoint + (f'?{query}' if query else ''), encoded=True)

        try:
            async with session.request(request.method, target, data=body or None, headers=headers,
                                       allow_redirects=False) as upstream:
                if 300 <= upstream.status < 400:
                    raise web.HTTPBadGateway(text='Upstream redirects are not supported; register the canonical endpoint')

                if credentialOwned and upstream.status == HTTPStatus.UNAUTHORIZED:
                    raise web.HTTPBadGateway(text='Upstream rejected its local credentials')

                return await self._stream(request, upstream, {'www-authenticate'} if credentialOwned else set())
        except aiohttp.ClientConnectorError as error:
            self._logger.info('Service %s is unavailable: %s', service.name, type(error).__name__)
            raise web.HTTPServiceUnavailable(text='Local service is offline') from error
        except TimeoutError as error:
            self._logger.warning('Service %s timed out', service.name)
            raise web.HTTPGatewayTimeout(text='Upstream timed out') from error
        except aiohttp.ClientError as error:
            self._logger.warning('Service %s transport failed: %s', service.name, type(error).__name__)
            raise web.HTTPBadGateway(text='Upstream transport failed') from error

    async def forward(self, session, request, service):
        headers = self._requestHeaders(request, {'authorization'})
        if service.upstreamSecretFile:
            headers['Authorization'] = f'Bearer {SecretFile.read(service.upstreamSecretFile)}'

        return await self._send(session, request, service, service.endpoint, headers, credentialOwned=True)

    async def forwardPublic(self, session, request, service, route):
        """Forward a published path as the caller sent it; the service checks the caller's own credentials."""
        return await self._send(session, request, service, route.upstreamURL(service),
                                self._requestHeaders(request, set()), credentialOwned=False)
