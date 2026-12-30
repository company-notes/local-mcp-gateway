# SPDX-License-Identifier: Apache-2.0
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

@dataclass(frozen=True)
class STDIOProfile:
    """Only a local operator can supply the executable and its arguments."""
    command: str
    args: tuple
    overrides: dict = field(repr=False)

    _PREFIX = 'stdio:'
    MANAGED = _PREFIX + '@local'
    _INHERITED = ('PATH', 'HOME', 'USER', 'LOGNAME', 'LANG', 'TMPDIR', 'TEMP', 'TMP', 'SYSTEMROOT',
                  'USERPROFILE', 'LOCALAPPDATA', 'APPDATA', 'XDG_RUNTIME_DIR', 'DBUS_SESSION_BUS_ADDRESS')

    @classmethod
    def matches(cls, endpoint):
        if not isinstance(endpoint, str):
            raise ValueError('Expected an endpoint string')

        return endpoint.startswith(cls._PREFIX)

    @classmethod
    def parse(cls, data, previous=None):
        if not isinstance(data, dict) or data.keys() - {'command', 'args', 'env'}:
            raise ValueError('Expected a stdio profile with command, args and env')

        command = data.get('command')
        if not isinstance(command, str) or not Path(command).is_absolute() or not Path(command).is_file():
            raise ValueError('Use an absolute path to a local executable')

        if not os.access(command, os.X_OK):
            raise ValueError('The gateway user needs permission to execute this program')
        if os.name == 'nt' and Path(command).suffix.lower() in ('.bat', '.cmd'):
            raise ValueError('Use an executable instead of a batch script')

        args = data.get('args', [])
        if not isinstance(args, list) or any(not isinstance(arg, str) or '\0' in arg for arg in args):
            raise ValueError('Expected an array of argument strings')

        env = data.get('env', {})
        if not isinstance(env, dict):
            raise ValueError('Expected environment variables')

        if previous:
            saved = json.loads(previous)['env']
            env = {key: saved.get(key) if value is None else value for key, value in env.items()}

        if any(not key or '=' in key or '\0' in key or
               not isinstance(value, str) or '\0' in value for key, value in env.items()):
            raise ValueError('Expected environment variable names and string values')

        return cls(command, tuple(args), env)

    @classmethod
    def load(cls, directory, endpoint):
        name = endpoint.removeprefix(cls._PREFIX)
        if not re.fullmatch('[a-z0-9][a-z0-9-]{0,62}', name):
            raise ValueError('Expected stdio: followed by a local profile name')

        path = directory / 'stdio' / (name + '.json')
        if not path.is_file() or path.is_symlink():
            raise ValueError('Missing or invalid local stdio profile')

        return cls.parse(json.loads(path.read_text(encoding='utf-8')))

    @classmethod
    def editorData(cls, stored):
        data = json.loads(stored)
        return {'command': data['command'], 'args': data['args'], 'variables': list(data['env'])}

    @property
    def environment(self):
        inherited = {key: os.environ[key] for key in self._INHERITED if key in os.environ}
        return inherited | self.overrides

    def serialize(self):
        return json.dumps({'command': self.command, 'args': self.args, 'env': self.overrides}, sort_keys=True)
