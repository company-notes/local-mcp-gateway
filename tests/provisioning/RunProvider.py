# SPDX-License-Identifier: Apache-2.0
"""External-system fixture for the Cloudflare provider process."""
import os
import sys
from pathlib import Path

from providers.Cloudflare.Provider import CloudflareProvider, ConnectorService, ProviderCLI
from scripts.ProvisionCloudflareTunnel import CloudflareAPI, Connector


class FixtureConnector:
    """Record connector deployment instead of opening a real third-party tunnel."""

    def __init__(self, directory):
        self._directory = directory

    def prepare(self):
        return

    def install(self, token):
        Connector.writeToken(self._directory / 'Connector.token', token)
        (self._directory / 'ConnectorInstalled').touch()

    def resume(self):
        tokenPath = self._directory / 'Connector.token'
        if tokenPath.is_file():
            self.install(tokenPath.read_text(encoding='utf-8').strip())

    def remove(self):
        (self._directory / 'ConnectorInstalled').unlink(missing_ok=True)


class NativeFixtureConnector(ConnectorService):
    """Exercise native user-service management with an isolated connector process."""

    def _executable(self):
        return sys.executable

    def _manager(self, command):
        if command:
            script = Path(__file__).with_name('ConnectorProcess.py')
            command = [sys.executable, str(script), command[-1], str(self._directory / 'ConnectorInstalled')]

        return super()._manager(command)


if __name__ == '__main__':
    CloudflareAPI.BASE_URL = os.environ['TEST_CLOUDFLARE_API_URL']
    connectorClass = NativeFixtureConnector if os.environ.get('LOCAL_MCP_GATEWAY_TEST_SERVICE') == '1' else FixtureConnector
    sys.exit(ProviderCLI.run(CloudflareProvider(connectorClass)))
