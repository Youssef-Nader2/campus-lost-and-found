[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'High')]
param([switch]$StopPreexistingInstance)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'ops\common.ps1')

function Invoke-StrictProjectSshStop {
    param([object]$Config, [string]$PublicIp)
    if (-not (Get-Command ssh -ErrorAction SilentlyContinue) -or -not (Get-Command ssh-keygen -ErrorAction SilentlyContinue)) { return $false }
    $alias = 'campus-lf-project'
    if (-not (Test-CampusTrustedEd25519HostKey -KnownHostsFile $Config.knownHostsFile)) { return $false }
    $script = @'
set +e
systemctl stop campus-lf-admin.service >/dev/null 2>&1
admin=$?
systemctl stop nginx >/dev/null 2>&1
nginx=$?
systemctl stop campus-lf-compose.service >/dev/null 2>&1
compose=$?
if [ "$nginx" -ne 0 ] || [ "$compose" -ne 0 ]; then exit 1; fi
exit 0
'@
    $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($script))
    $remoteCommand = "printf '%s' '$encoded' | base64 -d | sudo -n bash -s"
    $arguments = @(
        '-i', $Config.privateKeyPath,
        '-o', 'IdentitiesOnly=yes',
        '-o', 'BatchMode=yes',
        '-o', 'StrictHostKeyChecking=yes',
        '-o', "UserKnownHostsFile=$($Config.knownHostsFile)",
        '-o', "HostKeyAlias=$alias",
        "$($Config.sshUser)@$PublicIp",
        $remoteCommand
    )
    $sshResult = Invoke-CampusNativeCommand -Command 'ssh' -Arguments $arguments
    return ($sshResult.ExitCode -eq 0)
}

function Stop-OwnedTunnel {
    param([object]$State)
    $tunnelProcess = $State.PSObject.Properties['TunnelProcessId']
    if (-not $tunnelProcess -or -not $tunnelProcess.Value) { return $true }
    $process = Get-Process -Id ([int]$State.TunnelProcessId) -ErrorAction SilentlyContinue
    if (-not $process) { return $true }
    $cim = Get-CimInstance Win32_Process -Filter "ProcessId = $([int]$State.TunnelProcessId)" -ErrorAction Stop
    $command = [string]$cim.CommandLine
    if ($cim.Name -ne 'ssh.exe' -or $command -notmatch '(?i)-L\s+(?:127\.0\.0\.1:)?18001:127\.0\.0\.1:8001' -or $command -notmatch 'campus-lf-project') {
        throw 'The recorded tunnel PID does not match the project strict-SSH tunnel; it was not stopped.'
    }
    Stop-Process -Id $process.Id -ErrorAction Stop
    return (-not (Get-Process -Id $process.Id -ErrorAction SilentlyContinue))
}

function Get-CurrentProjectInstance {
    param([object]$Config)
    $response = Invoke-CampusAwsJson -Arguments @('ec2', 'describe-instances', '--instance-ids', [string]$Config.instanceId)
    $instances = @($response.Reservations | ForEach-Object { $_.Instances })
    if ($instances.Count -ne 1 -or $instances[0].InstanceType -ne 't3.small' -or $instances[0].VpcId -ne $Config.vpcId -or $instances[0].SubnetId -ne $Config.subnetId) {
        throw 'The exact project EC2 identity check failed; no stop was issued.'
    }
    return $instances[0]
}

