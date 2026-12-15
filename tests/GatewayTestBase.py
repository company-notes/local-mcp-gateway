# SPDX-License-Identifier: Apache-2.0
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import requests


class GatewayTestBase(unittest.TestCase):
    HOST = 'mcp-test.example.com'

    @classmethod
    def allocatePort(cls):
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            return listener.getsockname()[1]

    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.directory = Path(self._temp.name)
        self.dataDir = self.directory / 'gateway'
        self.port = self.allocatePort()
        self.publicURL = f'https://{self.HOST}'
        self.baseURL = f'http://127.0.0.1:{self.port}'
        self._gateway = None
        self._processes = []
        self.addCleanup(self._stopProcesses)

        binary = os.environ.get('LOCAL_MCP_GATEWAY_TEST_BINARY')
        self._command = [binary] if binary else [sys.executable, '-m', 'local_mcp_gateway.CLI']
        self.cli('configure', '--public-url', self.publicURL, '--port', str(self.port))

    def cli(self, *args, expected=0):
        result = subprocess.run([*self._command, '--data-dir', str(self.dataDir), *args],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, expected, f'CLI {args[0]}: {result.stderr}')
        return result.stdout.strip()

    def _spawn(self, command, name):
        outputPath = self.directory / f'{name}.log'
        output = outputPath.open('w', encoding='utf-8')
        try:
            process = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT)
        finally:
            output.close()

        self._processes.append(process)
        return process, outputPath

    def _waitHTTP(self, url, process, logPath, headers=None):
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            self.assertIsNone(process.poll(), f'Process exited: {logPath.read_text(encoding="utf-8")}')
            try:
                with requests.get(url, headers=headers, timeout=0.5) as response:
                    return response.status_code
            except requests.ConnectionError as error:
                self._logger().debug('Waiting for HTTP readiness: %s', type(error).__name__)
            except requests.Timeout as error:
                self._logger().debug('Waiting for HTTP readiness: %s', type(error).__name__)

            time.sleep(0.05)

        self.fail(f'HTTP endpoint did not become ready: {logPath.read_text(encoding="utf-8")}')

    def _logger(self):
        from logging import getLogger
        return getLogger(__name__)

    def _stopProcess(self, process):
        if process.poll() is not None:
            return

        process.terminate()
        try:
            process.wait(timeout=8)
        except subprocess.TimeoutExpired as error:
            self._logger().warning('Process did not terminate: %s', type(error).__name__)
            process.kill()
            process.wait(timeout=5)

    def _stopProcesses(self):
        for process in reversed(self._processes):
            self._stopProcess(process)

    def startGateway(self):
        self._gateway, logPath = self._spawn([*self._command, '--data-dir', str(self.dataDir), 'start'],
                                             'gateway-process')
        self._waitHTTP(self.baseURL + '/unknown/mcp', self._gateway, logPath, {'Host': self.HOST})

    def stopGateway(self):
        self._stopProcess(self._gateway)

    def startMCP(self, name, upstreamToken=None):
        port = self.allocatePort()
        fixture = Path(__file__).parent / 'fixtures' / 'MCPServer.py'
        command = [sys.executable, str(fixture), str(port), name]
        if upstreamToken is not None:
            secretPath = self.directory / f'{name}.token'
            secretPath.write_text(upstreamToken, encoding='utf-8')
            secretPath.chmod(0o600)
            command.append(str(secretPath))

        process, logPath = self._spawn(command, name)
        self._waitHTTP(f'http://127.0.0.1:{port}/health', process, logPath)
        return f'http://127.0.0.1:{port}/mcp/'

    def register(self, name, endpoint, *options):
        entry = json.loads(self.cli('register', name, endpoint, *options))
        token = self.cli('token-issue', name)
        return entry, token

    def request(self, name, token=None, method='POST', payload=None, headers=None, **kwargs):
        requestHeaders = {'Host': self.HOST, 'Accept': 'application/json, text/event-stream'}
        if token is not None:
            requestHeaders['Authorization'] = f'Bearer {token}'
        if headers:
            requestHeaders.update(headers)

        return requests.request(method, f'{self.baseURL}/{name}/mcp', json=payload, headers=requestHeaders,
                                timeout=10, **kwargs)

    def callTool(self, name, token):
        payload = {'jsonrpc': '2.0', 'id': 7, 'method': 'tools/call',
                   'params': {'name': 'identify', 'arguments': {}}}
        with self.request(name, token, payload=payload) as response:
            self.assertEqual(response.status_code, 200, 'Authorized tool call should succeed')
            return response.json()['result']['content'][0]['text']
