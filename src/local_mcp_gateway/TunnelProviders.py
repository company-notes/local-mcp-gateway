# SPDX-License-Identifier: Apache-2.0
import json
import re
import subprocess
import sys
from pathlib import Path

from .Logging import Logging
from .Settings import Settings


class TunnelProvider:
    """Execute a trusted provider through the versioned JSON process contract."""

    def __init__(self, manifestPath, dataPath):
        self._manifest = json.loads(manifestPath.read_text(encoding='utf-8'))
        self._root = manifestPath.parent
        self._logger = Logging.getLogger(__name__)
        self.id = self._manifest['id']

        if self._manifest['protocol_version'] != 1 or not re.fullmatch(r'[a-z][a-z0-9-]{0,39}', self.id):
            raise ValueError('Invalid tunnel provider manifest')

        self._dataPath = dataPath / self.id
        executable = self._root / self._manifest['executable']
        if sys.platform == 'win32' and not executable.suffix:
            executable = executable.with_suffix('.exe')

        self._cwd = self._root
        if executable.is_file():
            self._command = [str(executable), *self._manifest.get('arguments', [])]
        elif not getattr(sys, 'frozen', False) and self._manifest.get('source_module'):
            self._command = [sys.executable, '-m', self._manifest['source_module']]
            self._cwd = self._root.parents[1]
        else:
            raise ValueError(f'Tunnel provider executable is missing: {self.id}')

    @property
    def description(self):
        fields = self._manifest['fields']
        inputsPath = self._dataPath / 'Inputs.json'
        records = json.loads(inputsPath.read_text(encoding='utf-8')) if inputsPath.is_file() else []
        values = {record['field_id']: record['value'] for record in records}
        publicFields = [{**field, 'value': values.get(field['id'], '')} if field['type'] != 'password' else field
                        for field in fields]

        logFile = self._manifest.get('log_file')
        logPath = str(self._dataPath / logFile) if logFile else None

        return {'id': self.id, 'name': self._manifest['name'], 'description': self._manifest['description'],
                'fields': publicFields, 'logPath': logPath, 'translations': self._manifest.get('translations', {})}

    def _execute(self, operation, data):
        request = {'protocolVersion': 1, 'operation': operation, 'stateDirectory': str(self._dataPath), **data}
        options = {'creationflags': subprocess.CREATE_NO_WINDOW} if sys.platform == 'win32' else {}

        try:
            result = subprocess.run(self._command, input=json.dumps(request), encoding='utf-8',
                                    capture_output=True, cwd=self._cwd, timeout=180, **options)
            response = json.loads(result.stdout)
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            self._logger.warning('Provider %s failed: %s', self.id, type(error).__name__)
            raise ValueError(f'{self._manifest["name"]} could not complete the operation') from None

        if not isinstance(response, dict):
            raise ValueError('Invalid tunnel provider response')
        if result.returncode or response.get('error'):
            # Provider diagnostics may contain credentials. Only display the contract's redacted message.
            message = response.get('error') or 'Tunnel provider failed'
            if not isinstance(message, str):
                raise ValueError('Tunnel provider failed')

            secrets = [data.get('fields', {}).get(field['id']) for field in self._manifest['fields']
                       if field['type'] == 'password']
            for secret in secrets:
                if secret:
                    message = message.replace(secret, '[redacted]')

            raise ValueError(message[:400])

        return response

    def provision(self, fields, port, expectedPublicURL=None):
        if not isinstance(fields, dict):
            raise ValueError('Invalid provider fields')

        allowed = {field['id'] for field in self._manifest['fields']}
        if set(fields) - allowed or any(not isinstance(value, str) for value in fields.values()):
            raise ValueError('Invalid provider fields')

        result = self._execute('provision', {'fields': fields, 'gatewayPort': port,
                                              'expectedPublicURL': expectedPublicURL})
        if not isinstance(result.get('publicURL'), str) or type(result.get('gatewayPort')) is not int:
            raise ValueError('Invalid tunnel provider endpoint')

        settings = Settings(result['publicURL'], port=result['gatewayPort'])
        if settings.port != port or (expectedPublicURL and settings.publicURL != expectedPublicURL):
            raise ValueError('Provider returned an unexpected gateway endpoint')

        # Provider input defaults are non-secret and separate from gateway settings.
        values = [{'field_id': field['id'], 'value': fields[field['id']]} for field in self._manifest['fields']
                  if field['type'] != 'password' and field['id'] in fields]
        self._dataPath.mkdir(parents=True, exist_ok=True, mode=0o700)
        (self._dataPath / 'Inputs.json').write_text(json.dumps(values, indent=2), encoding='utf-8')

        return {'publicURL': settings.publicURL, 'gatewayPort': settings.port}

    def resume(self):
        if self._dataPath.is_dir():
            self._execute('resume', {})

    def remove(self):
        if self._dataPath.is_dir():
            self._execute('remove', {})


class TunnelProviders:
    """Discover locally installed provider manifests, independent of gateway routing."""

    @classmethod
    def defaultDirectory(cls):
        if getattr(sys, 'frozen', False):
            return Path(sys.executable).resolve().parent / 'providers'

        return Path(__file__).resolve().parents[2] / 'providers'

    def __init__(self, directory, providerDirectory=None):
        self._providers = {}
        root = Path(providerDirectory or self.defaultDirectory()).resolve()

        for manifest in sorted(root.glob('*/Provider.json')):
            provider = TunnelProvider(manifest, directory.path / 'providers')
            if provider.id in self._providers:
                raise ValueError('Duplicate tunnel provider ID')

            self._providers[provider.id] = provider

    @property
    def descriptions(self):
        return [provider.description for provider in self._providers.values()]

    def provision(self, providerID, fields, port, expectedPublicURL=None):
        if providerID not in self._providers:
            raise ValueError('Unknown tunnel provider')

        return self._providers[providerID].provision(fields, port, expectedPublicURL)

    def resumeAll(self):
        for provider in self._providers.values():
            provider.resume()

    def removeAll(self):
        for provider in self._providers.values():
            provider.remove()
