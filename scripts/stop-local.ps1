[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'ops\common.ps1')

try {
    $adminStopped = Stop-ProjectAdminProcess
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        if ($adminStopped) { Write-Output 'PASS: project admin process stopped; Docker CLI is unavailable, so Compose services were not changed.' }
        else { Write-Output 'BLOCKED: Docker CLI is unavailable; Compose services were not changed.' }
        exit 1
    }
    $server = Invoke-CampusNativeCommand -Command 'docker' -Arguments @('info', '--format', '{{.OSType}}')
    if ($server.ExitCode -ne 0 -or ([string]($server.Output -join '')).Trim() -ne 'linux') {
        if ($adminStopped) { Write-Output 'PASS: project admin process stopped; Docker Desktop is unavailable, so Compose services were not changed.' }
        else { Write-Output 'BLOCKED: Docker Desktop is unavailable; Compose services were not changed.' }
        exit 1
    }

    $containers = @(Get-ProjectContainers)
    if ($containers.Count -eq 0) {
        Write-Output 'PASS: local project is already stopped; no containers or volumes were removed.'
        exit 0
    }
    $ordered = @('app', 'migrate', 'db')
    foreach ($service in $ordered) {
        foreach ($container in @($containers | Where-Object { $_.Service -eq $service -and $_.State -eq 'running' })) {
            $stop = Invoke-CampusNativeCommand -Command 'docker' -Arguments @('stop', '--time', '30', $container.Id)
            if ($stop.ExitCode -ne 0) {
                throw 'A verified project container did not stop cleanly. Data volumes were not removed.'
            }
        }
    }
    foreach ($container in $containers) {
        $inspection = Invoke-CampusNativeCommand -Command 'docker' -Arguments @('inspect', $container.Id)
        if ($inspection.ExitCode -ne 0) { throw 'A project container could not be independently checked after stop.' }
        $checked = @(($inspection.Output -join "`n") | ConvertFrom-Json)[0]
        if ($checked.State.Status -eq 'running') { throw 'A project container is still running; no volumes were removed.' }
    }
    Write-Output 'PASS: project admin and Compose services are stopped. Database and photo volumes remain intact.'
}
catch {
    Write-Output ('FAILED: ' + $_.Exception.Message)
    exit 1
}
