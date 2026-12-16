# SPDX-License-Identifier: Apache-2.0
import os
from pathlib import Path

from tests.ManagementTestBase import ManagementBrowserTestBase


class LanguageTestBase(ManagementBrowserTestBase):
    def managementOptions(self):
        if os.environ.get('LOCAL_MCP_GATEWAY_TEST_BINARY'):
            return []

        return ['--providers-dir', str(Path(__file__).resolve().parents[1] / 'providers')]


class ManagementLanguageTest(LanguageTestBase):
    browserLanguage = 'zh-TW'

    def testBrowserLanguageAndManualPreference(self):
        """A Traditional Chinese browser can register an MCP and switch languages without losing settings."""
        endpoint = self.startMCP('desktop')
        self.page.open(self.managementURL, self.key)
        self.assertEqual(self.page.language, 'zh-TW', 'Traditional Chinese browser chooses Traditional Chinese')
        self.page.waitForText('tunnelSetup', '網域 / Cloudflare 區域')

        self.page.configure(self.publicURL, self.port)
        self.page.register('desktop', endpoint)
        self.page.waitForText('services', '已啟用')

        self.page.selectLanguage('zh-CN')
        self.page.waitForText('services', '已启用')
        self.page.waitForText('tunnelSetup', '域名 / Cloudflare 区域')

        self.page.reload()
        self.assertEqual(self.page.language, 'zh-CN', 'Manual language preference survives reload')
        self.page.waitForText('services', self.publicURL + '/desktop/mcp')

        self.page.selectLanguage('en')
        self.page.waitForText('services', 'Enabled')
        self.assertEqual(self.page.language, 'en', 'English remains selectable')


class SimplifiedBrowserLanguageTest(LanguageTestBase):
    browserLanguage = 'zh-CN'

    def testSimplifiedBrowserDefault(self):
        """A fresh Simplified Chinese browser defaults to Simplified Chinese."""
        self.page.open(self.managementURL, self.key)
        self.assertEqual(self.page.language, 'zh-CN', 'Simplified Chinese browser chooses Simplified Chinese')
        self.page.waitForText('tunnelSetup', '域名 / Cloudflare 区域')
