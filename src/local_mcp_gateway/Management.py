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

    def configure(self, publicURL, port=9000, oauthIssuer=None, oauthIntrospectionURL=None,
                  oauthClientID=None, oauthSecretFile=None):
        secretPath = str(Path(oauthSecretFile).expanduser().resolve()) if oauthSecretFile else None
        settings = Settings(publicURL, port=port, oauthIssuer=oauthIssuer,
                            oauthIntrospectionURL=oauthIntrospectionURL,
                            oauthClientID=oauthClientID, oauthSecretFile=secretPath)

        settings.save(self.directory)
        self.registry

    def register(self, name, endpoint, oauth=False, upstreamSecretFile=None):
        settings = self.settings
        if oauth and not settings.oauthIssuer:
            raise ValueError('Configure an OAuth issuer before enabling OAuth')

        service = self.registry.register(name, endpoint, oauth, upstreamSecretFile)
        return service.describe(settings)

    def update(self, name, endpoint, upstreamSecretFile=None):
        service = self.registry.update(name, endpoint, upstreamSecretFile)
        return service.describe(self.settings)

    def list(self):
        settings = self.settings
        return [service.describe(settings) for service in self.registry.list()]

    def installService(self):
        self.settings
        ServiceManager.create(self.directory).install()

    def uninstallService(self):
        ServiceManager.create(self.directory).uninstall()

    def describe(self):
        if not self.configured:
            return {'configured': False, 'services': [], 'listening': False}

        settings = self.settings
        with socket.socket() as listener:
            listener.settimeout(0.25)
            listening = listener.connect_ex(('127.0.0.1', settings.port)) == 0

        return {'configured': True, 'publicURL': settings.publicURL, 'port': settings.port,
                'oauthConfigured': bool(settings.oauthIssuer), 'listening': listening,
                'services': self.list()}
