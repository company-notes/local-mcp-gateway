# SPDX-License-Identifier: Apache-2.0
import json
import os
import sys
import time
from pathlib import Path

import psutil

from tests.ManagementTestBase import ManagementBrowserTestBase
from tests.provisioning.CloudflareFixture import CloudflareFixture


class TunnelProvisioningFlowTest(ManagementBrowserTestBase):
    HOST = 'mcp-browser-device.example.com'

    def managementOptions(self):
        self.api = CloudflareFixture()
        self.addCleanup(self.api.close)
        root = Path(__file__).resolve().parents[1]
        providerDirectory = self.directory / 'plugins'
        plugin = providerDirectory / 'Cloudflare'
        plugin.mkdir(parents=True)
        manifest = json.loads((root / 'providers' / 'Cloudflare' / 'Provider.json').read_text(encoding='utf-8'))
        manifest.update({'executable': sys.executable, 'arguments': ['-m', 'tests.provisioning.RunProvider']})
        (plugin / 'Provider.json').write_text(json.dumps(manifest), encoding='utf-8')

        self.providerDirectory = providerDirectory
        self.addCleanup(self.cli, 'providers', 'remove', '--providers-dir', str(providerDirectory))
        self.environment['TEST_CLOUDFLARE_API_URL'] = self.api.url
        self.environment['PYTHONPATH'] = str(root) + os.pathsep + self.environment.get('PYTHONPATH', '')
        return ['--providers-dir', str(providerDirectory)]

    def waitForConnector(self, marker, content=None):
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if marker.is_file() and (content is None or content in marker.read_text(encoding='utf-8')):
                return
            time.sleep(0.1)

        self.fail('The connector must be installed and started')

    def testProvisionAndUseRegisteredMCP(self):
        """A fresh installation publishes a stable endpoint from the browser and uses an MCP."""
        endpoint = self.startSDKMCP('system')
        self.page.open(self.managementURL, self.key)

        installedService = sys.platform == 'win32' and os.environ.get('LOCAL_MCP_GATEWAY_TEST_SERVICE') == '1'
        if installedService:
            self.addCleanup(self.cli, 'service', 'uninstall')

        occupiedPort = int(endpoint.split(':')[-1].split('/')[0])
        self.page.provision(self.api.ZONE, self.api.API_TOKEN, 'browser-device', occupiedPort, False, success=False)
        self.assertFalse((self.dataDir / 'config.json').exists(), 'An occupied data port leaves gateway setup unchanged')
        self.assertEqual(len(self.api.tunnels), 0, 'An occupied port is rejected before cloud provisioning')

        self.page.provision(self.api.ZONE, 'invalid-test-token', 'browser-device', self.port, False, success=False)
        self.assertFalse((self.dataDir / 'config.json').exists(), 'A rejected credential leaves gateway setup unchanged')
        self.assertEqual(len(self.api.tunnels), 0, 'An unauthorized request creates no cloud resources')

        self.page.provision(self.api.ZONE, self.api.API_TOKEN, 'browser-device', self.port, installedService)
        self.page.waitForText('publicAddress', self.publicURL)
        self.page.waitForText('tunnelResult', self.publicURL)

        configuration = json.loads((self.dataDir / 'config.json').read_text())
        self.assertEqual(configuration['public_url'], self.publicURL, 'The returned origin is saved automatically')
        self.assertEqual(configuration['port'], self.port, 'Tunnel and gateway share the selected data port')

        self.assertEqual(len(self.api.tunnels), 1, 'One named tunnel belongs to this device')
        self.assertEqual(len(self.api.records), 1, 'The stable public hostname is provisioned')

        self.assertNotIn(self.api.API_TOKEN, json.dumps(configuration), 'The management token is not persisted')
        stateDirectory = self.dataDir / 'providers' / 'cloudflare'
        marker = stateDirectory / 'ConnectorInstalled'
        self.waitForConnector(marker)

        if installedService:
            self.assertFalse(json.loads(marker.read_text())['console_attached'],
                             'The background connector must not attach to a console window')
            logPath = stateDirectory / 'Connector.log'
            self.waitForConnector(logPath, 'Connector fixture is running')
            self.assertTrue(logPath.is_file(), 'Connector output must be logged')

        self.assertNotIn(self.api.API_TOKEN, (stateDirectory / 'Inputs.json').read_text(), 'The provider defaults omit passwords')

        writes = list(self.api.writes)
        self.page.provision(self.api.ZONE, self.api.API_TOKEN, 'browser-device', self.port, False)
        self.assertEqual(self.api.writes, writes, 'Reconciliation preserves existing cloud resources')
        self.assertEqual(len(self.api.tunnels), 1, 'A repeated browser action retains one tunnel')

        self.page.register('system', endpoint)
        token = self.page.issueToken('system')

        if installedService:
            self._waitHTTP(self.baseURL + '/unknown/mcp', None, self.dataDir / 'gateway.log', {'Host': self.HOST})
        else:
            self.startGateway()

        self.assertEqual(self.callSDKTool('system', token), 'system', 'The configured gateway proxies a real MCP SDK call')

        if installedService:
            process = psutil.Process(json.loads(marker.read_text())['pid'])
            self.cli('providers', 'remove', '--providers-dir', str(self.providerDirectory))
            process.wait(timeout=15)
            self.assertFalse(process.is_running(), 'Removing the native task also stops its connector child')
