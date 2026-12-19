# SPDX-License-Identifier: Apache-2.0
# Upgrade scenario: a configured gateway whose background service runs keeps running, on one complete runtime,
# after setup upgrades it in place. Setup uses the default data directory, so this runs only on a machine without
# a gateway installation (for example a CI runner).
param(
    [Parameter(Mandatory)][string] $Setup,
    [Parameter(Mandatory)][string] $InstallDirectory
)

$ErrorActionPreference = 'Stop'

class UpgradeScenario {
    [string] $Setup
    [string] $InstallDirectory
    [string] $DataDirectory
    [int] $Port

    UpgradeScenario([string] $setup, [string] $installDirectory) {
        $this.Setup = [IO.Path]::GetFullPath($setup)
        $this.InstallDirectory = [IO.Path]::GetFullPath($installDirectory)
        $this.DataDirectory = Join-Path $env:LOCALAPPDATA 'LocalMCPGateway'

        $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
        $listener.Start()
        $this.Port = $listener.LocalEndpoint.Port
        $listener.Stop()
    }

    [void] RunSetup() {
        $process = Start-Process -FilePath $this.Setup -ArgumentList "/S /D=$($this.InstallDirectory)" -Wait -PassThru
        if ($process.ExitCode -ne 0) {
            throw "Setup failed: $($process.ExitCode)"
        }
    }

    [void] InvokeGateway([string[]] $arguments) {
        & (Join-Path $this.InstallDirectory 'mcp-gateway.exe') @arguments | Out-Null
        if ($LASTEXITCODE -ne 0) {
            throw "Gateway command failed: $($arguments -join ' ')"
        }
    }

    [bool] IsListening() {
        $client = [Net.Sockets.TcpClient]::new()
        try {
            return $client.ConnectAsync('127.0.0.1', $this.Port).Wait(250) -and $client.Connected
        } catch {
            return $false
        } finally {
            $client.Dispose()
        }
    }

    [void] WaitListening([string] $message) {
        $deadline = (Get-Date).AddSeconds(30)
        while (-not $this.IsListening()) {
            if ((Get-Date) -ge $deadline) {
                throw $message
            }

            Start-Sleep -Milliseconds 200
        }
    }

    [void] AssertSingleRuntime([string] $relativePath) {
        $runtimes = @(Get-ChildItem -Path (Join-Path $this.InstallDirectory $relativePath) -Filter 'python3*.dll' |
            Where-Object { $_.Name -ne 'python3.dll' })
        if ($runtimes.Count -ne 1) {
            throw "Mixed or missing Python runtime in ${relativePath}: $($runtimes.Name -join ', ')"
        }
    }

    [void] Run() {
        if (Test-Path (Join-Path $this.DataDirectory 'config.json')) {
            throw 'Run the upgrade scenario on a machine without a gateway installation'
        }

        try {
            $this.RunSetup()
            $this.InvokeGateway(@('configure', '--public-url', 'https://gateway.example.test', '--port', "$($this.Port)"))
            $this.InvokeGateway(@('service', 'install'))
            $this.WaitListening('The background service did not start before the upgrade')

            $this.RunSetup()
            $this.WaitListening('The background service did not run again after the upgrade')
            $this.AssertSingleRuntime('_internal')
            $this.AssertSingleRuntime('providers/Cloudflare/ConnectorRunner/_internal')
        } finally {
            $uninstaller = Join-Path $this.InstallDirectory 'Uninstall.exe'
            if (Test-Path $uninstaller) {
                $process = Start-Process -FilePath $uninstaller -ArgumentList '/S' -Wait -PassThru
                if ($process.ExitCode -ne 0) {
                    throw "Uninstall failed: $($process.ExitCode)"
                }
            }

            if (Test-Path $this.DataDirectory) {
                Remove-Item -Recurse -Force $this.DataDirectory
            }
        }

        if ($this.IsListening()) {
            throw 'The background service still runs after uninstall'
        }
    }
}

[UpgradeScenario]::new($Setup, $InstallDirectory).Run()
Write-Output 'Upgrade scenario passed'
