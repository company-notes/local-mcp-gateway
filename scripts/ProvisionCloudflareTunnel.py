# SPDX-License-Identifier: Apache-2.0
"""Optional Cloudflare deployment helper; independent of the gateway runtime."""
import argparse
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener


class ProvisioningError(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newURL):
        return None


class CloudflareAPI:
    BASE_URL = 'https://api.cloudflare.com/client/v4'

    def __init__(self, token):
        if not token or any(character.isspace() for character in token):
            raise ProvisioningError('Set CLOUDFLARE_API_TOKEN to a valid API token')

        self._token = token
        self._opener = build_opener(NoRedirect())

    def request(self, method, path, data=None, missing=False):
        body = json.dumps(data).encode('utf-8') if data is not None else None
        request = Request(self.BASE_URL + path, data=body, method=method,
                          headers={'Authorization': f'Bearer {self._token}', 'Content-Type': 'application/json'})

        # Retry reads only. An interrupted write is reconciled on the next invocation.
        for attempt in range(3 if method == 'GET' else 1):
            try:
                with self._opener.open(request, timeout=20) as response:
                    result = json.load(response)

                if not isinstance(result, dict) or result.get('success') is not True:
                    raise ProvisioningError(f'Cloudflare rejected {method} {path.split("?")[0]}')

                return result
            except HTTPError as error:
                if missing and error.code == 404:
                    return None
                if method != 'GET' or error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                    raise ProvisioningError(f'Cloudflare {method} {path.split("?")[0]}: HTTP {error.code}') from None
            except (URLError, TimeoutError):
                if method != 'GET' or attempt == 2:
                    raise ProvisioningError('Cloudflare connection failed; rerun to reconcile resources') from None

            time.sleep(2 ** attempt + secrets.randbelow(1000) / 1000)

    def list(self, path, **filters):
        results = []
        for page in range(1, 101):
            query = urlencode({**filters, 'page': page, 'per_page': 50})
            response = self.request('GET', f'{path}?{query}')
            records = response['result']
            if not isinstance(records, list):
                raise ProvisioningError('Unexpected Cloudflare list response')

            results.extend(records)
            info = response.get('result_info') or {}
            totalPages = info.get('total_pages')
            if (totalPages is not None and page >= totalPages) or not records:
                return results
            if totalPages is None and len(records) < 50:
                return results

        raise ProvisioningError('Cloudflare pagination limit exceeded')


class DeviceProfile:
    """Persist the public namespace before creating cloud resources."""

    @classmethod
    def defaultPath(cls):
        if os.name == 'nt':
            root = Path(os.environ['LOCALAPPDATA'])
        else:
            root = Path.home() / '.local' / 'share'

        return root / 'LocalMCPGatewayProvisioning' / 'Device.json'

    def __init__(self, path, zone, deviceID=None):
        self.path = Path(path).expanduser().resolve()
        self.zone = zone
        self.exists = self.path.is_file()

        if self.exists:
            record = json.loads(self.path.read_text(encoding='utf-8'))
            if record.get('zone') != zone or (deviceID and record.get('device_id') != deviceID):
                raise ProvisioningError('The saved device profile belongs to another zone or device')

            self.deviceID = record['device_id']
            self.tunnelID = record.get('tunnel_id')
        else:
            self.deviceID = deviceID or secrets.token_hex(12)
            self.tunnelID = None

        if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?', self.deviceID):
            raise ProvisioningError('Device ID must contain 1–40 lowercase letters, digits or hyphens')

    @property
    def hostname(self):
        return f'mcp-{self.deviceID}.{self.zone}'

    @property
    def tunnelName(self):
        return f'local-mcp-{self.deviceID}-{self.zone}'

    def save(self, tunnelID=None):
        self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        if os.name != 'nt' and (self.path.parent.stat().st_uid != os.getuid() or
                                stat.S_IMODE(self.path.parent.stat().st_mode) & 0o077):
            raise ProvisioningError('Device profile directory must be private (chmod 700)')

        data = {'zone': self.zone, 'device_id': self.deviceID, 'tunnel_id': tunnelID}
        temporary = self.path.with_name(f'.{self.path.name}.{secrets.token_hex(8)}')
        try:
            with os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w',
                           encoding='utf-8') as output:
                json.dump(data, output, indent=2)
                output.write('\n')

            if not self.exists:
                # Publish the complete initial profile without replacing another device identity.
                os.link(temporary, self.path)
            else:
                os.replace(temporary, self.path)
        finally:
            temporary.unlink(missing_ok=True)

        self.exists = True
        self.tunnelID = tunnelID


