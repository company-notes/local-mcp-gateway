# SPDX-License-Identifier: Apache-2.0
import asyncio
import json
import secrets
import time

from aiohttp import web

from .Logging import Logging
from .ResourceLimits import LimitExceeded
from .STDIOProcess import STDIOProcess

class STDIOSession:
    def __init__(self, service, credential, responseLimit):
        self.service = service
        self.credential = credential
        self.sessionID = secrets.token_urlsafe(32)
        self.process = STDIOProcess(responseLimit)
        self.lock = asyncio.Lock()
        self.lastUsed = time.monotonic()

    def matches(self, service, credential):
        return self.service == service and self.credential == credential

class STDIOTransport:
    _HEADER = 'Mcp-Session-Id'
    _IDLE_SECONDS = 1800
    _SERVICE_LIMIT = 4
    _DEVICE_LIMIT = 32

    @classmethod
    async def _parse(cls, request):
        if request.content_type != 'application/json':
            raise web.HTTPUnsupportedMediaType()

        try:
            message = json.loads((await request.read()).decode('utf-8'))
            json.dumps(message, allow_nan=False)
        except (ValueError, RecursionError) as error:
            Logging.getLogger(__name__).info('Invalid MCP request: %s', type(error).__name__)
            raise web.HTTPBadRequest() from error

        if (not isinstance(message, dict) or message.get('jsonrpc') != '2.0' or
                not isinstance(message.get('method'), str) or not message['method'] or
                ('id' in message and type(message['id']) not in (int, str))):
            raise web.HTTPBadRequest()

        return message

    def __init__(self, settings, registry):
        self._settings = settings
        self._registry = registry
        self._sessions = {}
        self._logger = Logging.getLogger(__name__)
        self._stopping = False
        self._wake = asyncio.Event()

    async def _discard(self, session):
        if self._sessions.pop(session.sessionID, None) is not None:
            await session.process.close()

    async def _sweep(self):
        while not self._stopping:
            for session in list(self._sessions.values()):
                if session.lock.locked():
                    continue

                expired = time.monotonic() - session.lastUsed >= self._IDLE_SECONDS
                if expired or self._registry.find(session.service.name) != session.service:
                    await self._discard(session)

            loop = asyncio.get_running_loop()
            timer = loop.call_later(5, self._wake.set)
            try:
                await self._wake.wait()
                self._wake.clear()
            finally:
                timer.cancel()

    async def lifecycle(self, app):
        sweep = asyncio.create_task(self._sweep())
        try:
            yield
        finally:
            self._stopping = True
            self._wake.set()

            try:
                await sweep
            finally:
                await asyncio.gather(*(self._discard(item) for item in list(self._sessions.values())))

    def _create(self, service, credential):
        count = sum(item.service.serviceID == service.serviceID for item in self._sessions.values())
        if count >= self._SERVICE_LIMIT or len(self._sessions) >= self._DEVICE_LIMIT:
            raise LimitExceeded('Too many stdio sessions')

        session = STDIOSession(service, credential, self._settings.responseLimit)
        self._sessions[session.sessionID] = session
        return session

    async def _exchange(self, session, message, initialize):
        completed = False
        try:
            async with asyncio.timeout(self._settings.requestTimeout):
                if initialize:
                    await session.process.start(self._registry.loadProfile(session.service.endpoint))

                reply = await session.process.exchange(message)

            completed = not (initialize and 'error' in reply)
            session.lastUsed = time.monotonic()

            if reply is None:
                return web.Response(status=202)

            headers = {self._HEADER: session.sessionID} if initialize and completed else {}
            return web.json_response(reply, headers=headers)
        except TimeoutError as error:
            self._logger.warning('Service %s stdio request timed out', session.service.name)
            raise web.HTTPGatewayTimeout() from error
        except (OSError, ValueError, RecursionError) as error:
            self._logger.warning('Service %s stdio failure: %s', session.service.name, type(error).__name__)
            raise web.HTTPBadGateway() from error
        finally:
            if not completed:
                await self._discard(session)

    async def forward(self, request, service):
        if request.method == 'GET':
            raise web.HTTPMethodNotAllowed(request.method, ('POST', 'DELETE'))

        ids = request.headers.getall(self._HEADER, [])
        if len(ids) > 1:
            raise web.HTTPBadRequest()

        credential = self._registry.digest(request.headers['Authorization'])
        message = await self._parse(request) if request.method == 'POST' else None

        initialize = message is not None and message['method'] == 'initialize'
        if initialize:
            if ids or 'id' not in message:
                raise web.HTTPBadRequest()

            session = self._create(service, credential)
        else:
            if not ids:
                raise web.HTTPBadRequest(text='Missing session ID')

            session = self._sessions.get(ids[0])
            if session is None or not session.matches(service, credential):
                raise web.HTTPNotFound()

        async with session.lock:
            if session.sessionID not in self._sessions:
                raise web.HTTPNotFound()

            if message is None:
                await self._discard(session)
                return web.Response(status=204)

            return await self._exchange(session, message, initialize)
