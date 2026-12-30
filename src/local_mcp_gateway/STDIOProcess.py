# SPDX-License-Identifier: Apache-2.0
import asyncio
import json
import os
import signal
from contextlib import ExitStack

from .Logging import Logging
from .WindowsJob import WindowsJob

class STDIOProcess:
    """One newline-framed JSON-RPC connection per initialized MCP client."""

    def __init__(self, responseLimit):
        self._limit = responseLimit
        self._process = None
        self._resources = ExitStack()
        self._logger = Logging.getLogger(__name__)

    async def start(self, profile):
        self._process = await asyncio.create_subprocess_exec(
            profile.command, *profile.args, env=profile.environment, start_new_session=os.name != 'nt',
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            limit=self._limit)

        if os.name == 'nt':
            job = self._resources.enter_context(WindowsJob())
            job.assign(self._process.pid)

    def _stopGroup(self):
        try:
            if os.name != 'nt':
                os.killpg(self._process.pid, signal.SIGKILL)
            elif self._process.returncode is None:
                self._process.kill()
        except ProcessLookupError as error:
            self._logger.debug('Local stdio process already exited: %s', type(error).__name__)

    async def close(self):
        if self._process is None:
            return

        self._process.stdin.close()
        try:
            await asyncio.wait_for(self._process.wait(), timeout=1)
        except TimeoutError as error:
            self._logger.debug('Stdio server did not stop on EOF: %s', type(error).__name__)
        finally:
            self._resources.close()
            self._stopGroup()
            await self._process.communicate()

    async def _write(self, message):
        frame = json.dumps(message, allow_nan=False, separators=(',', ':')).encode() + b'\n'
        self._process.stdin.write(frame)
        await self._process.stdin.drain()

    async def _read(self):
        frame = await self._process.stdout.readline()
        if not frame.endswith(b'\n') or len(frame) > self._limit:
            raise ValueError('Invalid stdio response frame')

        message = json.loads(frame.decode('utf-8'))
        if not isinstance(message, dict) or message.get('jsonrpc') != '2.0':
            raise ValueError('Invalid JSON-RPC response')

        return message

    async def exchange(self, message):
        await self._write(message)
        if 'id' not in message:
            return None

        while True:
            reply = await self._read()
            if 'method' in reply:
                if 'id' in reply:
                    await self._write({'jsonrpc': '2.0', 'id': reply['id'],
                                       'error': {'code': -32601, 'message': 'Client requests unavailable'}})
                continue

            if reply.get('id') != message['id'] or ('result' in reply) == ('error' in reply):
                raise ValueError('Unexpected stdio response')

            return reply
