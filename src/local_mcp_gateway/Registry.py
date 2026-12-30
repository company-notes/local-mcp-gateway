# SPDX-License-Identifier: Apache-2.0
import hashlib
import json
import re
import secrets
import sqlite3
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from .Settings import SecretFile
from .STDIOProfile import STDIOProfile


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
    displayName: str
    stdioConfig: str | None = field(repr=False)

    @property
    def usesSTDIO(self):
        return STDIOProfile.matches(self.endpoint)

    def describe(self, settings, routes):
        return {'service_id': self.serviceID, 'name': self.name, 'display_name': self.displayName,
                'public_url': settings.resourceURL(self.name),
                'upstream_endpoint': self.endpoint, 'enabled': bool(self.enabled),
                'oauth_enabled': bool(self.oauthEnabled),
                'public_routes': [route.describe(settings, self) for route in routes]}


@dataclass(frozen=True)
class PublicRoute:
    """A path of the service's own API that the gateway forwards without its credential or authorization."""

    serviceID: str
    path: str
    upstreamPath: str
    requestsPerMinute: int | None

    def describe(self, settings, service):
        return {'path': self.path, 'public_url': settings.routeURL(service.name, self.path),
                'upstream_path': self.upstreamPath, 'requests_per_minute': self.requestsPerMinute}

    def upstreamURL(self, service):
        endpoint = urlsplit(service.endpoint)
        return f'{endpoint.scheme}://{endpoint.netloc}{self.upstreamPath}'


