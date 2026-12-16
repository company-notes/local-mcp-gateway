# SPDX-License-Identifier: Apache-2.0
import json
import sqlite3
from contextlib import closing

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

    def testExistingRegistrationSurvivesUpgrade(self):
        """An existing installation retains its routes and access tokens after the registry upgrade."""
        self.cli('configure', '--public-url', self.publicURL, '--port', str(self.port))
        endpoint = self.startMCP('desktop')
        entry, token = self.register('desktop', endpoint)

        # Restore the previous release's schema with all existing registration data.
        with closing(sqlite3.connect(self.dataDir / 'registry.sqlite3')) as connection, connection:
            connection.execute('ALTER TABLE services DROP COLUMN displayName')

        entries = json.loads(self.cli('list'))
        self.assertEqual(entries, [{**entry, 'display_name': 'desktop'}],
                         'Migration preserves the existing route and initializes its label')
        self.startGateway()
        self.assertEqual(self.callTool('desktop', token), 'desktop', 'The old credential remains valid')
