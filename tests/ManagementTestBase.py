# SPDX-License-Identifier: Apache-2.0
import os

from selenium import webdriver
from selenium.webdriver.chrome.options import Options

from tests.ManagementPage import ManagementPage
from tests.GatewayTestBase import GatewayTestBase


class ManagementTestBase(GatewayTestBase):
    configureOnSetup = False

    def setUp(self):
        super().setUp()
        self.managementPort = self.allocatePort()
        options = self.managementOptions()
        self.managementURL = f'http://127.0.0.1:{self.managementPort}'
        self.managementProcess, logPath = self._spawn(
            [*self._command, '--data-dir', str(self.dataDir), 'manage', '--port', str(self.managementPort), *options],
            'management-process')

        self._waitHTTP(self.managementURL, self.managementProcess, logPath)
        self.key = (self.dataDir / 'management.key').read_text(encoding='utf-8')

        self.addCleanup(self.stopManagement)

    def managementOptions(self):
        return []

    def stopManagement(self):
        self.cli('manage', '--port', str(self.managementPort), '--stop')
        self.managementProcess.wait(timeout=15)


class ManagementBrowserTestBase(ManagementTestBase):
    browserLanguage = 'en-US'

    def setUp(self):
        if os.environ.get('LOCAL_MCP_GATEWAY_TEST_BROWSER') != '1':
            self.skipTest('Enable the real browser scenario on a machine with Chrome installed')

        super().setUp()
        options = Options()
        options.add_argument('--headless=new')
        options.add_argument('--lang=' + self.browserLanguage)
        options.add_experimental_option('prefs', {'intl.accept_languages': self.browserLanguage})
        options.add_argument('--no-sandbox')
        options.add_argument('--window-size=1440,1000')
        browser = webdriver.Chrome(options=options)

        self.addCleanup(browser.quit)
        self.page = ManagementPage(browser)
