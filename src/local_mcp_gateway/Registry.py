# SPDX-License-Identifier: Apache-2.0
import hashlib
import re
import secrets
import sqlite3
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from .Settings import SecretFile


@dataclass(frozen=True)
class Service:
    serviceID: str
    name: str
    endpoint: str
    enabled: bool
    retired: bool
    oauthEnabled: bool
    upstreamSecretFile: str | None
    tokenHash: str | None
    tokenExpiry: int | None

    def describe(self, settings):
        return {'service_id': self.serviceID, 'name': self.name, 'public_url': settings.resourceURL(self.name),
                'upstream_endpoint': self.endpoint, 'enabled': bool(self.enabled),
                'oauth_enabled': bool(self.oauthEnabled)}


class Registry:
    _NAME = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?')
    TOKEN_PREFIX = 'lmg_'

    @classmethod
    def validateName(cls, name):
        if not cls._NAME.fullmatch(name) or name in ('health', 'oauth', 'admin'):
            raise ValueError('Invalid or reserved service name')

    @classmethod
    def validateEndpoint(cls, endpoint):
        parsed = urlsplit(endpoint)
        if (parsed.scheme != 'http' or parsed.hostname not in ('127.0.0.1', '::1') or not parsed.port or
                parsed.username or parsed.password or parsed.query or parsed.fragment or
                not parsed.path.startswith('/')):
            raise ValueError('Upstream must be an explicit loopback HTTP URL with a port and path')

    @classmethod
    def digest(cls, token):
        return hashlib.sha256(token.encode('utf-8')).hexdigest()

    def __init__(self, directory):
        self._path = directory.registryPath
        with self._connect() as connection:
            connection.execute('''CREATE TABLE IF NOT EXISTS services (
                serviceID TEXT PRIMARY KEY, name TEXT UNIQUE NOT NULL, endpoint TEXT NOT NULL,
                enabled INTEGER NOT NULL, retired INTEGER NOT NULL, oauthEnabled INTEGER NOT NULL,
                upstreamSecretFile TEXT, tokenHash TEXT, tokenExpiry INTEGER
            )''')

    @contextmanager
    def _connect(self):
        connection = sqlite3.connect(self._path, timeout=5)
        connection.row_factory = sqlite3.Row

        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _find(self, connection, name):
        row = connection.execute('SELECT * FROM services WHERE name = ?', (name,)).fetchone()
        return Service(**dict(row)) if row is not None else None

    def _require(self, connection, name):
        service = self._find(connection, name)
        if service is None or service.retired:
            raise ValueError('Service is not registered')

        return service

    def find(self, name):
        with self._connect() as connection:
            service = self._find(connection, name)

        return service if service is not None and not service.retired else None

    def list(self):
        with self._connect() as connection:
            rows = connection.execute('SELECT * FROM services WHERE retired = 0 ORDER BY name').fetchall()

        return [Service(**dict(row)) for row in rows]

    def _prepareEndpoint(self, endpoint, upstreamSecretFile):
        self.validateEndpoint(endpoint)
        if upstreamSecretFile is None:
            return None

        secretPath = str(Path(upstreamSecretFile).expanduser().resolve())
        SecretFile.read(secretPath)
        return secretPath

    def register(self, name, endpoint, oauthEnabled=False, upstreamSecretFile=None):
        self.validateName(name)
        secretPath = self._prepareEndpoint(endpoint, upstreamSecretFile)

        with self._connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            existing = self._find(connection, name)
            if existing is not None:
                if (not existing.retired and existing.endpoint == endpoint and
                        existing.upstreamSecretFile == secretPath and existing.oauthEnabled == oauthEnabled):
                    return existing
                raise ValueError('Service name already reserved; use update for an existing service')

            connection.execute('INSERT INTO services VALUES (?, ?, ?, 1, 0, ?, ?, NULL, NULL)',
                               (uuid.uuid4().hex, name, endpoint, oauthEnabled, secretPath))
            return self._require(connection, name)

    def update(self, name, endpoint, upstreamSecretFile=None):
        secretPath = self._prepareEndpoint(endpoint, upstreamSecretFile)

        with self._connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            service = self._require(connection, name)
            if secretPath is None:
                secretPath = service.upstreamSecretFile

            connection.execute('UPDATE services SET endpoint = ?, upstreamSecretFile = ? WHERE name = ?',
                               (endpoint, secretPath, name))
            return self._require(connection, name)

    def setEnabled(self, name, enabled):
        with self._connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            self._require(connection, name)
            connection.execute('UPDATE services SET enabled = ? WHERE name = ?', (enabled, name))

    def unregister(self, name):
        with self._connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            self._require(connection, name)
            connection.execute('''UPDATE services SET retired = 1, enabled = 0, tokenHash = NULL,
                                  tokenExpiry = NULL WHERE name = ?''', (name,))

    def issueToken(self, name, days):
        if not 1 <= days <= 365:
            raise ValueError('Token lifetime must be between 1 and 365 days')

        token = self.TOKEN_PREFIX + secrets.token_urlsafe(32)
        expiry = int(time.time()) + days * 86400

        with self._connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            self._require(connection, name)
            connection.execute('UPDATE services SET tokenHash = ?, tokenExpiry = ? WHERE name = ?',
                               (self.digest(token), expiry, name))

        return token

    def revokeToken(self, name):
        with self._connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            self._require(connection, name)
            connection.execute('UPDATE services SET tokenHash = NULL, tokenExpiry = NULL WHERE name = ?', (name,))

    def acceptsToken(self, service, token):
        return bool(service.tokenHash and service.tokenExpiry and service.tokenExpiry > time.time() and
                    secrets.compare_digest(service.tokenHash, self.digest(token)))
