# SPDX-License-Identifier: Apache-2.0
import psutil

from tests.GatewayTestBase import GatewayTestBase

class STDIOFlowTest(GatewayTestBase):
    def setUp(self):
        super().setUp()
        self.profile, self.marker = self.createSTDIOProfile('mail')

    def testAuthorizedSDKSession(self):
        entry, token = self.register('mail', 'stdio:mail')
        self.assertEqual(entry['upstream_endpoint'], 'stdio:mail')
        self.startGateway()

        with self.request('mail', payload={}) as response:
            self.assertEqual(response.status_code, 401)

        self.assertFalse(self.marker.exists(), 'Unauthorized traffic must not launch a local program')

        self.assertEqual(self.callSDKTool('mail', token), 'mail server')

        pid = int(self.marker.read_text(encoding='utf-8'))
        self.assertFalse(psutil.pid_exists(pid), 'SDK session deletion must reap its child')

        with self.request('mail', token, headers={'Mcp-Session-Id': 'unknown'}, payload={
                'jsonrpc': '2.0', 'id': 2, 'method': 'ping'}) as response:
            self.assertEqual(response.status_code, 404)

    def testProfileBoundary(self):
        self.cli('register', 'mail', 'stdio:../mail', expected=1)
        self.cli('register', 'mail', 'stdio:mail', '--upstream-secret-file', str(self.profile), expected=1)

        self.register('mail', 'stdio:mail')
        self.cli('route-publish', 'mail', 'public', expected=1)

        self.cli('update', 'mail', 'http://127.0.0.1:8765/mcp')
        self.cli('route-publish', 'mail', 'public')
        self.cli('update', 'mail', 'stdio:mail', expected=1)

        self.profile.write_text('{"command":"relative"}', encoding='utf-8')
        self.cli('register', 'another', 'stdio:mail', expected=1)

    def testSessionIsolationAndRecovery(self):
        _mail, token = self.register('mail', 'stdio:mail')
        _other, otherToken = self.register('other', 'stdio:mail')
        self.startGateway()

        payload = self.initializationRequest()
        with self.request('mail', token, payload=payload) as response:
            self.assertEqual(response.status_code, 200)
            headers = {'Mcp-Session-Id': response.headers['Mcp-Session-Id']}

        with self.request('other', otherToken, method='DELETE', headers=headers) as response:
            self.assertEqual(response.status_code, 404)

        child = psutil.Process(int(self.marker.read_text(encoding='utf-8')))
        child.kill()
        child.wait(timeout=5)

        ping = {'jsonrpc': '2.0', 'id': 2, 'method': 'ping'}
        with self.request('mail', token, payload=ping, headers=headers) as response:
            self.assertEqual(response.status_code, 502)

        with self.request('mail', token, payload=ping, headers=headers) as response:
            self.assertEqual(response.status_code, 404)

        self.assertEqual(self.callSDKTool('mail', token), 'mail server', 'New sessions recover without replay')
