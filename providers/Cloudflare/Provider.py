# SPDX-License-Identifier: Apache-2.0
"""Cloudflare's optional provider executable."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from enum import IntEnum
from pathlib import Path

from local_mcp_gateway.ServiceManager import ServiceManager
from scripts.ProvisionCloudflareTunnel import CloudflareAPI, Connector, DeviceProfile, ProvisioningError, TunnelProvisioner


class ProviderOperation(IntEnum):
    PROVISION = 1
    RESUME = 2
    REMOVE = 3


class ConnectorService:
    def __init__(self, directory):
        self._directory = directory
        digest = hashlib.sha256(str(directory).encode()).hexdigest()[:16]
        self._serviceID = f'local-mcp-cloudflare-{digest}'

    def _manager(self, command):
        return ServiceManager.forCommand(self._serviceID, 'Local MCP Cloudflare Connector', command)

    def _executable(self):
        root = Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path(__file__).parent
        bundled = root / ('cloudflared.exe' if sys.platform == 'win32' else 'cloudflared')
        if bundled.is_file():
            return str(bundled)

        executable = shutil.which('cloudflared')
        if not executable:
            raise ProvisioningError('cloudflared is missing; install the companion package or cloudflared')

        return executable

    def prepare(self):
        self._binary = self._executable()

    def _connectorCommand(self, tokenPath):
        return [self._binary, 'tunnel', '--no-autoupdate', 'run', '--token-file', str(tokenPath)]

    def _runnerCommand(self):
        if getattr(sys, 'frozen', False):
            executable = Path(sys.executable).parent / 'ConnectorRunner' / 'ConnectorRunner.exe'
            if not executable.is_file():
                raise ProvisioningError('The bundled background connector launcher is missing')

            return [str(executable)]

        executable = Path(sys.executable).with_name('pythonw.exe')
        if not executable.is_file():
            raise ProvisioningError('pythonw.exe is required for a windowless connector')

        return [str(executable), str(Path(__file__).with_name('ConnectorRunner.py'))]

    def _serviceCommand(self, tokenPath):
        logPath = self._directory / 'Connector.log'
        command = self._connectorCommand(tokenPath)
        if sys.platform == 'win32':
            return [*self._runnerCommand(), str(logPath), *command]

        return [*command[:3], '--logfile', str(logPath), *command[3:]]

    def install(self, token):
        tokenPath = self._directory / 'Connector.token'
        Connector.writeToken(tokenPath, token)

        command = self._serviceCommand(tokenPath)

        commandPath = self._directory / 'ConnectorCommand.json'
        signature = hashlib.sha256(json.dumps(command).encode()).hexdigest()
        previous = json.loads(commandPath.read_text(encoding='utf-8')) if commandPath.is_file() else {}
        manager = self._manager(command)

        if manager.installed and previous.get('command_hash') == signature:
            manager.start()
            return

        if manager.installed:
            manager.uninstall()

        manager.install()
        commandPath.write_text(json.dumps({'command_hash': signature}), encoding='utf-8')

    def resume(self):
        tokenPath = self._directory / 'Connector.token'
        if not tokenPath.is_file():
            return

        self.prepare()
        self.install(tokenPath.read_text(encoding='utf-8').strip())

    def remove(self):
        manager = self._manager([])
        if manager.installed:
            manager.uninstall()


class CloudflareProvider:
    def __init__(self, connectorClass=ConnectorService):
        self._connectorClass = connectorClass

    def provision(self, request, directory):
        fields = request['fields']
        zone = fields.get('zone', '').strip().lower().rstrip('.')
        if not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9]{2,63}', zone):
            raise ProvisioningError('Enter an active Cloudflare zone, such as example.com')

        port = request['gatewayPort']
        if type(port) is not int or not 1 <= port <= 65535 or port == 9001:
            raise ProvisioningError('Select the gateway data port')

        api = CloudflareAPI(fields.get('apiToken') or os.environ.get('CLOUDFLARE_API_TOKEN', ''))
        profile = DeviceProfile(directory / 'Device.json', zone, fields.get('deviceID') or None)
        expected = request.get('expectedPublicURL')

        if expected and expected != f'https://{profile.hostname}':
            raise ProvisioningError('This provider must preserve the configured public URL; use its original device name and zone')

        connector = self._connectorClass(directory)
        connector.prepare()

        provisioner = TunnelProvisioner(api, profile, port)
        result, tunnelPath = provisioner.provision()
        connector.install(provisioner.token(tunnelPath))

        return {'publicURL': result['public_url'], 'gatewayPort': result['gateway_port']}

    def run(self, request):
        if request['protocolVersion'] != 1:
            raise ProvisioningError('Unsupported provider protocol version')

        directory = Path(request['stateDirectory']).resolve()
        operation = ProviderOperation[request['operation'].upper()]

        if operation == ProviderOperation.PROVISION:
            return self.provision(request, directory)
        if operation == ProviderOperation.RESUME:
            self._connectorClass(directory).resume()
            return {}
        if operation == ProviderOperation.REMOVE:
            self._connectorClass(directory).remove()
            return {}

        raise ProvisioningError('Unsupported provider operation')


class ProviderCLI:
    @classmethod
    def run(cls, provider):
        try:
            request = json.load(sys.stdin)
            result = provider.run(request)
        except ProvisioningError as error:
            print(json.dumps({'error': str(error)}))
            return 1
        except (OSError, RuntimeError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
            print(json.dumps({'error': f'Cloudflare deployment failed ({type(error).__name__}); verify configuration and connector permissions'}))
            return 1

        print(json.dumps(result))
        return 0


if __name__ == '__main__':
    sys.exit(ProviderCLI.run(CloudflareProvider()))