$config = $null
$statePath = Join-Path $env:LOCALAPPDATA 'CampusLostFound\member5-run-state.json'
try {
    $config = Read-CampusResourceConfig
    Assert-CampusAwsEnvironment
    if (-not (Test-Path -LiteralPath $statePath -PathType Leaf)) {
        # A second stop is a safe no-op only when live reads prove the instance is
        # already stopped and the exact original SSH-only ingress baseline exists.
        $baseline = [IO.File]::ReadAllText([string]$config.approvedSshCidrFile).Trim()
        if ($baseline -notmatch '^\d{1,3}(\.\d{1,3}){3}/32$') {
            throw 'No private run record exists and the saved SSH baseline is invalid; no changes were attempted.'
        }
        $alreadyStopped = Get-CurrentProjectInstance -Config $config
        $currentRules = Invoke-CampusAwsJson -Arguments @('ec2', 'describe-security-group-rules', '--filters', "Name=group-id,Values=$($config.securityGroupId)")
        $currentIngress = @($currentRules.SecurityGroupRules | Where-Object { -not $_.IsEgress })
        $baselineMatches = ($currentIngress.Count -eq 1 -and $currentIngress[0].IpProtocol -eq 'tcp' -and $currentIngress[0].FromPort -eq 22 -and $currentIngress[0].ToPort -eq 22 -and $currentIngress[0].CidrIpv4 -eq $baseline)
        if ($alreadyStopped.State.Name -eq 'stopped' -and $baselineMatches) {
            Write-Output 'PASS: project is already stopped and the exact SSH-only baseline is restored; no resources were changed.'
            return
        }
        throw 'No private run record exists and live state is not the verified stopped baseline; no AWS changes were attempted.'
    }
    try { $state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json }
    catch { throw 'Private start-run record is unreadable; no AWS changes were attempted.' }
    if ($state.InstanceId -ne $config.instanceId -or $state.SecurityGroupId -ne $config.securityGroupId -or $state.Schema -ne 1) {
        throw 'Private run record does not match the configured project resources; no AWS changes were attempted.'
    }
    if ([string]::IsNullOrWhiteSpace([string]$state.BaselineSshCidr) -or $state.BaselineSshCidr -notmatch '^\d{1,3}(\.\d{1,3}){3}/32$') {
        throw 'Private run record has no valid saved SSH baseline; no rules were changed.'
    }
    if (-not $PSCmdlet.ShouldProcess('existing project EC2 and recorded temporary ingress', 'Stop project services, restore SSH baseline, and stop only the owned instance')) { return }

    $instance = Get-CurrentProjectInstance -Config $config
    $remoteStopped = $true
    if ($instance.State.Name -eq 'running') {
        if ($instance.PublicIpAddress) {
            $remoteStopped = Invoke-StrictProjectSshStop -Config $config -PublicIp ([string]$instance.PublicIpAddress)
        }
        else { $remoteStopped = $false }
    }
    $tunnelStopped = Stop-OwnedTunnel -State $state

    $ruleIds = @($state.AddedRuleIds | Where-Object { $_ -match '^sgr-[0-9a-f]{8,17}$' })
    if (@($state.AddedRuleIds).Count -ne $ruleIds.Count) { throw 'Private cleanup record contains an invalid security-group rule selector.' }
    if ($ruleIds.Count -gt 0) {
        Invoke-CampusAwsJson -Arguments (@('ec2', 'revoke-security-group-ingress', '--group-id', [string]$config.securityGroupId, '--security-group-rule-ids') + $ruleIds) | Out-Null
    }
    $rules = Invoke-CampusAwsJson -Arguments @('ec2', 'describe-security-group-rules', '--filters', "Name=group-id,Values=$($config.securityGroupId)")
    $remaining = @($rules.SecurityGroupRules | Where-Object { -not $_.IsEgress })
    if ($remaining.Count -ne 1 -or $remaining[0].IpProtocol -ne 'tcp' -or $remaining[0].FromPort -ne 22 -or $remaining[0].ToPort -ne 22 -or $remaining[0].CidrIpv4 -ne $state.BaselineSshCidr) {
        throw 'Security group did not return to the exact saved SSH baseline.'
    }

    $shouldStop = [bool]$state.StartedByThisRun -or [bool]$StopPreexistingInstance
    if ($shouldStop -and $instance.State.Name -ne 'stopped') {
        Invoke-CampusAwsJson -Arguments @('ec2', 'stop-instances', '--instance-ids', [string]$config.instanceId) | Out-Null
        $stopped = $false
        for ($attempt = 0; $attempt -lt 40; $attempt++) {
            $check = Get-CurrentProjectInstance -Config $config
            if ($check.State.Name -eq 'stopped') { $stopped = $true; break }
            Start-Sleep -Seconds 10
        }
        if (-not $stopped) { throw 'EC2 did not reach stopped state within the bounded wait.' }
    }
    elseif (-not $shouldStop -and $instance.State.Name -eq 'running') {
        if (-not $remoteStopped) { throw 'The previously running EC2 could not be safely reached for service shutdown; it was left running and the private run record was retained.' }
        Write-Output 'PRESERVED: instance was running before this script and remains running; pass -StopPreexistingInstance only when its owner confirms it is idle.'
    }

    $final = Get-CurrentProjectInstance -Config $config
    if ($shouldStop -and $final.State.Name -ne 'stopped') { throw 'Independent stopped-state verification failed.' }
    if (-not $remoteStopped -and $final.State.Name -eq 'running') { throw 'Services were not confirmed stopped; the private run record was retained.' }
    if (-not $tunnelStopped) { throw 'The recorded project tunnel did not stop; the private run record was retained.' }
    Remove-Item -LiteralPath $statePath -ErrorAction Stop
    Write-Output 'PASS: project ingress baseline restored and cleanup verified. Retained EBS, snapshot, S3, and instance resources were not deleted.'
}
catch {
    Write-Output ('FAILED/BLOCKED: ' + $_.Exception.Message)
    exit 1
}
