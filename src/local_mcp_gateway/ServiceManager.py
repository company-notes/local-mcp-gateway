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
        executable = Path(sys.executable)
        if sys.platform == 'win32':
            background = executable.with_name('mcp-gateway-background.exe' if getattr(sys, 'frozen', False) else 'pythonw.exe')
            if background.is_file():
                executable = background

        command = [str(executable)]
        if not getattr(sys, 'frozen', False):
            command += ['-m', 'local_mcp_gateway.CLI']

        command += ['--data-dir', str(directory.path), 'start']
        return cls.forCommand('local-mcp-gateway', 'Local MCP Gateway', command)

    @classmethod
    def forCommand(cls, serviceID, description, command):
        managers = {'win32': WindowsServiceManager, 'linux': LinuxServiceManager, 'darwin': MacServiceManager}
        if sys.platform not in managers:
            raise RuntimeError('Service installation is unsupported on this platform')

        return managers[sys.platform](serviceID, description, command)

    def __init__(self, serviceID, description, command):
        self._serviceID = serviceID
        self._description = description
        self._command = command

    def _run(self, *args, **kwargs):
        if sys.platform == 'win32':
            kwargs['creationflags'] = subprocess.CREATE_NO_WINDOW

        kwargs.setdefault('capture_output', True)

        return subprocess.run(args, check=True, text=True, **kwargs)

    @property
    @abstractmethod
    def installed(self):
        raise NotImplementedError

    @abstractmethod
    def install(self):
        raise NotImplementedError

    @abstractmethod
    def start(self):
        raise NotImplementedError

    @abstractmethod
    def uninstall(self):
        raise NotImplementedError


class LinuxServiceManager(ServiceManager):
    @classmethod
    def _quote(cls, argument):
        return '"' + argument.replace('\\', '\\\\').replace('"', '\\"').replace('%', '%%').replace('$', '$$') + '"'

    def __init__(self, serviceID, description, command):
        super().__init__(serviceID, description, command)
        self._unit = serviceID + '.service'
        self._path = Path.home() / '.config' / 'systemd' / 'user' / self._unit

    @property
    def installed(self):
        return self._path.is_file()

    def install(self):
        self._path.parent.mkdir(parents=True, exist_ok=True)
        command = ' '.join(self._quote(argument) for argument in self._command)
        self._path.write_text(f'[Unit]\nDescription={self._description}\n\n[Service]\nExecStart={command}\n'
                              'Restart=on-failure\nRestartSec=3\n\n[Install]\nWantedBy=default.target\n',
                              encoding='utf-8')

        self._run('systemctl', '--user', 'daemon-reload')
        self._run('systemctl', '--user', 'enable', '--now', self._unit)

    def start(self):
        self._run('systemctl', '--user', 'start', self._unit)

    def uninstall(self):
        if not self.installed:
            return

        self._run('systemctl', '--user', 'disable', '--now', self._unit)
        self._path.unlink()
        self._run('systemctl', '--user', 'daemon-reload')


class MacServiceManager(ServiceManager):
    def __init__(self, serviceID, description, command):
        super().__init__(serviceID, description, command)
        self._label = 'org.' + serviceID
        self._path = Path.home() / 'Library' / 'LaunchAgents' / f'{self._label}.plist'
        self._domain = f'gui/{os.getuid()}'

    @property
    def installed(self):
        return self._path.is_file()

    def install(self):
        if self._path.exists():
            raise ValueError('Service already installed; uninstall it before reinstalling')

        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open('wb') as output:
            plistlib.dump({'Label': self._label, 'ProgramArguments': self._command,
                           'RunAtLoad': True, 'KeepAlive': True, 'ThrottleInterval': 5}, output)

        self._run('launchctl', 'bootstrap', self._domain, str(self._path))

    def start(self):
        self._run('launchctl', 'kickstart', f'{self._domain}/{self._label}')

    def uninstall(self):
        if not self.installed:
            return

        self._run('launchctl', 'bootout', f'{self._domain}/{self._label}')
        self._path.unlink()


class WindowsServiceManager(ServiceManager):
    def _userSID(self):
        result = self._run('whoami', '/user', '/fo', 'csv', '/nh', capture_output=True)
        return next(csv.reader(result.stdout.strip().splitlines()))[1]

    def __init__(self, serviceID, description, command):
        super().__init__(serviceID, description, command)
        self._sid = self._userSID()
        self._taskName = serviceID + '-' + self._sid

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
        ET.SubElement(action, 'Command').text = self._command[0]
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

        self.start()

    def start(self):
        self._run('schtasks', '/Run', '/TN', self._taskName)
