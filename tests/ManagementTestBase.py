# SPDX-License-Identifier: Apache-2.0
import os

from tests.GatewayTestBase import GatewayTestBase


class ManagementTestBase(GatewayTestBase):
    configureOnSetup = False

    def setUp(self):
        super().setUp()
        self.managementPort = self.allocatePort()
        self.managementURL = f'http://127.0.0.1:{self.managementPort}'
        self.managementProcess, logPath = self._spawn(
            [*self._command, '--data-dir', str(self.dataDir), 'manage', '--port', str(self.managementPort)],
            'management-process')

        self._waitHTTP(self.managementURL, self.managementProcess, logPath)
        self.key = (self.dataDir / 'management.key').read_text(encoding='utf-8')
        self.addCleanup(self.stopManagement)

    def stopManagement(self):
        self.cli('manage', '--port', str(self.managementPort), '--stop')
        self.managementProcess.wait(timeout=15)
