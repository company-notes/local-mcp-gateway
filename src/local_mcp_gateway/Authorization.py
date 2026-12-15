# SPDX-License-Identifier: Apache-2.0
import time
from enum import IntEnum

import aiohttp

from .Logging import Logging
from .Registry import Registry
from .Settings import SecretFile


class AccessDecision(IntEnum):
    ALLOWED = 1
    UNAUTHENTICATED = 2
    FORBIDDEN = 3
    UNAVAILABLE = 4


class Authorization:
    def __init__(self, settings, registry):
        self._settings = settings
        self._registry = registry
        self._logger = Logging.getLogger(__name__)

    def metadataPath(self, service):
        return f'/.well-known/oauth-protected-resource/{service.name}/mcp'

    def challenge(self, service):
        if not service.oauthEnabled:
            return 'Bearer'

        return f'Bearer resource_metadata="{self._settings.publicURL}{self.metadataPath(service)}"'

    def metadata(self, service):
        return {'resource': self._settings.resourceURL(service.name),
                'authorization_servers': [self._settings.oauthIssuer],
                'bearer_methods_supported': ['header']}

    async def _introspect(self, session, service, token):
        settings = self._settings
        auth = aiohttp.BasicAuth(settings.oauthClientID, SecretFile.read(settings.oauthSecretFile))

        try:
            async with session.post(settings.oauthIntrospectionURL, data={'token': token},
                                    auth=auth, allow_redirects=False,
                                    timeout=aiohttp.ClientTimeout(total=10)) as response:
                if response.status != 200:
                    self._logger.warning('OAuth introspection returned HTTP %s', response.status)
                    return AccessDecision.UNAVAILABLE

                data = await response.json()
        except (aiohttp.ClientError, TimeoutError, ValueError) as error:
            self._logger.warning('OAuth introspection failed: %s', type(error).__name__)
            return AccessDecision.UNAVAILABLE

        if not isinstance(data, dict) or data.get('active') is not True:
            return AccessDecision.UNAUTHENTICATED

        expiry = data.get('exp')
        if not isinstance(expiry, (int, float)) or expiry <= time.time() or not data.get('sub'):
            return AccessDecision.UNAUTHENTICATED

        if data.get('iss') != settings.oauthIssuer:
            return AccessDecision.UNAUTHENTICATED

        audience = data.get('aud')
        resource = settings.resourceURL(service.name)
        if audience != resource and audience != [resource]:
            return AccessDecision.FORBIDDEN

        return AccessDecision.ALLOWED

    async def authorize(self, session, service, header):
        scheme, separator, token = header.partition(' ')
        if scheme.lower() != 'bearer' or not separator or not token or any(c.isspace() for c in token):
            return AccessDecision.UNAUTHENTICATED

        if token.startswith(Registry.TOKEN_PREFIX):
            if self._registry.acceptsToken(service, token):
                return AccessDecision.ALLOWED

            return AccessDecision.UNAUTHENTICATED

        if service.oauthEnabled and self._settings.oauthIssuer:
            return await self._introspect(session, service, token)

        return AccessDecision.UNAUTHENTICATED
