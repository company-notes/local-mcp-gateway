# SPDX-License-Identifier: Apache-2.0
import json
import os
import sys

from tests.ManagementTestBase import ManagementBrowserTestBase
from tests.fixtures.MCPServer import MCPServer


class ManagementFlowTest(ManagementBrowserTestBase):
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

        installedService = os.environ.get('LOCAL_MCP_GATEWAY_TEST_SERVICE') == '1'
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

    def testManageSTDIOInBrowser(self):
        self.page.open(self.managementURL, self.key)
        self.page.configure(self.publicURL, self.port)

        args = [str(self.sdkFixture), '0', 'first server', str(self.directory / 'mail.pid')]
        self.page.registerSTDIO('mail', sys.executable, args, {'PYTHONPATH': os.environ.get('PYTHONPATH', '')})

        self.assertFalse((self.dataDir / 'stdio').exists(), 'Registration needs no profile file')

        token = self.page.issueToken('mail')
        self.page.click('closeToken')
        self.startGateway()
        self.assertEqual(self.callSDKTool('mail', token), 'first server')

        self.page.reload()
        self.page.serviceAction('mail', 'Edit')
        self.assertEqual(self.page.visible('stdioCommand').get_attribute('value'), sys.executable)
        self.page.editArgument(2, 'edited server')
        self.page.saveRegistration('mail')

        self.assertEqual(self.callSDKTool('mail', token), 'edited server')

        self.page.serviceAction('mail', 'Unregister', confirm=True)
        self.page.waitForText('serviceCount', '(0)')
        self.assertEqual(json.loads(self.cli('list')), [])

    def testRegisterSTDIOProfile(self):
        self.createSTDIOProfile('mail')
        self.page.open(self.managementURL, self.key)
        self.page.configure(self.publicURL, self.port)
        self.page.register('mail', 'stdio:mail')
        self.page.waitForText('services', 'stdio:mail')

        token = self.page.issueToken('mail')
        self.startGateway()

        self.assertEqual(self.callSDKTool('mail', token), 'mail server')

    def testPublishAPIPathForHookWithoutCredential(self):
        """A user publishes one API path of a registered service for a hook that holds no credential."""
        endpoint = self.startMCP('desktop', upstreamToken='local-desktop-secret')
        self.page.open(self.managementURL, self.key)
        self.page.configure(self.publicURL, self.port)
        self.page.register('desktop', endpoint, str(self.directory / 'desktop.token'))
        self.startGateway()

        self.page.publishPath('desktop', 'v1/signal', '/api/signal', 30)
        publicURL = self.publicURL + '/desktop/v1/signal'
        self.page.waitForText('services', publicURL)
        self.assertEqual(json.loads(self.cli('list'))[0]['public_routes'],
                         [{'path': 'v1/signal', 'public_url': publicURL, 'upstream_path': '/api/signal',
                           'requests_per_minute': 30}], 'The browser and CLI share published paths')

        with self.requestPublic('desktop', 'v1/signal') as response:
            self.assertEqual(response.json()['signal'], MCPServer.SIGNAL,
                             'The hook reaches the service without a credential')

        self.page.routeAction('desktop', 'v1/signal', 'Unpublish', confirm=True)
        self.page.waitForText('notice', 'Changes saved.')
        with self.requestPublic('desktop', 'v1/signal') as response:
            self.assertEqual(response.status_code, 404, 'The browser closes the published path')

    def testUnicodeDisplayNameAndHeaderConfiguration(self):
        """A user registers a Chinese name, copies connection details and renames the service."""
        endpoint = self.startMCP('desktop')
        self.page.open(self.managementURL, self.key)
        self.page.configure(self.publicURL, self.port)
        self.page.register('', endpoint, displayName='本機干擾')
        entry = json.loads(self.cli('list'))[0]
        slug = entry['name']

        self.assertEqual(entry['display_name'], '本機干擾', 'The registry preserves the Unicode label')
        self.assertRegex(slug, r'^mcp-[a-f0-9]{16}$', 'A stable slug is allocated automatically')
        self.page.waitForText('services', entry['public_url'])

        token = self.page.issueToken('本機干擾')
        self.assertEqual(self.page.issuedFieldCount, 2, 'Only the public URL and raw token are displayed')
        connection = self.page.issuedConnection()

        self.assertEqual(connection['url'], entry['public_url'], 'Copy URL provides the public URL')
        self.assertEqual(connection['token'], token, 'Copy token provides the original credential')
        self.assertEqual(connection['key'], 'Authorization', 'The HTTP header key is ready to copy')
        self.assertEqual(connection['value'], 'Bearer ' + token, 'The HTTP header value includes the Bearer prefix')
        self.assertEqual(connection['header'], 'Authorization: Bearer ' + token, 'The complete header is available')
        self.page.click('closeToken')
        self.startGateway()

        payload = {'jsonrpc': '2.0', 'id': 7, 'method': 'tools/call',
                   'params': {'name': 'identify', 'arguments': {}}}
        with self.request(slug, payload=payload, headers={connection['key']: connection['value']}) as response:
            self.assertEqual(response.status_code, 200, 'Header-based clients can authenticate directly')
            self.assertEqual(response.json()['result']['content'][0]['text'], 'desktop', 'Correct service is reached')

        self.page.renameService('本機干擾', '桌面提醒工具')
        updated = json.loads(self.cli('list'))[0]

        self.assertEqual(updated, {**entry, 'display_name': '桌面提醒工具'},
                         'Renaming changes only the display label')
        self.page.reload()
        self.page.waitForText('services', '桌面提醒工具')
        self.page.waitForText('services', entry['public_url'])
        self.assertEqual(self.callTool(slug, token), 'desktop', 'The original remote credential remains valid')

        self.page.register('second-desktop', endpoint, displayName='桌面提醒工具')
        entries = json.loads(self.cli('list'))
        self.assertEqual({item['name'] for item in entries}, {slug, 'second-desktop'},
                         'Independent URL slugs permit identical display names')
