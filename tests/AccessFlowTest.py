# SPDX-License-Identifier: Apache-2.0
from tests.GatewayTestBase import GatewayTestBase


class AccessFlowTest(GatewayTestBase):
    def testRotateDisableAndRetire(self):
        """A local administrator revokes remote access and retires a service."""
        endpoint = self.startMCP('desktop')
        entry, token = self.register('desktop', endpoint)
        self.startGateway()

        with self.request('desktop') as response:
            self.assertEqual(response.status_code, 401, 'Missing credentials must be rejected')

        replacement = self.cli('token-issue', 'desktop')
        with self.request('desktop', token) as response:
            self.assertEqual(response.status_code, 401, 'Rotating credentials invalidates the previous token')
        self.assertEqual(self.callTool('desktop', replacement), 'desktop', 'Replacement token should work')

        self.cli('disable', 'desktop')
        with self.request('desktop', replacement) as response:
            self.assertEqual(response.status_code, 503, 'Disabled services reject authorized calls')
        self.cli('enable', 'desktop')
        self.cli('token-revoke', 'desktop')
        with self.request('desktop', replacement) as response:
            self.assertEqual(response.status_code, 401, 'Revoked credentials must be rejected')

        self.cli('unregister', 'desktop')
        self.cli('register', 'desktop', endpoint, expected=1)
        with self.request('desktop', replacement) as response:
            self.assertEqual(response.status_code, 404, 'Retired service is no longer routed')

    def testProtectLocalBoundary(self):
        """An administrator can only publish loopback endpoints, reachable only through the public host."""
        self.cli('register', 'invalid', 'http://example.com:3000/mcp', expected=1)
        endpoint = self.startMCP('desktop')
        entry, token = self.register('desktop', endpoint)
        self.startGateway()

        with self.request('desktop', token, headers={'Host': 'untrusted.example'}) as response:
            self.assertEqual(response.status_code, 400, 'Unexpected public host is rejected')
        self.assertEqual(self.callTool('desktop', token), 'desktop', 'Valid requests remain usable')

    def testCloudClientSendsItsOwnOrigin(self):
        """A cloud AI connector that sends its own web Origin reaches a protected loopback MCP with its token."""
        endpoint = self.startSDKMCP('system')
        entry, token = self.register('system', endpoint)
        self.startGateway()
        clientOrigin = {'Origin': 'https://assistant.example'}

        with self.request('system', headers=clientOrigin) as response:
            self.assertEqual(response.status_code, 401, 'An origin never replaces the credential')

        self.assertEqual(self.callSDKTool('system', token, clientOrigin), 'system',
                         'The token authorizes the call and the loopback MCP never sees the external origin')
