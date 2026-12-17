# SPDX-License-Identifier: Apache-2.0
"""A harmless foreground process standing in for the external network connector."""
import argparse
import ctypes
import json
import os
import sys
import time
from pathlib import Path

from local_mcp_gateway.Logging import Logging


class ConnectorProcess:
    @classmethod
    def run(cls, tokenPath, markerPath, logPath=None):
        if not Path(tokenPath).read_text(encoding='utf-8').strip():
            raise ValueError('Missing fixture connector credential')

        console = bool(ctypes.windll.kernel32.GetConsoleWindow()) if sys.platform == 'win32' else False
        Logging.configure(logPath)
        Logging.getLogger(__name__).info('Connector fixture is running')

        marker = Path(markerPath)
        temporary = marker.with_suffix('.tmp')
        temporary.write_text(json.dumps({'console_attached': console, 'pid': os.getpid()}), encoding='utf-8')
        temporary.replace(marker)

        # Remain active until the native service manager stops the process.
        while True:
            time.sleep(1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tokenPath', type=Path)
    parser.add_argument('markerPath', type=Path)
    parser.add_argument('--logfile', type=Path, dest='logPath')
    args = parser.parse_args()

    ConnectorProcess.run(args.tokenPath, args.markerPath, args.logPath)