class TunnelProvisioner:
    def __init__(self, api, profile, port, recover=False):
        self._api = api
        self._profile = profile
        self._port = port
        self._recover = recover

    def _zone(self):
        matches = [zone for zone in self._api.list('/zones', name=self._profile.zone)
                   if zone.get('name') == self._profile.zone and zone.get('status') == 'active']
        if len(matches) != 1:
            raise ProvisioningError('Expected one active Cloudflare zone matching CLOUDFLARE_ZONE')

        return matches[0]

    def _expectedIngress(self):
        return [{'hostname': self._profile.hostname, 'service': f'http://127.0.0.1:{self._port}',
                 'originRequest': {'httpHostHeader': self._profile.hostname}},
                {'service': 'http_status:404'}]

    def _validateDNS(self, records, tunnelID):
        if not records:
            return
        if (len(records) != 1 or not tunnelID or records[0].get('type') != 'CNAME' or
                records[0].get('content', '').rstrip('.').lower() != f'{tunnelID}.cfargotunnel.com' or
                records[0].get('proxied') is not True):
            raise ProvisioningError('Public hostname has a conflicting DNS record; existing DNS is unchanged')

    def _validateIngress(self, tunnelPath):
        expected = self._expectedIngress()
        response = self._api.request('GET', tunnelPath + '/configurations', missing=True)
        config = (response['result'].get('config') or {}) if response else {}
        existing = config.get('ingress') or []
        if existing:
            # Cloudflare may normalize empty originRequest objects.
            normalized = [{key: value for key, value in rule.items() if value != {}} for rule in existing]
            if normalized != expected:
                raise ProvisioningError('Existing tunnel ingress differs; review it manually before continuing')

        # Reject unrelated configured features rather than replacing their configuration.
        if (config.get('warp-routing') or {}).get('enabled') or config.get('originRequest'):
            raise ProvisioningError('Existing tunnel contains additional routing configuration')

        return bool(existing)

    def provision(self):
        zone = self._zone()
        accountPath = f"/accounts/{zone['account']['id']}/cfd_tunnel"
        dnsPath = f"/zones/{zone['id']}/dns_records"
        profile = self._profile

        tunnels = [item for item in self._api.list(accountPath, name=profile.tunnelName, is_deleted='false')
                   if item.get('name') == profile.tunnelName and not item.get('deleted_at')]
        if len(tunnels) > 1:
            raise ProvisioningError('Multiple tunnels match the saved device identity')

        tunnel = tunnels[0] if tunnels else None
        tunnelID = tunnel['id'] if tunnel else None
        if profile.tunnelID and profile.tunnelID != tunnelID:
            raise ProvisioningError('The saved tunnel is missing or has changed; restore it explicitly')
        if tunnel and not profile.exists and not self._recover:
            raise ProvisioningError('Tunnel already exists; use --recover only for the original device')

        records = self._api.list(dnsPath, name=profile.hostname)
        self._validateDNS(records, tunnelID)
        if tunnel:
            if tunnel.get('config_src') != 'cloudflare' and tunnel.get('remote_config') is not True:
                raise ProvisioningError('The existing tunnel is not remotely managed')

            hasIngress = self._validateIngress(f'{accountPath}/{tunnelID}')
        else:
            hasIngress = False

        if not profile.exists:
            profile.save()

        if not tunnel:
            tunnel = self._api.request('POST', accountPath,
                                       {'name': profile.tunnelName, 'config_src': 'cloudflare'})['result']
            tunnelID = tunnel['id']

        profile.save(tunnelID)
        tunnelPath = f'{accountPath}/{tunnelID}'
        if not hasIngress:
            self._api.request('PUT', tunnelPath + '/configurations', {'config': {'ingress': self._expectedIngress()}})

        if not records:
            self._api.request('POST', dnsPath, {'type': 'CNAME', 'name': profile.hostname,
                                               'content': f'{tunnelID}.cfargotunnel.com', 'proxied': True, 'ttl': 1})

        return {'public_url': f'https://{profile.hostname}', 'device_id': profile.deviceID,
                'tunnel_id': tunnelID, 'gateway_port': self._port,
                'profile': str(profile.path)}, tunnelPath

    def token(self, tunnelPath):
        token = self._api.request('GET', tunnelPath + '/token')['result']
        if not isinstance(token, str) or not token or any(character.isspace() for character in token):
            raise ProvisioningError('Cloudflare returned an invalid connector token')

        return token


