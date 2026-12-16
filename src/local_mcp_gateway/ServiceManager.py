# SPDX-License-Identifier: Apache-2.0
import csv
import os
import plistlib
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from abc import ABC, abstractmethod
from pathlib import Path


class ServiceManager(ABC):
    @classmethod
    def create(cls, directory):
        managers = {'win32': WindowsServiceManager, 'linux': LinuxServiceManager, 'darwin': MacServiceManager}
        if sys.platform not in managers:
            raise RuntimeError('Service installation is unsupported on this platform')

        return managers[sys.platform](directory)

    def __init__(self, directory):
        self._directory = directory
        executable = Path(sys.executable)
        if getattr(sys, 'frozen', False):
            self._command = [str(executable)]
        else:
            self._command = [str(executable), '-m', 'local_mcp_gateway.CLI']

        self._command += ['--data-dir', str(directory.path), 'start']

    def _run(self, *args, **kwargs):
        if sys.platform == 'win32':
            kwargs['creationflags'] = subprocess.CREATE_NO_WINDOW

        return subprocess.run(args, check=True, text=True, **kwargs)

    @property
    @abstractmethod
    def installed(self):
        raise NotImplementedError

    @abstractmethod
    def install(self):
        raise NotImplementedError

    @abstractmethod
    def uninstall(self):
        raise NotImplementedError


class LinuxServiceManager(ServiceManager):
    _UNIT = 'local-mcp-gateway.service'

    @classmethod
    def _quote(cls, argument):
        return '"' + argument.replace('\\', '\\\\').replace('"', '\\"').replace('%', '%%').replace('$', '$$') + '"'

    def __init__(self, directory):
        super().__init__(directory)
        self._path = Path.home() / '.config' / 'systemd' / 'user' / self._UNIT

    @property
    def installed(self):
        return self._path.is_file()

    def install(self):
        self._path.parent.mkdir(parents=True, exist_ok=True)
        command = ' '.join(self._quote(argument) for argument in self._command)
        self._path.write_text(f'[Unit]\nDescription=Local MCP Gateway\n\n[Service]\nExecStart={command}\n'
                              'Restart=on-failure\nRestartSec=3\n\n[Install]\nWantedBy=default.target\n',
                              encoding='utf-8')

        self._run('systemctl', '--user', 'daemon-reload')
        self._run('systemctl', '--user', 'enable', '--now', self._UNIT)

    def uninstall(self):
        self._run('systemctl', '--user', 'disable', '--now', self._UNIT)
        self._path.unlink()
        self._run('systemctl', '--user', 'daemon-reload')


class MacServiceManager(ServiceManager):
    _LABEL = 'org.local-mcp-gateway'

    def __init__(self, directory):
        super().__init__(directory)
        self._path = Path.home() / 'Library' / 'LaunchAgents' / f'{self._LABEL}.plist'
        self._domain = f'gui/{os.getuid()}'

    @property
    def installed(self):
        return self._path.is_file()

    def install(self):
        if self._path.exists():
            raise ValueError('Service already installed; uninstall it before reinstalling')

        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open('wb') as output:
            plistlib.dump({'Label': self._LABEL, 'ProgramArguments': self._command,
                           'RunAtLoad': True, 'KeepAlive': True, 'ThrottleInterval': 5}, output)

        self._run('launchctl', 'bootstrap', self._domain, str(self._path))

    def uninstall(self):
        self._run('launchctl', 'bootout', f'{self._domain}/{self._LABEL}')
        self._path.unlink()


class WindowsServiceManager(ServiceManager):
    _TASK_PREFIX = 'Local-MCP-Gateway-'

    def _userSID(self):
        result = self._run('whoami', '/user', '/fo', 'csv', '/nh', capture_output=True)
        return next(csv.reader(result.stdout.strip().splitlines()))[1]

    def __init__(self, directory):
        super().__init__(directory)
        self._sid = self._userSID()
        self._taskName = self._TASK_PREFIX + self._sid

    @property
    def _taskQuery(self):
        return f"Get-ScheduledTask | Where-Object {{ $_.TaskName -eq '{self._taskName}' -and $_.TaskPath -eq '\\' }}"

    @property
    def installed(self):
        script = f"$ErrorActionPreference = 'Stop'; @({self._taskQuery}).Count"
        result = self._run('powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script, capture_output=True)
        return int(result.stdout.strip()) > 0

    def _buildTask(self):
        sid = self._sid
        root = ET.Element('Task', {'version': '1.2', 'xmlns': 'http://schemas.microsoft.com/windows/2004/02/mit/task'})

        triggers = ET.SubElement(root, 'Triggers')
        trigger = ET.SubElement(triggers, 'LogonTrigger')
        ET.SubElement(trigger, 'Enabled').text = 'true'
        ET.SubElement(trigger, 'UserId').text = sid

        principals = ET.SubElement(root, 'Principals')
        principal = ET.SubElement(principals, 'Principal', {'id': 'Owner'})
        ET.SubElement(principal, 'UserId').text = sid
        ET.SubElement(principal, 'LogonType').text = 'InteractiveToken'
        ET.SubElement(principal, 'RunLevel').text = 'LeastPrivilege'

        settings = ET.SubElement(root, 'Settings')
        ET.SubElement(settings, 'MultipleInstancesPolicy').text = 'IgnoreNew'
        ET.SubElement(settings, 'DisallowStartIfOnBatteries').text = 'false'
        ET.SubElement(settings, 'StopIfGoingOnBatteries').text = 'false'
        ET.SubElement(settings, 'ExecutionTimeLimit').text = 'PT0S'

        actions = ET.SubElement(root, 'Actions', {'Context': 'Owner'})
        action = ET.SubElement(actions, 'Exec')
        executable = Path(self._command[0])
        background = executable.with_name('mcp-gateway-background.exe' if getattr(sys, 'frozen', False) else 'pythonw.exe')
        ET.SubElement(action, 'Command').text = str(background if background.is_file() else executable)
        ET.SubElement(action, 'Arguments').text = subprocess.list2cmdline(self._command[1:])

        return root

    def uninstall(self):
        script = f"""
$ErrorActionPreference = 'Stop'
$task = {self._taskQuery}
if ($null -ne $task) {{
    if ($task.State -eq 'Running') {{
        Stop-ScheduledTask -InputObject $task
    }}
    Unregister-ScheduledTask -InputObject $task -Confirm:$false
}}
"""
        self._run('powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script)

    def install(self):
        self.uninstall()
        task = self._buildTask()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'Task.xml'
            ET.ElementTree(task).write(path, encoding='utf-16', xml_declaration=True)
            self._run('schtasks', '/Create', '/TN', self._taskName, '/XML', str(path), '/F')

        self._run('schtasks', '/Run', '/TN', self._taskName)
