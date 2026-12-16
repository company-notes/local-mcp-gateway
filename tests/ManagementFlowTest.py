# SPDX-License-Identifier: Apache-2.0
import json
import os
import sys

from selenium import webdriver
from selenium.webdriver.chrome.options import Options

from tests.ManagementPage import ManagementPage
from tests.ManagementTestBase import ManagementTestBase


class ManagementFlowTest(ManagementTestBase):
    def setUp(self):
        if os.environ.get('LOCAL_MCP_GATEWAY_TEST_BROWSER') != '1':
            self.skipTest('Enable the real browser scenario on a machine with Chrome installed')

        super().setUp()
        options = Options()
        options.add_argument('--headless=new')
        options.add_argument('--no-sandbox')
        options.add_argument('--window-size=1440,1000')
        browser = webdriver.Chrome(options=options)
        self.addCleanup(browser.quit)
        self.page = ManagementPage(browser)

    def testConfigureRegisterAuthorizeAndRemove(self):
        """An installed user manages MCPs in a real browser without using CLI commands."""
        endpoint = self.startMCP('desktop', upstreamToken='local-desktop-secret')
        other = self.startSDKMCP('system')
        self.page.open(self.managementURL, self.key)
        self.page.configure(self.publicURL, self.port)
        self.page.register('desktop', endpoint, str(self.directory / 'desktop.token'))
        self.page.register('system', other)

        self.page.waitForText('services', self.publicURL + '/desktop/mcp')
        token = self.page.issueToken('desktop')
        self.assertTrue(token.startswith('lmg_'), 'Browser issues a service credential')
        self.page.click('closeToken')
        systemToken = self.page.issueToken('system')
        self.page.click('closeToken')

        installedService = sys.platform == 'win32' and os.environ.get('LOCAL_MCP_GATEWAY_TEST_SERVICE') == '1'
        if installedService:
            self.addCleanup(self.cli, 'service', 'uninstall')
            self.page.click('installService')
            self.page.waitForText('gatewayStatus', 'Background service installed')
            self._waitHTTP(self.baseURL + '/unknown/mcp', None, self.dataDir / 'gateway.log', {'Host': self.HOST})
        else:
            self.startGateway()

        self.assertEqual(self.callTool('desktop', token), 'desktop', 'Gateway forwards the local credential')
        self.assertEqual(self.callSDKTool('system', systemToken), 'system', 'Independent SDK MCP remains available')

        replacement = self.startSDKMCP('replacement')
        self.page.updateEndpoint('system', replacement)
        self.assertEqual(self.callSDKTool('system', systemToken), 'replacement', 'Editing retains the service credential')
        self.page.waitForText('services', self.publicURL + '/system/mcp')

        self.page.serviceAction('desktop', 'Disable')
        self.page.waitForText('services', 'Disabled')
        with self.request('desktop', token) as response:
            self.assertEqual(response.status_code, 503, 'Browser disables remote access')

        self.page.serviceAction('desktop', 'Unregister', confirm=True)
        self.page.waitForText('serviceCount', '(1)')
        self.assertEqual([entry['name'] for entry in json.loads(self.cli('list'))], ['system'],
                         'CLI and browser share the persisted registry')

        self.page.serviceAction('system', 'Revoke token', confirm=True)
        self.page.waitForText('notice', 'Changes saved.')
        with self.request('system', systemToken) as response:
            self.assertEqual(response.status_code, 401, 'Browser revokes the remote token')

        if installedService:
            self.page.click('uninstallService')
            self.page.confirm()
            self.page.waitForText('gatewayStatus', 'Background service not installed')
            self.assertGatewayStopped()
