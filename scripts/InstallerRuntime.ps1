# SPDX-License-Identifier: Apache-2.0
# Runtime checks used by the Windows installer. Stopping a scheduled task does not wait for its process to exit,
# and files of a running executable cannot be deleted, so setup confirms the previous runtime has exited before
# replacing it. Exit codes: 0 = yes / exited, 2 = no / still running, 1 = the check itself failed.
param(
    [Parameter(Mandatory)][ValidateSet('ServiceInstalled', 'WaitForExit')][string] $Action,
    [string] $InstallDirectory,
    [int] $TimeoutSeconds = 60
)

$ErrorActionPreference = 'Stop'

class InstallerRuntime {
    [string] $Root

    InstallerRuntime([string] $installDirectory) {
        $this.Root = [IO.Path]::GetFullPath($installDirectory).TrimEnd('\') + '\'
    }

    static [bool] ServiceInstalled() {
        $taskName = 'local-mcp-gateway-' + [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
        $tasks = @(Get-ScheduledTask | Where-Object { $_.TaskName -eq $taskName -and $_.TaskPath -eq '\' })

        return $tasks.Count -gt 0
    }

    [object[]] RunningProcesses() {
        $prefix = $this.Root
        return @(Get-Process | Where-Object { $_.Path -and $_.Path.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase) })
    }

    [bool] WaitForExit([int] $timeoutSeconds) {
        $deadline = (Get-Date).AddSeconds($timeoutSeconds)
        while ($this.RunningProcesses().Count -gt 0) {
            if ((Get-Date) -ge $deadline) {
                return $false
            }

            Start-Sleep -Milliseconds 250
        }

        return $true
    }
}

try {
    if ($Action -eq 'ServiceInstalled') {
        $result = [InstallerRuntime]::ServiceInstalled()
    } else {
        $result = [InstallerRuntime]::new($InstallDirectory).WaitForExit($TimeoutSeconds)
    }
} catch {
    exit 1
}

if ($result) {
    exit 0
}

exit 2