class Connector:
    @classmethod
    def writeToken(cls, path, token):
        path = Path(path).expanduser().resolve()
        if not path.parent.is_dir():
            raise ProvisioningError('Create a private token directory first')
        if os.name != 'nt' and (path.parent.stat().st_uid != os.getuid() or
                                stat.S_IMODE(path.parent.stat().st_mode) & 0o077):
            raise ProvisioningError('Token directory must be private (chmod 700)')

        if path.exists():
            if os.name != 'nt' and stat.S_IMODE(path.stat().st_mode) & 0o077:
                raise ProvisioningError('Existing token file permissions are too broad')
            if path.read_text(encoding='utf-8').strip() != token:
                raise ProvisioningError('Token file already exists with a different credential')

            return

        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w', encoding='utf-8') as output:
            output.write(token + '\n')

    @classmethod
    def installService(cls, executable, token):
        environment = os.environ.copy()
        for key in ('CLOUDFLARE_API_TOKEN', 'TUNNEL_TOKEN', 'TUNNEL_TOKEN_FILE'):
            environment.pop(key, None)

        # The official installer owns its OS service. Never uninstall an existing connector.
        try:
            result = subprocess.run([executable, 'service', 'install', token], env=environment,
                                    capture_output=True, timeout=120)
        except (OSError, TimeoutError):
            raise ProvisioningError('cloudflared service installation could not finish') from None

        if result.returncode:
            raise ProvisioningError('cloudflared service installation failed; check privileges and existing services')


class CLI:
    @classmethod
    def run(cls):
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--zone', default=os.environ.get('CLOUDFLARE_ZONE'))
        parser.add_argument('--device-id')
        parser.add_argument('--profile', type=Path, default=DeviceProfile.defaultPath())
        parser.add_argument('--port', type=int, default=9000)
        parser.add_argument('--recover', action='store_true', help='Recover an existing original device by ID')
        parser.add_argument('--token-file', type=Path, help='Export the connector credential to a private file')
        parser.add_argument('--install-service', action='store_true', help='Install cloudflared as an OS service once')
        parser.add_argument('--cloudflared', default='cloudflared')
        args = parser.parse_args()

        try:
            if not args.zone and args.profile.is_file():
                args.zone = json.loads(args.profile.read_text(encoding='utf-8'))['zone']
            if not args.zone:
                raise ProvisioningError('Set CLOUDFLARE_ZONE or provide --zone')

            zone = args.zone.lower().rstrip('.')
            if not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9]{2,63}', zone):
                raise ProvisioningError('Provide an active Cloudflare zone name, such as example.com')
            if not 1 <= args.port <= 65535 or args.port == 9001:
                raise ProvisioningError('Select the gateway data port; port 9001 is reserved for management')
            if args.recover and not args.device_id:
                raise ProvisioningError('--recover requires the original --device-id')

            executable = shutil.which(args.cloudflared) if args.install_service else None
            if args.install_service and not executable:
                raise ProvisioningError('Install cloudflared first and make it available on PATH')

            api = CloudflareAPI(os.environ.get('CLOUDFLARE_API_TOKEN', ''))
            profile = DeviceProfile(args.profile, zone, args.device_id)
            provisioner = TunnelProvisioner(api, profile, args.port, args.recover)
            result, tunnelPath = provisioner.provision()
            if args.token_file or args.install_service:
                token = provisioner.token(tunnelPath)
                if args.token_file:
                    Connector.writeToken(args.token_file, token)
                if args.install_service:
                    Connector.installService(executable, token)

            result['connector_service_installed_by_this_run'] = args.install_service
            print(json.dumps(result, indent=2))
            return 0
        except (ProvisioningError, ValueError, OSError, KeyError, TypeError) as error:
            # API responses and subprocess output may contain credentials.
            print(str(error) if isinstance(error, ProvisioningError) else 'Invalid configuration or local I/O error',
                  file=sys.stderr)
            return 1


if __name__ == '__main__':
    sys.exit(CLI.run())
