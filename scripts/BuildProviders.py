# SPDX-License-Identifier: Apache-2.0
import hashlib
import json
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from urllib.request import urlopen


class BuildProviders:
    _VERSION = '2026.12.0'
    _ASSETS = {
        ('win32', 'amd64'): ('cloudflared-windows-amd64.exe', 'd0e5ea55d46d0d28e5b55029f5a960b08751594634eb75e43652aeeb0082bcba'),
        ('linux', 'amd64'): ('cloudflared-linux-amd64', '55a73f40dfac9bee4a3bde83d8e8ff9364ba35816c4921adca949dc4fb9ba3ef'),
        ('linux', 'arm64'): ('cloudflared-linux-arm64', '113022beb797eb4bb1fa4a32f451aac7ea013dbfad1a55ee22b59c424bf2d373'),
        ('darwin', 'amd64'): ('cloudflared-darwin-amd64.tgz', '09d1bf18ac1659e14d008e4111be2e312b0227173ace39f96219c8e1fa3bf5a7'),
        ('darwin', 'arm64'): ('cloudflared-darwin-arm64.tgz', '898c3fbb9660b56c1badc03e9cb978e9c503c206dc9ce611126da681de726d60'),
    }

    def __init__(self, root):
        self._root = root

    @classmethod
    def _asset(cls):
        machine = platform.machine().lower()
        architecture = {'x86_64': 'amd64', 'aarch64': 'arm64'}.get(machine, machine)

        if (sys.platform, architecture) not in cls._ASSETS:
            raise RuntimeError('Unsupported cloudflared build architecture')

        return cls._ASSETS[(sys.platform, architecture)]

    def _connector(self, destination):
        asset, digest = self._asset()
        binary = destination / ('cloudflared.exe' if sys.platform == 'win32' else 'cloudflared')
        url = f'https://github.com/cloudflare/cloudflared/releases/download/{self._VERSION}/{asset}'

        with tempfile.TemporaryDirectory() as temporary:
            download = Path(temporary) / asset
            with urlopen(url, timeout=120) as response, download.open('wb') as output:
                shutil.copyfileobj(response, output)

            with download.open('rb') as source:
                actual = hashlib.file_digest(source, 'sha256').hexdigest()
            if actual != digest:
                raise RuntimeError('cloudflared release checksum mismatch')

            if asset.endswith('.tgz'):
                with tarfile.open(download, 'r:gz') as archive:
                    members = [member for member in archive.getmembers()
                               if member.isfile() and Path(member.name).name == 'cloudflared']
                    if len(members) != 1:
                        raise RuntimeError('Unexpected cloudflared archive contents')

                    with archive.extractfile(members[0]) as source, binary.open('wb') as output:
                        shutil.copyfileobj(source, output)
            else:
                shutil.copy2(download, binary)

        binary.chmod(0o755)
        subprocess.run([str(binary), '--version'], check=True)

    def _verifyProvider(self, destination):
        executable = destination / ('cloudflare-tunnel-provider.exe' if sys.platform == 'win32' else 'cloudflare-tunnel-provider')

        with tempfile.TemporaryDirectory() as temporary:
            request = {'protocolVersion': 1, 'operation': 'provision', 'stateDirectory': temporary,
                       'fields': {'zone': 'invalid'}, 'gatewayPort': 9000, 'expectedPublicURL': None}
            result = subprocess.run([str(executable)], input=json.dumps(request), encoding='utf-8',
                                    capture_output=True, timeout=30)

        if result.returncode != 1 or 'active Cloudflare zone' not in json.loads(result.stdout).get('error', ''):
            raise RuntimeError('The packaged provider did not return its expected validation response')

    def run(self, payload):
        source = self._root / 'providers' / 'Cloudflare'
        destination = payload / 'providers' / 'Cloudflare'
        destination.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / 'Provider.json', destination / 'Provider.json')
        shutil.copy2(source / 'ThirdPartyNotice.md', destination / 'ThirdPartyNotice.md')
        shutil.copy2(self._root / 'LICENSE', destination / 'LICENSE')

        subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onefile',
                        '--name', 'cloudflare-tunnel-provider', '--distpath', str(destination),
                        '--paths', str(self._root), '--paths', str(self._root / 'src'),
                        str(source / 'Provider.py')], cwd=self._root, check=True)

        self._verifyProvider(destination)
        if sys.platform == 'win32':
            subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onedir', '--windowed',
                            '--name', 'ConnectorRunner', '--distpath', str(destination), '--paths', str(self._root),
                            '--paths', str(self._root / 'src'), str(source / 'ConnectorRunner.py')],
                           cwd=self._root, check=True)

        self._connector(destination)
