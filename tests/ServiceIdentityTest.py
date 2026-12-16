# SPDX-License-Identifier: Apache-2.0
import requests

from tests.ManagementTestBase import ManagementTestBase


class ServiceIdentityTest(ManagementTestBase):
    def testChineseDisplayNameRegistration(self):
        """A user registers a Chinese display name independently of the public route."""
        self.cli('configure', '--public-url', self.publicURL, '--port', str(self.port))
        endpoint = self.startMCP('desktop')
        headers = {'Authorization': f'Bearer {self.key}'}
        with requests.post(self.managementURL + '/api/services', headers=headers,
                           json={'name': '', 'displayName': '本機干擾', 'endpoint': endpoint}, timeout=10) as response:
            self.assertEqual(response.status_code, 201, 'Chinese display name must register with an automatic route: ' + response.text)
            entry = response.json()

        self.assertEqual(entry['display_name'], '本機干擾', 'Display name remains unchanged')
        self.assertRegex(entry['name'], r'^[a-z0-9-]+$', 'Public route is URL-safe')
