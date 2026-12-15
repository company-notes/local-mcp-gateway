# SPDX-License-Identifier: Apache-2.0
import subprocess
import sys
from pathlib import Path


class Build:
    def __init__(self, root):
        self._root = root

    def _build(self, name, *options):
        subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onefile',
                        '--name', name, '--copy-metadata', 'local-mcp-gateway', *options,
                        'scripts/Launcher.py'], cwd=self._root, check=True)

    def run(self):
        self._build('mcp-gateway')
        if sys.platform == 'win32':
            self._build('mcp-gateway-background', '--windowed')


if __name__ == '__main__':
    Build(Path(__file__).resolve().parent.parent).run()
