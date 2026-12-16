# SPDX-License-Identifier: Apache-2.0
import os

import requests

from tests.ManagementTestBase import ManagementTestBase


class ManagementAccessTest(ManagementTestBase):
    def testSeparateAuthenticatedManagementPlane(self):
        """A local browser unlocks management while cross-site and public requests remain blocked."""
        stateURL = self.managementURL + '/api/state'
        with requests.get(stateURL, timeout=5) as response:
            self.assertEqual(response.status_code, 401, 'Management requires a separate credential')

        headers = {'Authorization': f'Bearer {self.key}'}
        with requests.get(stateURL, headers={**headers, 'Origin': 'https://untrusted.example'}, timeout=5) as response:
            self.assertEqual(response.status_code, 403, 'An untrusted origin cannot administer the gateway')

        with requests.get(stateURL, headers={**headers, 'Host': self.HOST}, timeout=5) as response:
            self.assertEqual(response.status_code, 403, 'A public hostname cannot address management')

        with requests.get(stateURL, headers=headers, timeout=5) as response:
            self.assertEqual(response.status_code, 200, 'The local management credential is accepted')
            self.assertFalse(response.json()['configured'], 'A fresh installation is configurable')

        if os.environ.get('LOCAL_MCP_GATEWAY_TEST_BINARY'):
            with requests.get(self.managementURL + '/api/tunnel-providers', headers=headers, timeout=5) as response:
                self.assertEqual(response.status_code, 200, 'Installed management discovers provider manifests')
                self.assertIn('cloudflare', [provider['id'] for provider in response.json()],
                              'The packaged Cloudflare provider is discoverable')

        self.cli('configure', '--public-url', self.publicURL, '--port', str(self.port))
        self.startGateway()

        with requests.get(self.baseURL + '/api/state', headers={'Host': self.HOST, **headers}, timeout=5) as response:
            self.assertEqual(response.status_code, 404, 'The public MCP router has no administration API')
