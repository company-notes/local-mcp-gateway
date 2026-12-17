# SPDX-License-Identifier: Apache-2.0
import os
import shutil
import time
import uuid

import requests

from scripts.ProvisionCloudflareTunnel import CloudflareAPI, Connector, DeviceProfile, TunnelProvisioner
from tests.GatewayTestBase import GatewayTestBase


class LiveCloudflareFlowTest(GatewayTestBase):
    """Publish a harmless MCP through an isolated real Cloudflare test zone."""

    configureOnSetup = False
    _ZONE_ENV = 'LOCAL_MCP_GATEWAY_TEST_CLOUDFLARE_ZONE'
    _TOKEN_ENV = 'LOCAL_MCP_GATEWAY_TEST_CLOUDFLARE_API_TOKEN'

    def _matchingTunnels(self, api, accountPath, profile):
        return [item for item in api.list(accountPath, name=profile.tunnelName, is_deleted='false')
                if item.get('name') == profile.tunnelName and not item.get('deleted_at')]

    def _retireTunnel(self, api, accountPath, dnsPath, profile):
        tunnels = self._matchingTunnels(api, accountPath, profile)
        self.assertLessEqual(len(tunnels), 1, 'The test identity must resolve to at most one tunnel')
        if not tunnels:
            return

        tunnelID = tunnels[0]['id']
        if profile.tunnelID:
            self.assertEqual(tunnelID, profile.tunnelID, 'Cleanup is limited to the test tunnel')

        records = api.list(dnsPath, name=profile.hostname)
        for record in records:
            self.assertEqual(record['name'], profile.hostname, 'Cleanup is limited to the test hostname')
            self.assertEqual(record['type'], 'CNAME', 'Preserve unrelated DNS records')
            self.assertEqual(record['content'].rstrip('.').lower(), f'{tunnelID}.cfargotunnel.com',
                             'Cleanup is limited to DNS records pointing to the test tunnel')
            api.request('DELETE', f"{dnsPath}/{record['id']}", missing=True)

        tunnelPath = f'{accountPath}/{tunnelID}'
        api.request('DELETE', tunnelPath + '/connections', missing=True)
        api.request('DELETE', tunnelPath, missing=True)

    def _waitPublicEndpoint(self, connector, resourceURL):
        deadline = time.monotonic() + 180
        lastStatus = None

        while time.monotonic() < deadline:
            self.assertIsNone(connector.poll(), 'The real cloudflared connector must remain running')
            try:
                with requests.get(resourceURL, timeout=5, allow_redirects=False) as response:
                    lastStatus = response.status_code
                    if lastStatus == 401 and response.headers.get('WWW-Authenticate') == 'Bearer':
                        return
            except (requests.ConnectionError, requests.Timeout) as error:
                self._logger.debug('Waiting for the public endpoint: %s', type(error).__name__)

            time.sleep(1)

        self.fail(f'The public MCP resource did not become reachable; last HTTP status: {lastStatus}')

    def testPublishAndRecoverThroughCloudflare(self):
        """Provision, reconnect, invoke and revoke an MCP through public HTTPS."""
        zone = self.environment.pop(self._ZONE_ENV, '')
        apiToken = self.environment.pop(self._TOKEN_ENV, '')
        if not zone and not apiToken:
            self.skipTest('Configure an isolated real Cloudflare test zone and API token')

        self.assertTrue(zone and apiToken, 'Both real Cloudflare test settings are required')

        executable = shutil.which('cloudflared')
        self.assertIsNotNone(executable, 'Install cloudflared for the real-network acceptance scenario')

        api = CloudflareAPI(apiToken)
        profile = DeviceProfile(self.directory / 'Device.json', zone.strip().lower().rstrip('.'),
                                'test-' + uuid.uuid4().hex)
        zones = [item for item in api.list('/zones', name=profile.zone)
                 if item.get('name') == profile.zone and item.get('status') == 'active']
        self.assertEqual(len(zones), 1, 'Use one active dedicated test zone')
        accountPath = f"/accounts/{zones[0]['account']['id']}/cfd_tunnel"
        dnsPath = f"/zones/{zones[0]['id']}/dns_records"
        self.assertFalse(self._matchingTunnels(api, accountPath, profile), 'The test tunnel must be new')
        self.assertFalse(api.list(dnsPath, name=profile.hostname), 'The test hostname must be unused')
        self.addCleanup(self._retireTunnel, api, accountPath, dnsPath, profile)

        provisioner = TunnelProvisioner(api, profile, self.port)
        first, tunnelPath = provisioner.provision()

        restored = DeviceProfile(profile.path, profile.zone)
        second, restoredPath = TunnelProvisioner(api, restored, self.port).provision()
        self.assertEqual(second, first, 'Reconciliation preserves the real public endpoint')
        self.assertEqual(restoredPath, tunnelPath, 'Reconciliation preserves the tunnel identity')

        self.HOST = profile.hostname
        self.publicURL = first['public_url']
        self.cli('configure', '--public-url', self.publicURL, '--port', str(self.port))

        endpoint = self.startSDKMCP('system')
        entry, token = self.register('system', endpoint)
        self.startGateway()

        tokenPath = self.directory / 'Connector.token'
        Connector.writeToken(tokenPath, provisioner.token(tunnelPath))

        command = [executable, 'tunnel', '--no-autoupdate', 'run', '--token-file', str(tokenPath)]
        connector, _logPath = self._spawn(command, 'cloudflared')
        self.addCleanup(self._stopProcess, connector)
        self._waitPublicEndpoint(connector, entry['public_url'])

        self.baseURL = self.publicURL
        self.assertEqual(self.callSDKTool('system', token), 'system', 'A real remote MCP SDK call reaches the device')

        self._stopProcess(connector)
        connector, _logPath = self._spawn(command, 'cloudflared-reconnected')
        self.addCleanup(self._stopProcess, connector)
        self._waitPublicEndpoint(connector, entry['public_url'])
        self.assertEqual(self.callSDKTool('system', token), 'system', 'The same resource works after reconnection')

        self.cli('token-revoke', 'system')
        with self.request('system', token) as response:
            self.assertEqual(response.status_code, 401, 'Revocation blocks the public MCP credential')
