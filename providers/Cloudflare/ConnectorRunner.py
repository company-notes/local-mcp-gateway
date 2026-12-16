# SPDX-License-Identifier: Apache-2.0
"""Windowless Windows connector launcher with bounded log files."""
import argparse
import subprocess
import sys
from pathlib import Path

from local_mcp_gateway.Logging import Logging
from providers.Cloudflare.WindowsJob import WindowsJob


class ConnectorRunner:
    def __init__(self, logPath, command):
        self._command = command
        Logging.configure(logPath)
        self._logger = Logging.getLogger(__name__)

    def run(self):
        self._logger.info('Starting background connector')
        with WindowsJob() as job:
            with subprocess.Popen(self._command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace',
                                  creationflags=subprocess.CREATE_NO_WINDOW) as process:
                try:
                    job.assign(process.pid)
                except OSError:
                    process.kill()
                    process.wait()
                    raise

                try:
                    for line in process.stdout:
                        self._logger.info('%s', line.rstrip())

                    returnCode = process.wait()
                finally:
                    if process.poll() is None:
                        process.kill()
                        process.wait()

        self._logger.info('Connector exited with code %s', returnCode)
        return returnCode

    @classmethod
    def main(cls):
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('logPath', type=Path)
        parser.add_argument('command', nargs=argparse.REMAINDER)
        args = parser.parse_args()
        runner = cls(args.logPath, args.command)

        try:
            return runner.run()
        except (OSError, ValueError) as error:
            runner._logger.exception('Connector launcher failed: %s', type(error).__name__)
            return 1


if __name__ == '__main__':
    sys.exit(ConnectorRunner.main())
