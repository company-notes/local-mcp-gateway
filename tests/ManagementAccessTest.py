# SPDX-License-Identifier: Apache-2.0
import os
import sys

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

    def testManagedLaunchPrivacy(self):
        self.cli('configure', '--public-url', self.publicURL, '--port', str(self.port))
        services = self.managementURL + '/api/services'
        editor = services + '/mail/stdio'
        headers = {'Authorization': f'Bearer {self.key}'}

        profile = {'command': sys.executable, 'args': ['private-argument'], 'env': {'MAIL_KEY': 'private-value'}}
        registration = {'name': 'mail', 'stdio': profile}
        with requests.post(services, headers=headers, json=registration, timeout=5) as response:
            self.assertEqual(response.status_code, 201)
            self.assertNotIn('private-', response.text)

        with requests.get(editor, timeout=5) as response:
            self.assertEqual(response.status_code, 401)

        with requests.get(editor, headers=headers, timeout=5) as response:
            self.assertEqual(response.json(), {'command': sys.executable, 'args': profile['args'],
                                               'variables': ['MAIL_KEY']})

        self.assertNotIn('private-', self.cli('list'))
        with requests.get(self.managementURL + '/api/state', headers=headers, timeout=5) as response:
            self.assertNotIn('private-', response.text)

        registration['endpoint'] = 'http://127.0.0.1:8010/mcp'
        with requests.patch(services + '/mail', headers=headers, json=registration, timeout=5) as response:
            self.assertEqual(response.status_code, 400, 'Ambiguous transport settings must fail')

        with requests.patch(services + '/mail', headers=headers, json={'stdio': {'command': sys.executable}},
                            timeout=5) as response:
            self.assertEqual(response.status_code, 200)

        with requests.get(editor, headers=headers, timeout=5) as response:
            self.assertEqual(response.json()['variables'], [], 'Removing a row clears its stored value')
