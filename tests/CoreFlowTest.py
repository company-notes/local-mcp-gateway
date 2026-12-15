# SPDX-License-Identifier: Apache-2.0
import json

from tests.GatewayTestBase import GatewayTestBase


class CoreFlowTest(GatewayTestBase):
    def testRegisterAuthorizeAndRecover(self):
        """A user registers two MCP servers, authorizes tools and retains URLs across restarts."""
        first = self.startMCP('desktop', upstreamToken='local-desktop-secret')
        second = self.startSDKMCP('system')
        desktop, desktopToken = self.register('desktop', first, '--upstream-secret-file',
                                              str(self.directory / 'desktop.token'))
        system, systemToken = self.register('system', second)
        self.startGateway()

        payload = {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                   'params': {'protocolVersion': '2025-11-25', 'capabilities': {},
                              'clientInfo': {'name': 'scenario-client', 'version': '1.0'}}}
        with self.request('desktop', desktopToken, payload=payload) as response:
            self.assertEqual(response.status_code, 200, 'MCP initialization should succeed')
            self.assertEqual(response.json()['result']['serverInfo']['name'], 'desktop', 'Correct upstream identity')
            self.assertEqual(response.headers['Mcp-Session-Id'], 'fixture-session', 'Session header must survive')

        self.assertEqual(self.callTool('desktop', desktopToken), 'desktop', 'Desktop routes to its own endpoint')
        self.assertEqual(self.callSDKTool('system', systemToken), 'system', 'System routes to its own endpoint')
        with self.request('system', desktopToken, payload=payload) as response:
            self.assertEqual(response.status_code, 401, 'A desktop token must not authorize the system service')

        self.stopGateway()
        self.startGateway()

        moved = self.startSDKMCP('replacement')
        updated = json.loads(self.cli('update', 'system', moved))
        self.assertEqual(updated['public_url'], system['public_url'], 'Changing a port preserves the public URL')
        self.assertEqual(updated['service_id'], system['service_id'], 'Changing a port preserves the service identity')

        self.assertEqual(self.callSDKTool('system', systemToken), 'replacement', 'Live registry updates select the new port')
        self.assertEqual(self.callTool('desktop', desktopToken), 'desktop', 'Independent service survives the restart')
        self.assertEqual(len(json.loads(self.cli('list'))), 2, 'Registrations survive gateway restart')
