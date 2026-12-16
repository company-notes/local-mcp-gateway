# SPDX-License-Identifier: Apache-2.0
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.provisioning.CloudflareFixture import CloudflareFixture


class CloudflareProvisioningTest(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.directory = Path(self._temporary.name) / 'private'
        self.directory.mkdir(mode=0o700)
        self.profile = self.directory / 'Device.json'
        self.api = CloudflareFixture()
        self.addCleanup(self.api.close)
        self.environment = {**os.environ, 'CLOUDFLARE_API_TOKEN': self.api.API_TOKEN,
                            'CLOUDFLARE_ZONE': self.api.ZONE, 'TEST_CLOUDFLARE_API_URL': self.api.url,
                            'NO_PROXY': '127.0.0.1'}

    def runHelper(self, *arguments, expected=0, profile=None):
        result = subprocess.run([sys.executable, '-m', 'tests.provisioning.RunHelper',
                                 '--profile', str(profile or self.profile), *arguments],
                                env=self.environment, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, expected, result.stderr)
        for credential in (self.api.API_TOKEN, self.api.CONNECTOR_TOKEN):
            self.assertNotIn(credential, result.stdout + result.stderr, 'Credentials stay out of console output')

        return json.loads(result.stdout) if expected == 0 else result.stderr

    def testStableDeviceDeployment(self):
        """A device receives a stable HTTPS address and retains it after repeated deployment."""
        tokenPath = self.directory / 'connector.token'
        first = self.runHelper('--token-file', str(tokenPath))
        self.assertEqual(tokenPath.read_text().strip(), self.api.CONNECTOR_TOKEN)
        self.assertEqual(first['gateway_port'], 9000)
        self.assertEqual(len(self.api.tunnels), 1)
        self.assertEqual(len(self.api.records), 1)
        tunnel = self.api.tunnels[first['tunnel_id']]
        self.assertEqual(tunnel['config']['ingress'][0]['service'], 'http://127.0.0.1:9000')
        self.assertEqual(tunnel['config']['ingress'][0]['originRequest']['httpHostHeader'],
                         first['public_url'].removeprefix('https://'))
        self.assertEqual(tunnel['config']['ingress'][-1], {'service': 'http_status:404'})
        self.assertTrue(self.api.records[0]['proxied'])
        self.assertEqual(self.api.records[0]['content'], first['tunnel_id'] + '.cfargotunnel.com')
        writes = list(self.api.writes)

        self.environment.pop('CLOUDFLARE_ZONE')
        second = self.runHelper('--token-file', str(tokenPath))
        self.assertEqual(first, second, 'The stored profile preserves the public URL')
        self.assertEqual(self.api.writes, writes, 'Re-running creates no duplicate resources')

        profileText = self.profile.read_text()
        self.assertNotIn(self.api.API_TOKEN, profileText)
        self.assertNotIn(self.api.CONNECTOR_TOKEN, profileText)

    def testIndependentDevicesAndRecovery(self):
        """Different devices receive independent URLs; recovery requires explicit ownership intent."""
        first = self.runHelper('--device-id', 'device-a')
        secondProfile = self.directory / 'Second.json'
        second = self.runHelper('--device-id', 'device-b', profile=secondProfile)
        self.assertNotEqual(first['public_url'], second['public_url'])

        recoveryProfile = self.directory / 'Recovered.json'
        self.runHelper('--device-id', 'device-a', profile=recoveryProfile, expected=1)
        self.assertFalse(recoveryProfile.exists(), 'A conflicting identity is not persisted')
        recovered = self.runHelper('--device-id', 'device-a', '--recover', profile=recoveryProfile)
        self.assertEqual(recovered['public_url'], first['public_url'])
        self.assertEqual(recovered['tunnel_id'], first['tunnel_id'])

    def testPreserveConflictingResources(self):
        """A deployment never overwrites unrelated DNS or changes an existing gateway route."""
        self.api.records.append({'name': 'mcp-device-a.example.com', 'type': 'A',
                                 'content': '192.0.2.1', 'proxied': False})
        self.runHelper('--device-id', 'device-a', expected=1)
        self.assertEqual(self.api.writes, [], 'DNS conflict is detected before creating a tunnel')

        first = self.runHelper('--device-id', 'device-b')
        writes = list(self.api.writes)
        self.runHelper('--port', '9100', expected=1)
        self.runHelper('--port', '9001', expected=1)
        self.assertEqual(self.api.writes, writes, 'Unexpected ingress is preserved')
        self.assertEqual(self.runHelper()['tunnel_id'], first['tunnel_id'])

    def testRecoverAfterInterruptedProvisioning(self):
        """A DNS failure leaves a recoverable profile and a single named tunnel."""
        self.api.failDNSOnce = True
        self.runHelper(expected=1)
        self.assertEqual(len(self.api.tunnels), 1)
        self.assertEqual(len(self.api.records), 0)
        saved = json.loads(self.profile.read_text())

        recovered = self.runHelper()
        self.assertEqual(recovered['tunnel_id'], saved['tunnel_id'])
        self.assertEqual(len(self.api.tunnels), 1)
        self.assertEqual(len(self.api.records), 1)


if __name__ == '__main__':
    unittest.main()
