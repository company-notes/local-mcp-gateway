# SPDX-License-Identifier: Apache-2.0
import socket
from pathlib import Path

from .Registry import Registry
from .ServiceManager import ServiceManager
from .Settings import Settings


class Management:
    """Shared local administration operations for the CLI and browser."""

    def __init__(self, directory):
        self.directory = directory

    @property
    def configured(self):
        return self.directory.configPath.is_file()

    @property
    def settings(self):
        return Settings.load(self.directory)

    @property
    def registry(self):
        return Registry(self.directory)

    def createSettings(self, publicURL, port=9000, oauthIssuer=None, oauthIntrospectionURL=None,
                       oauthClientID=None, oauthSecretFile=None):
        secretPath = str(Path(oauthSecretFile).expanduser().resolve()) if oauthSecretFile else None

        return Settings(publicURL, port=port, oauthIssuer=oauthIssuer,
                        oauthIntrospectionURL=oauthIntrospectionURL, oauthClientID=oauthClientID,
                        oauthSecretFile=secretPath)

    def configure(self, publicURL, port=9000, oauthIssuer=None, oauthIntrospectionURL=None,
                  oauthClientID=None, oauthSecretFile=None):
        settings = self.createSettings(publicURL, port, oauthIssuer, oauthIntrospectionURL,
                                       oauthClientID, oauthSecretFile)

        settings.save(self.directory)
        Registry(self.directory)

    def _describeService(self, registry, service, settings=None):
        return service.describe(settings or self.settings, registry.listRoutes(service))

    def register(self, name, endpoint, oauth=False, upstreamSecretFile=None, displayName=None, stdio=None):
        settings = self.settings
        if oauth and not settings.oauthIssuer:
            raise ValueError('Configure an OAuth issuer before enabling OAuth')

        registry = self.registry
        service = registry.register(name, endpoint, oauth, upstreamSecretFile, displayName, stdio)
        return self._describeService(registry, service, settings)

    def update(self, name, endpoint, upstreamSecretFile=None, displayName=None, stdio=None):
        registry = self.registry
        return self._describeService(registry, registry.update(name, endpoint, upstreamSecretFile, displayName, stdio))

    def publishRoute(self, name, path, upstreamPath=None, requestsPerMinute=None):
        registry = self.registry
        return self._describeService(registry, registry.publishRoute(name, path, upstreamPath, requestsPerMinute))

    def unpublishRoute(self, name, path):
        registry = self.registry
        return self._describeService(registry, registry.unpublishRoute(name, path))

    def list(self):
        settings = self.settings
        registry = self.registry
        return [self._describeService(registry, service, settings) for service in registry.list()]

    def installService(self):
        settings = self.settings
        if self.isPortListening(settings.port):
            raise ValueError('Stop the running gateway before installing its background service')

        ServiceManager.create(self.directory).install()

    def uninstallService(self):
        ServiceManager.create(self.directory).uninstall()

    def isPortListening(self, port):
        with socket.socket() as listener:
            listener.settimeout(0.25)
            return listener.connect_ex(('127.0.0.1', port)) == 0

    def describe(self):
        if not self.configured:
            return {'configured': False, 'services': [], 'listening': False}

        settings = self.settings
        listening = self.isPortListening(settings.port)
        installed = ServiceManager.create(self.directory).installed

        return {'configured': True, 'publicURL': settings.publicURL, 'port': settings.port,
                'oauthConfigured': bool(settings.oauthIssuer), 'listening': listening, 'installed': installed,
                'services': self.list()}
