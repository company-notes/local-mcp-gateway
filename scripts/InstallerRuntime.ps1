# SPDX-License-Identifier: Apache-2.0
# Runtime checks used by the Windows installer. Stopping a scheduled task does not wait for its process to exit,
# and files of a running executable cannot be deleted, so setup confirms the previous runtime has exited before
# replacing it. Exit codes: 0 = yes / exited, 2 = no / still running, 1 = the check itself failed (an
# unhandled error ends the script with 1).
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

    static [bool] IsServiceInstalled() {
        $taskName = 'local-mcp-gateway-' + [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
        $tasks = @(Get-ScheduledTask | Where-Object { $_.TaskName -eq $taskName -and $_.TaskPath -eq '\' })

        return $tasks.Count -gt 0
    }

    [object[]] FindRunningProcesses() {
        $prefix = $this.Root
        return @(Get-Process | Where-Object { $_.Path -and $_.Path.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase) })
    }

    [bool] WaitForExit([int] $timeoutSeconds) {
        $deadline = (Get-Date).AddSeconds($timeoutSeconds)
        while ($this.FindRunningProcesses().Count -gt 0) {
            if ((Get-Date) -ge $deadline) {
                return $false
            }

            Start-Sleep -Milliseconds 250
        }

        return $true
    }
}

if ($Action -eq 'ServiceInstalled') {
    $result = [InstallerRuntime]::IsServiceInstalled()
} else {
    $result = [InstallerRuntime]::new($InstallDirectory).WaitForExit($TimeoutSeconds)
}

if ($result) {
    exit 0
}

exit 2
