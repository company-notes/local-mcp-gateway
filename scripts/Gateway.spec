# SPDX-License-Identifier: Apache-2.0
from pathlib import Path

from PyInstaller.utils.hooks import copy_metadata


analysis = Analysis(
    [str(Path(SPECPATH) / 'Launcher.py')],
    datas=copy_metadata('local-mcp-gateway'),
)
pyz = PYZ(analysis.pure)
cli = EXE(pyz, analysis.scripts, [], exclude_binaries=True, name='mcp-gateway', console=True)
background = EXE(pyz, analysis.scripts, [], exclude_binaries=True,
                 name='mcp-gateway-background', console=False)
collect = COLLECT(cli, background, analysis.binaries, analysis.datas, name='mcp-gateway')
