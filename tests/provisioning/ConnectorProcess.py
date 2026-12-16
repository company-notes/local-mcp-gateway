# SPDX-License-Identifier: Apache-2.0
"""A harmless foreground process standing in for the external network connector."""
import ctypes
import json
import sys
import time
from pathlib import Path


class ConnectorProcess:
    @classmethod
    def run(cls, tokenPath, markerPath):
        if not Path(tokenPath).read_text(encoding='utf-8').strip():
            raise ValueError('Missing fixture connector credential')

        console = bool(ctypes.windll.kernel32.GetConsoleWindow()) if sys.platform == 'win32' else False
        print('Connector fixture is running', flush=True)
        Path(markerPath).write_text(json.dumps({'console_attached': console}), encoding='utf-8')
        # Remain active until the native service manager stops the process.
        while True:
            time.sleep(1)


if __name__ == '__main__':
    ConnectorProcess.run(*sys.argv[1:])
