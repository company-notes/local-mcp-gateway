# SPDX-License-Identifier: Apache-2.0
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class STDIOProfile:
    """Only a local operator can supply the executable and its arguments."""
    command: str
    args: tuple
    environment: dict

    _PREFIX = 'stdio:'
    _INHERITED = ('PATH', 'HOME', 'USER', 'LOGNAME', 'LANG', 'TMPDIR', 'TEMP', 'TMP', 'SYSTEMROOT',
                  'USERPROFILE', 'LOCALAPPDATA', 'APPDATA', 'XDG_RUNTIME_DIR', 'DBUS_SESSION_BUS_ADDRESS')

    @classmethod
    def matches(cls, endpoint):
        if not isinstance(endpoint, str):
            raise ValueError('Expected an endpoint string')

        return endpoint.startswith(cls._PREFIX)

    @classmethod
    def load(cls, directory, endpoint):
        name = endpoint.removeprefix(cls._PREFIX)
        if not re.fullmatch('[a-z0-9][a-z0-9-]{0,62}', name):
            raise ValueError('Expected stdio: followed by a local profile name')

        path = directory / 'stdio' / (name + '.json')
        if not path.is_file() or path.is_symlink():
            raise ValueError('Missing or invalid local stdio profile')

        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, dict) or data.keys() - {'command', 'args', 'env'}:
            raise ValueError('Expected a stdio profile with command, args and env')

        command = data.get('command')
        if not isinstance(command, str) or not Path(command).is_absolute() or not Path(command).is_file():
            raise ValueError('Use an absolute path to a local executable')
        if os.name == 'nt' and Path(command).suffix.lower() in ('.bat', '.cmd'):
            raise ValueError('Use an executable instead of a batch script')

        args = data.get('args', [])
        if not isinstance(args, list) or any(not isinstance(arg, str) or '\0' in arg for arg in args):
            raise ValueError('Expected an array of argument strings')

        env = data.get('env', {})
        if not isinstance(env, dict) or any(not key or '=' in key or '\0' in key or
                                            not isinstance(value, str) or '\0' in value for key, value in env.items()):
            raise ValueError('Expected environment variable names and string values')

        inherited = {key: os.environ[key] for key in cls._INHERITED if key in os.environ}
        return cls(command, tuple(args), inherited | env)
