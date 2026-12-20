# Shared strict SSH tunnel handling. The local guard records ownership by PID
# and process creation time, so a recycled PID is never used to stop a process.
function Get-CampusAdminTunnelIdentity($Config, [string]$Target, [int]$ProcessId, [string]$ExpectedStart) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId" -ErrorAction Stop
    if (-not $process) { return }
    if ($ExpectedStart -and (!$process.CreationDate -or $ExpectedStart -cne $process.CreationDate.ToUniversalTime().ToString('o'))) { return }
    if ($process.Name -ne 'ssh.exe' -or -not $process.CommandLine -or -not $process.CreationDate) {
        throw 'The local tunnel process is not the expected OpenSSH process.'
    }
    $argv = @([regex]::Matches($process.CommandLine, '"[^"]*"|[^\s"]+') | ForEach-Object { $_.Value.Trim('"') })
    $sshOptions = @{}
    $forward = $null
    $identity = $null
    $destination = $null
    $forwardOnly = $false
    $allowedOptions = @('IdentitiesOnly','BatchMode','StrictHostKeyChecking','HostKeyAlgorithms','UserKnownHostsFile',
        'GlobalKnownHostsFile','UpdateHostKeys','HostKeyAlias','ConnectTimeout','ExitOnForwardFailure',
        'ServerAliveInterval','ServerAliveCountMax')
    for ($i = 1; $i -lt $argv.Count; $i++) {
        switch -CaseSensitive ($argv[$i]) {
            '-o' {
                $i++
                if ($i -ge $argv.Count -or $argv[$i] -notmatch '^([^=]+)=(.+)$' -or
                    $Matches[1] -notin $allowedOptions -or $sshOptions.ContainsKey($Matches[1])) {
                    throw 'The local tunnel has ambiguous SSH options.'
                }
                $sshOptions[$Matches[1]] = $Matches[2]
            }
            '-i' { $i++; $identity = $argv[$i] }
            '-L' {
                if ($forward) { throw 'The local tunnel has multiple port forwards.' }
                $i++
                $forward = $argv[$i]
            }
            '-N' { $forwardOnly = $true }
            '-T' {}
            default {
                if ($destination -or $i -ne ($argv.Count - 1)) { throw 'The local tunnel has unexpected SSH arguments.' }
                $destination = $argv[$i]
            }
        }
    }
    if ($destination -cne $Target -or $identity -ne $Config.privateKeyPath -or -not $forwardOnly -or
        $forward -notin @('127.0.0.1:18001:127.0.0.1:8001','18001:127.0.0.1:8001') -or
        $sshOptions['StrictHostKeyChecking'] -ne 'yes' -or $sshOptions['IdentitiesOnly'] -ne 'yes' -or
        $sshOptions['HostKeyAlias'] -cne 'campus-lf-project' -or
        $sshOptions['UserKnownHostsFile'] -ne $Config.knownHostsFile -or
        ($sshOptions.ContainsKey('GlobalKnownHostsFile') -and $sshOptions['GlobalKnownHostsFile'] -ne 'NUL') -or
        ($sshOptions.ContainsKey('UpdateHostKeys') -and $sshOptions['UpdateHostKeys'] -ne 'no')) {
        throw 'The local port owner is not the expected strict project tunnel.'
    }
    [pscustomobject]@{ ProcessId = $ProcessId; StartedAtUtc = $process.CreationDate.ToUniversalTime().ToString('o') }
}

function Get-CampusAdminListener {
    $listeners = @(Get-NetTCPConnection -LocalPort 18001 -State Listen -ErrorAction SilentlyContinue)
    if (-not $listeners.Count) { return }
    $owners = @($listeners.OwningProcess | Select-Object -Unique)
    if ($owners.Count -ne 1 -or '127.0.0.1' -notin $listeners.LocalAddress -or
        @($listeners | Where-Object { $_.LocalAddress -notin @('127.0.0.1','::1') }).Count) {
        throw 'Local port 18001 does not have one loopback-only listener. Resolve it before opening the admin tunnel.'
    }
    [int]$owners[0]
}

function Start-CampusAdminTunnel($Session) {
    if (Get-CampusAdminListener) { throw 'Local port 18001 is already in use.' }
    $options = $Session.Options + @('-o','ExitOnForwardFailure=yes','-o','ServerAliveInterval=10',
        '-o','ServerAliveCountMax=2','-N','-L','127.0.0.1:18001:127.0.0.1:8001',$Session.Target)
    $quoted = $options | ForEach-Object { '"' + $_ + '"' }
    Start-Process -FilePath (Get-Command ssh).Source -ArgumentList $quoted -WindowStyle Hidden -PassThru
}

function Wait-CampusAdminTunnel($Process) {
    for ($i=0; $i -lt 32 -and -not $Process.HasExited; $i++) {
        $owner = Get-CampusAdminListener
        if ($owner -eq $Process.Id) { return }
        if ($owner) { throw 'Another process acquired local port 18001.' }
        Start-Sleep -Milliseconds 250
    }
    throw 'The strict SSH admin tunnel did not open local port 18001.'
}

function Test-CampusAdminChallenge {
    try {
        $response = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:18001/admin' -TimeoutSec 6
        $status = [int]$response.StatusCode
    } catch {
        if (-not $_.Exception.PSObject.Properties['Response'] -or -not $_.Exception.Response) { throw }
        $status = [int]$_.Exception.Response.StatusCode
        $response = $_.Exception.Response
    }
    $header = if ($response.Headers -is [System.Net.Http.Headers.HttpResponseHeaders]) {
        $response.Headers.WwwAuthenticate -join ','
    } else { [string]$response.Headers['WWW-Authenticate'] }
    if ($status -ne 401 -or $header -notmatch '(^|[,\s])Basic(?:\s|$)') {
        throw 'The loopback admin route did not return the expected HTTP 401 Basic challenge.'
    }
}

function Stop-CampusRecordedAdminTunnel($Config, $State) {
    $pidEntry = $State.PSObject.Properties['TunnelProcessId']
    if (-not $pidEntry -or -not $pidEntry.Value) { return }
    $process = Get-Process -Id ([int]$pidEntry.Value) -ErrorAction SilentlyContinue
    if (-not $process) { return }
    $stamp = $State.PSObject.Properties['TunnelStartedAtUtc']
    $address = if ($State.PSObject.Properties['TunnelPublicIp'] -and $State.TunnelPublicIp) {
        $State.TunnelPublicIp
    } else { $State.PublicIp }
    $expected = if ($stamp) { [string]$stamp.Value }
    $identity = Get-CampusAdminTunnelIdentity $Config "$($Config.sshUser)@$address" $process.Id $expected
    if (-not $identity) { return }
    $process.Kill()
    if (-not $process.WaitForExit(3000)) { throw 'The recorded strict SSH tunnel did not exit.' }
}
