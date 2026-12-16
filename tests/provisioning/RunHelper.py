# SPDX-License-Identifier: Apache-2.0
"""Run the real helper against a local test API rather than Cloudflare."""
import os
import sys

from scripts.ProvisionCloudflareTunnel import CLI, CloudflareAPI


if __name__ == '__main__':
    CloudflareAPI.BASE_URL = os.environ['TEST_CLOUDFLARE_API_URL']
    sys.exit(CLI.run())
