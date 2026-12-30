# SPDX-License-Identifier: Apache-2.0
import asyncio
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import httpx
import psutil
import requests
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from local_mcp_gateway.Logging import Logging


class GatewayTestBase(unittest.TestCase):
    HOST = 'mcp-test.example.com'
    configureOnSetup = True

    @classmethod
    def allocatePort(cls):
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            return listener.getsockname()[1]

    @classmethod
    def initializationRequest(cls):
        return {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                'params': {'protocolVersion': '2025-11-25', 'capabilities': {},
                           'clientInfo': {'name': 'scenario-client', 'version': '1.0'}}}

    def setUp(self):
        self._logger = Logging.getLogger(__name__)
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.directory = Path(self._temp.name)
        self.dataDir = self.directory / 'gateway'
        self.port = self.allocatePort()
        self.publicURL = f'https://{self.HOST}'
        self.baseURL = f'http://127.0.0.1:{self.port}'
        self._gateway = None
        self._processes = []
        self._descendants = []
        self.addCleanup(self._stopProcesses)

        binary = os.environ.get('LOCAL_MCP_GATEWAY_TEST_BINARY')
        self._command = [binary] if binary else [sys.executable, '-m', 'local_mcp_gateway.CLI']
        self.environment = os.environ.copy()
        if self.configureOnSetup:
            self.cli('configure', '--public-url', self.publicURL, '--port', str(self.port), *self.configurationArgs())

    def configurationArgs(self):
        return []

    def cli(self, *args, expected=0):
        result = subprocess.run([*self._command, '--data-dir', str(self.dataDir), *args],
                                capture_output=True, text=True, timeout=30, env=self.environment)
        self.assertEqual(result.returncode, expected, f'CLI {args[0]}: {result.stderr}')
        return result.stdout.strip()

    def _spawn(self, command, name):
        outputPath = self.directory / f'{name}.log'
        output = outputPath.open('w', encoding='utf-8')
        try:
            process = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT, env=self.environment)
        finally:
            output.close()

        self._processes.append(process)
        return process, outputPath

    def _waitHTTP(self, url, process, logPath, headers=None, verify=True):
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if process is not None:
                self.assertIsNone(process.poll(), f'Process exited: {logPath.read_text(encoding="utf-8")}')

            try:
                with requests.get(url, headers=headers, timeout=0.5, verify=verify) as response:
                    return response.status_code
            except requests.ConnectionError as error:
                self._logger.debug('Waiting for HTTP readiness: %s', type(error).__name__)
            except requests.Timeout as error:
                self._logger.debug('Waiting for HTTP readiness: %s', type(error).__name__)

            time.sleep(0.05)

        log = logPath.read_text(encoding='utf-8') if logPath.exists() else 'No runtime log'
        self.fail(f'HTTP endpoint did not become ready: {log}')

    def _stopProcess(self, process):
        if process.poll() is not None:
            return

        try:
            self._descendants.extend(psutil.Process(process.pid).children(recursive=True))
        except psutil.NoSuchProcess as error:
            self._logger.debug('Process exited before descendant inspection: %s', type(error).__name__)

        process.terminate()
        try:
            process.wait(timeout=8)
        except subprocess.TimeoutExpired as error:
            self._logger.warning('Process did not terminate: %s', type(error).__name__)
            process.kill()
            process.wait(timeout=5)

    def _stopProcesses(self):
        for process in reversed(self._processes):
            self._stopProcess(process)

        for descendant in self._descendants:
            if not descendant.is_running():
                continue
            try:
                descendant.kill()
            except psutil.NoSuchProcess as error:
                self._logger.debug('Descendant already stopped: %s', type(error).__name__)

        _gone, alive = psutil.wait_procs(self._descendants, timeout=8)
        self.assertFalse(alive, 'Test subprocess descendants must terminate')

    def startGateway(self):
        self._gateway, logPath = self._spawn([*self._command, '--data-dir', str(self.dataDir), 'start'],
                                             'gateway-process')
        self._waitHTTP(self.baseURL + '/unknown/mcp', self._gateway, logPath, {'Host': self.HOST})

    def stopGateway(self):
        self._stopProcess(self._gateway)
        self.assertGatewayStopped()

    def assertGatewayStopped(self):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            with socket.socket() as listener:
                listener.settimeout(0.2)
                if listener.connect_ex(('127.0.0.1', self.port)) != 0:
                    return
            time.sleep(0.05)

        self.fail('Stopping the gateway must release the listening port; a packaged child may still be running')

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

    @property
    def sdkFixture(self):
        return Path(__file__).parent / 'fixtures' / 'SDKServer.py'

    def createSTDIOProfile(self, name):
        directory = self.dataDir / 'stdio'
        directory.mkdir(exist_ok=True)
        profile = directory / (name + '.json')
        marker = self.directory / (name + '.pid')

        config = {'command': sys.executable, 'env': {'PYTHONPATH': os.environ.get('PYTHONPATH', '')},
                  'args': [str(self.sdkFixture), '0', name + ' server', str(marker)]}
        profile.write_text(json.dumps(config), encoding='utf-8')
        return profile, marker

    def startSDKMCP(self, name):
        port = self.allocatePort()
        process, logPath = self._spawn([sys.executable, str(self.sdkFixture), str(port), name], name)
        endpoint = f'http://127.0.0.1:{port}/mcp/'

        self._waitHTTP(endpoint, process, logPath)
        return endpoint

    async def _callSDKTool(self, name, token, extraHeaders):
        headers = {'Host': self.HOST, 'Authorization': f'Bearer {token}', **extraHeaders}
        async with httpx.AsyncClient(headers=headers, timeout=10, trust_env=False) as client:
            async with streamable_http_client(f'{self.baseURL}/{name}/mcp', http_client=client) as (reader, writer, _sessionID):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    result = await session.call_tool('identify', {})
                    self.assertFalse(result.isError, 'MCP SDK tool call should succeed')
                    return result.content[0].text

    def callSDKTool(self, name, token, headers=None):
        return asyncio.run(self._callSDKTool(name, token, headers or {}))

    def releaseStream(self, endpoint):
        response = requests.post(endpoint.removesuffix('/mcp/') + '/release', timeout=5)
        self.assertEqual(response.status_code, 204, 'Release the upstream event stream')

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

    def requestPublic(self, name, path, method='GET', headers=None, **kwargs):
        return requests.request(method, f'{self.baseURL}/{name}/{path}', headers={'Host': self.HOST, **(headers or {})},
                                timeout=10, **kwargs)

    def callTool(self, name, token):
        payload = {'jsonrpc': '2.0', 'id': 7, 'method': 'tools/call',
                   'params': {'name': 'identify', 'arguments': {}}}
        with self.request(name, token, payload=payload) as response:
            self.assertEqual(response.status_code, 200, 'Authorized tool call should succeed')
            return response.json()['result']['content'][0]['text']
