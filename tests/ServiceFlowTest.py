# SPDX-License-Identifier: Apache-2.0
import os

from local_mcp_gateway.ServiceManager import ServiceManager
from local_mcp_gateway.Settings import DataDirectory
from tests.GatewayTestBase import GatewayTestBase


class ServiceFlowTest(GatewayTestBase):
    def testInstalledServiceLifecycle(self):
        """Install a background gateway, call a registered tool, and remove the service."""
        if os.environ.get('LOCAL_MCP_GATEWAY_TEST_SERVICE') != '1':
            self.skipTest('Enable explicitly under an isolated OS user with a native service manager')

        manager = ServiceManager.create(DataDirectory(self.dataDir))
        self.assertFalse(manager.installed, 'Use an isolated OS user without an existing gateway service')

        endpoint = self.startMCP('desktop')
        _entry, token = self.register('desktop', endpoint)

        self.addCleanup(self.cli, 'service', 'uninstall')
        self.cli('service', 'install')

        self._waitHTTP(self.baseURL + '/unknown/mcp', None, self.dataDir / 'gateway.log', {'Host': self.HOST})
        self.assertEqual(self.callTool('desktop', token), 'desktop', 'Background service accepts authorized calls')

        self.cli('service', 'uninstall')
        self.assertGatewayStopped()
