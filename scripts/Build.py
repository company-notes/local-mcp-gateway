# SPDX-License-Identifier: Apache-2.0
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

from BuildProviders import BuildProviders


class Build:
    @classmethod
    def _findNSIS(cls):
        candidates = [shutil.which('makensis'), r'C:\Program Files (x86)\NSIS\makensis.exe',
                      r'C:\Program Files\NSIS\makensis.exe']

        for candidate in candidates:
            if candidate and Path(candidate).is_file():
                return candidate

        raise FileNotFoundError('NSIS makensis.exe was not found')

    def __init__(self, root):
        self._root = root
        self._dist = root / 'dist'
        self._version = tomllib.loads((root / 'pyproject.toml').read_text(encoding='utf-8'))['project']['version']

    def _run(self, *command):
        return subprocess.run(command, cwd=self._root, check=True)

    def _verifyVersion(self, binary):
        result = subprocess.run([str(binary), '--version'], cwd=self._root, check=True,
                                capture_output=True, text=True)
        if result.stdout.strip() != self._version:
            raise RuntimeError('Packaged version differs from the project version')

    def _buildWindows(self):
        # Both launchers share one runtime. A one-file Windows bootloader creates a child
        # process that can survive termination of its parent.
        self._run(sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', 'scripts/Gateway.spec')
        payload = self._dist / 'mcp-gateway'
        self._verifyVersion(payload / 'mcp-gateway.exe')
        shutil.copy2(self._root / 'LICENSE', payload / 'LICENSE')
        BuildProviders(self._root).run(payload)

        self._run(self._findNSIS(), f'/DAPP_VERSION={self._version}', f'/DPAYLOAD={payload}',
                  f'/DOUTPUT_DIR={self._dist}', str(self._root / 'scripts' / 'Installer.nsi'))
        if not (self._dist / 'mcp-gateway-setup.exe').is_file():
            raise RuntimeError('Windows installer was not produced')

    def _buildStandalone(self):
        self._run(sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onefile',
                  '--name', 'mcp-gateway', '--copy-metadata', 'local-mcp-gateway', 'scripts/Launcher.py')
        self._verifyVersion(self._dist / 'mcp-gateway')
        BuildProviders(self._root).run(self._dist)

    def run(self):
        if sys.platform == 'win32':
            self._buildWindows()
            return

        self._buildStandalone()


if __name__ == '__main__':
    Build(Path(__file__).resolve().parent.parent).run()
