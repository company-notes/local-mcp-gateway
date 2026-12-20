# SPDX-License-Identifier: Apache-2.0
import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


class SecretFile:
    @classmethod
    def read(cls, path):
        path = Path(path)
        if not path.is_file():
            raise ValueError('Credential file must exist')

        if os.name != 'nt' and stat.S_IMODE(path.stat().st_mode) & 0o077:
            raise ValueError('Credential file must be private (chmod 600)')

        token = path.read_text(encoding='utf-8').strip()
        if not token or any(character.isspace() for character in token):
            raise ValueError('Invalid credential file')

        return token


class DataDirectory:
    @classmethod
    def default(cls):
        if os.name == 'nt':
            return Path(os.environ['LOCALAPPDATA']) / 'LocalMCPGateway'

        return Path.home() / '.local' / 'share' / 'local-mcp-gateway'

    def __init__(self, path):
        self.path = Path(path).expanduser().resolve()
        self.path.mkdir(parents=True, exist_ok=True, mode=0o700)

        if os.name != 'nt' and (self.path.stat().st_uid != os.getuid() or
                                stat.S_IMODE(self.path.stat().st_mode) & 0o077):
            raise PermissionError('Gateway data directory must be private and owned by the current user')

    @property
    def configPath(self):
        return self.path / 'config.json'

    @property
    def registryPath(self):
        return self.path / 'registry.sqlite3'

    @property
    def logPath(self):
        return self.path / 'gateway.log'


@dataclass(frozen=True)
class Settings:
    publicURL: str
    port: int = 9000
    requestLimit: int = 8 * 1024 * 1024
    responseLimit: int = 32 * 1024 * 1024
    requestTimeout: int = 300
    oauthIssuer: str | None = None
    oauthIntrospectionURL: str | None = None
    oauthClientID: str | None = None
    oauthSecretFile: str | None = None

    @classmethod
    def _validateHTTPS(cls, value, originOnly=False):
        parsed = urlsplit(value)
        if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or
                parsed.query or parsed.fragment or (originOnly and parsed.path not in ('', '/'))):
            raise ValueError('Expected an HTTPS URL without credentials, query or fragment')

        return parsed

    @classmethod
    def load(cls, directory):
        data = json.loads(directory.configPath.read_text(encoding='utf-8'))
        fields = {field: data[key] for key, field in cls._diskFields().items() if key in data}
        return cls(**fields)

    @classmethod
    def _diskFields(cls):
        return {'public_url': 'publicURL', 'port': 'port', 'request_limit': 'requestLimit',
                'response_limit': 'responseLimit', 'request_timeout': 'requestTimeout',
                'oauth_issuer': 'oauthIssuer', 'oauth_introspection_url': 'oauthIntrospectionURL',
                'oauth_client_id': 'oauthClientID', 'oauth_secret_file': 'oauthSecretFile'}

    def __post_init__(self):
        parsed = self._validateHTTPS(self.publicURL, originOnly=True)
        if self.publicURL != f'https://{parsed.netloc.lower()}':
            raise ValueError('Public URL must be a canonical lowercase HTTPS origin without trailing slash')

        if not 1 <= self.port <= 65535 or min(self.requestLimit, self.responseLimit, self.requestTimeout) <= 0:
            raise ValueError('Invalid port or resource limit')

        oauthFields = (self.oauthIssuer, self.oauthIntrospectionURL, self.oauthClientID, self.oauthSecretFile)
        if any(oauthFields) and not all(oauthFields):
            raise ValueError('OAuth requires issuer, introspection URL, client ID and secret file')

        if self.oauthIssuer:
            self._validateHTTPS(self.oauthIssuer)
            self._validateHTTPS(self.oauthIntrospectionURL)
            SecretFile.read(self.oauthSecretFile)

    @property
    def publicHost(self):
        return urlsplit(self.publicURL).netloc

    def routeURL(self, name, path):
        return f'{self.publicURL}/{name}/{path}'

    def resourceURL(self, name):
        return self.routeURL(name, 'mcp')

    def save(self, directory):
        data = {key: getattr(self, field) for key, field in self._diskFields().items()}

        with directory.configPath.open('x', encoding='utf-8') as output:
            json.dump(data, output, indent=2)
            output.write('\n')
