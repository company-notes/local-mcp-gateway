# SPDX-License-Identifier: Apache-2.0
"""External-system fixture for the Cloudflare provider process."""
import os
import sys
from pathlib import Path

from providers.Cloudflare.Provider import CloudflareProvider, ProviderCLI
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

    def remove(self):
        (self._directory / 'ConnectorInstalled').unlink(missing_ok=True)


if __name__ == '__main__':
    CloudflareAPI.BASE_URL = os.environ['TEST_CLOUDFLARE_API_URL']
    sys.exit(ProviderCLI.run(CloudflareProvider(FixtureConnector)))