class Registry:
    _NAME = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?')
    _RELATIVE_PATH = re.compile(r'[A-Za-z0-9._~-]+(?:/[A-Za-z0-9._~-]+)*')
    TOKEN_PREFIX = 'lmg_'

    @classmethod
    def validateName(cls, name):
        if not cls._NAME.fullmatch(name) or name in ('health', 'oauth', 'admin'):
            raise ValueError('Invalid or reserved URL slug')

    @classmethod
    def validateDisplayName(cls, displayName):
        if not isinstance(displayName, str) or not displayName.strip() or len(displayName.strip()) > 120:
            raise ValueError('Display name must contain 1 to 120 characters')
        if not displayName.isprintable():
            raise ValueError('Display name must contain printable characters')

        return displayName.strip()

    @classmethod
    def validateEndpoint(cls, endpoint):
        parsed = urlsplit(endpoint)
        if (parsed.scheme != 'http' or parsed.hostname not in ('127.0.0.1', '::1') or not parsed.port or
                parsed.username or parsed.password or parsed.query or parsed.fragment or
                not parsed.path.startswith('/')):
            raise ValueError('Upstream must be an explicit loopback HTTP URL with a port and path')

    @classmethod
    def _isRelativePath(cls, path):
        return bool(cls._RELATIVE_PATH.fullmatch(path)) and not {'.', '..'} & set(path.split('/'))

    @classmethod
    def validateRoutePath(cls, path):
        if not isinstance(path, str) or not cls._isRelativePath(path) or path == 'mcp':
            raise ValueError('Public path must be URL path segments, such as api/signal, other than mcp')

    @classmethod
    def validateUpstreamPath(cls, upstreamPath):
        if (not isinstance(upstreamPath, str) or not upstreamPath.startswith('/') or
                not cls._isRelativePath(upstreamPath[1:].removesuffix('/'))):
            raise ValueError('Upstream path must be an absolute URL path, such as /api/signal')

    @classmethod
    def validateRequestsPerMinute(cls, requestsPerMinute):
        if requestsPerMinute is not None and (type(requestsPerMinute) is not int or requestsPerMinute < 1):
            raise ValueError('Requests per minute must be a positive whole number')

    @classmethod
    def digest(cls, token):
        return hashlib.sha256(token.encode('utf-8')).hexdigest()

    def __init__(self, directory):
        self._path = directory.registryPath
        with self._connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            connection.execute('''CREATE TABLE IF NOT EXISTS services (
                serviceID TEXT PRIMARY KEY, name TEXT UNIQUE NOT NULL, endpoint TEXT NOT NULL,
                enabled INTEGER NOT NULL, retired INTEGER NOT NULL, oauthEnabled INTEGER NOT NULL,
                upstreamSecretFile TEXT, tokenHash TEXT, tokenExpiry INTEGER, displayName TEXT NOT NULL
            )''')

            connection.execute('''CREATE TABLE IF NOT EXISTS publicRoutes (
                serviceID TEXT NOT NULL, path TEXT NOT NULL, upstreamPath TEXT NOT NULL, requestsPerMinute INTEGER,
                PRIMARY KEY (serviceID, path)
            )''')

            columns = {row['name'] for row in connection.execute('PRAGMA table_info(services)')}
            if 'stdioConfig' not in columns:
                connection.execute('ALTER TABLE services ADD COLUMN stdioConfig TEXT')

            if 'displayName' not in columns:
                connection.execute("ALTER TABLE services ADD COLUMN displayName TEXT NOT NULL DEFAULT ''")
                connection.execute('UPDATE services SET displayName = name')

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

    def loadProfile(self, service):
        if service.stdioConfig:
            return STDIOProfile.parse(json.loads(service.stdioConfig))

        return STDIOProfile.load(self._path.parent, service.endpoint)

    def editorData(self, name):
        with self._connect() as connection:
            service = self._require(connection, name)
            if not service.stdioConfig:
                raise ValueError('No managed stdio settings for this service')

            return STDIOProfile.editorData(service.stdioConfig)

    def _prepareEndpoint(self, endpoint, upstreamSecretFile, stdio, previous=None):
        if stdio is not None:
            if endpoint or upstreamSecretFile:
                raise ValueError('Choose a single transport')

            profile = STDIOProfile.parse(stdio, previous)
            return STDIOProfile.MANAGED, None, profile.serialize()

        if STDIOProfile.matches(endpoint):
            if upstreamSecretFile is not None:
                raise ValueError('Upstream HTTP credentials cannot be used with stdio')

            STDIOProfile.load(self._path.parent, endpoint)
            return endpoint, None, None

        self.validateEndpoint(endpoint)
        if upstreamSecretFile is None:
            return endpoint, None, None

        secretPath = str(Path(upstreamSecretFile).expanduser().resolve())
        SecretFile.read(secretPath)
        return endpoint, secretPath, None

    def _allocateName(self, connection):
        while True:
            name = 'mcp-' + secrets.token_hex(8)
            if self._find(connection, name) is None:
                return name

    def register(self, name, endpoint, oauthEnabled=False, upstreamSecretFile=None, displayName=None, stdio=None):
        if not isinstance(name, str):
            raise ValueError('URL slug must be a string')
        if name:
            self.validateName(name)

        label = self.validateDisplayName(displayName if displayName is not None else name)
        endpoint, secretPath, config = self._prepareEndpoint(endpoint, upstreamSecretFile, stdio)

        with self._connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            name = name or self._allocateName(connection)

            existing = self._find(connection, name)
            if existing is not None:
                if (not existing.retired and existing.endpoint == endpoint and existing.stdioConfig == config and
                        existing.upstreamSecretFile == secretPath and existing.oauthEnabled == oauthEnabled and
                        (displayName is None or existing.displayName == label)):
                    return existing
                raise ValueError('Service name already reserved; use update for an existing service')

            connection.execute('''INSERT INTO services
                               (serviceID, name, endpoint, enabled, retired, oauthEnabled, upstreamSecretFile,
                                tokenHash, tokenExpiry, displayName, stdioConfig)
                               VALUES (?, ?, ?, 1, 0, ?, ?, NULL, NULL, ?, ?)''',
                               (uuid.uuid4().hex, name, endpoint, oauthEnabled, secretPath, label, config))
            return self._require(connection, name)

    def update(self, name, endpoint, upstreamSecretFile=None, displayName=None, stdio=None):
        label = self.validateDisplayName(displayName) if displayName is not None else None

        with self._connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            service = self._require(connection, name)

            endpoint, secretPath, config = self._prepareEndpoint(endpoint, upstreamSecretFile, stdio,
                                                                  service.stdioConfig)

            if STDIOProfile.matches(endpoint):
                if connection.execute('SELECT 1 FROM publicRoutes WHERE serviceID = ?', (service.serviceID,)).fetchone():
                    raise ValueError('Remove published HTTP routes before switching to stdio')
            elif secretPath is None:
                secretPath = service.upstreamSecretFile

            connection.execute('''UPDATE services SET endpoint = ?, upstreamSecretFile = ?, stdioConfig = ?,
                                  displayName = ?
                                  WHERE name = ?''',
                               (endpoint, secretPath, config, label if label is not None else service.displayName, name))
            return self._require(connection, name)

    def publishRoute(self, name, path, upstreamPath=None, requestsPerMinute=None):
        """Publish a path of the service's API, or change where an already published path leads."""
        self.validateRoutePath(path)
        upstreamPath = upstreamPath or '/' + path
        self.validateUpstreamPath(upstreamPath)
        self.validateRequestsPerMinute(requestsPerMinute)

        with self._connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            service = self._require(connection, name)

            if service.usesSTDIO:
                raise ValueError('Only HTTP services can publish API paths')

            connection.execute('''INSERT INTO publicRoutes (serviceID, path, upstreamPath, requestsPerMinute)
                                  VALUES (?, ?, ?, ?) ON CONFLICT (serviceID, path) DO UPDATE SET
                                  upstreamPath = excluded.upstreamPath,
                                  requestsPerMinute = excluded.requestsPerMinute''',
                               (service.serviceID, path, upstreamPath, requestsPerMinute))
            return service

    def unpublishRoute(self, name, path):
        with self._connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            service = self._require(connection, name)
            removed = connection.execute('DELETE FROM publicRoutes WHERE serviceID = ? AND path = ?',
                                         (service.serviceID, path)).rowcount
            if not removed:
                raise ValueError('Path is not published')

            return service

    def findRoute(self, service, path):
        with self._connect() as connection:
            row = connection.execute('SELECT * FROM publicRoutes WHERE serviceID = ? AND path = ?',
                                     (service.serviceID, path)).fetchone()

        return PublicRoute(**dict(row)) if row is not None else None

    def listRoutes(self, service):
        with self._connect() as connection:
            rows = connection.execute('SELECT * FROM publicRoutes WHERE serviceID = ? ORDER BY path',
                                      (service.serviceID,)).fetchall()

        return [PublicRoute(**dict(row)) for row in rows]

    def setEnabled(self, name, enabled):
        with self._connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            self._require(connection, name)
            connection.execute('UPDATE services SET enabled = ? WHERE name = ?', (enabled, name))

    def unregister(self, name):
        with self._connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            service = self._require(connection, name)
            connection.execute('''UPDATE services SET retired = 1, enabled = 0, stdioConfig = NULL,
                                  tokenHash = NULL,
                                  tokenExpiry = NULL WHERE name = ?''', (name,))
            connection.execute('DELETE FROM publicRoutes WHERE serviceID = ?', (service.serviceID,))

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
