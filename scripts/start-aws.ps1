[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'High')]
param([switch]$StartAdmin)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'ops\common.ps1')

function Get-ExactInstance {
    param([object]$Config)
    $response = Invoke-CampusAwsJson -Arguments @('ec2', 'describe-instances', '--instance-ids', [string]$Config.instanceId)
    $instances = @($response.Reservations | ForEach-Object { $_.Instances })
    if ($instances.Count -ne 1) { throw 'The private instance selector did not identify exactly one EC2 instance.' }
    $instance = $instances[0]
    if ($instance.InstanceType -ne 't3.small' -or $instance.VpcId -ne $Config.vpcId -or $instance.SubnetId -ne $Config.subnetId -or @($instance.SecurityGroups | Where-Object { $_.GroupId -eq $Config.securityGroupId }).Count -ne 1) {
        throw 'EC2 identity, network, or instance-type verification failed.'
    }
    return $instance
}

function Get-ExternalIPv4 {
    try { $address = ([string](Invoke-RestMethod -Uri 'https://checkip.amazonaws.com' -TimeoutSec 10)).Trim() }
    catch { throw 'Could not obtain the current public IPv4; no AWS changes were made.' }
    $parsed = $null
    if (-not [Net.IPAddress]::TryParse($address, [ref]$parsed) -or $parsed.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork) {
        throw 'The current public source was not a valid IPv4 address; no AWS changes were made.'
    }
    return $parsed.ToString() + '/32'
}

function Wait-InstanceHealthy {
    param([object]$Config, [int]$Attempts = 60)
    for ($attempt = 0; $attempt -lt $Attempts; $attempt++) {
        $instance = Get-ExactInstance -Config $Config
        if ($instance.State.Name -eq 'running') {
            $status = Invoke-CampusAwsJson -Arguments @('ec2', 'describe-instance-status', '--instance-ids', [string]$Config.instanceId, '--include-all-instances')
            $items = @($status.InstanceStatuses)
            if ($items.Count -eq 1 -and $items[0].InstanceStatus.Status -eq 'ok' -and $items[0].SystemStatus.Status -eq 'ok') { return $instance }
        }
        Start-Sleep -Seconds 10
    }
    throw 'EC2 did not reach healthy status within the bounded ten-minute wait.'
}

function Write-RunState {
    param([object]$State, [string]$Path)
    Write-CampusPrivateJson -Path $Path -Value $State
}

function Invoke-TemporaryRuleCleanup {
    param([object]$State)
    $ruleIds = @($State.AddedRuleIds | Where-Object { $_ })
    if ($ruleIds.Count -eq 0) { return $true }
    try {
        Invoke-CampusAwsJson -Arguments (@('ec2', 'revoke-security-group-ingress', '--group-id', [string]$State.SecurityGroupId, '--security-group-rule-ids') + $ruleIds) | Out-Null
        return $true
    }
    catch { return $false }
}

function Invoke-ProjectIngressAuthorization {
    param([object]$Config, [hashtable]$Permission)

    # Windows PowerShell 5.1 strips JSON double quotes while marshaling native
    # arguments. Use a short-lived, ACL-restricted file so AWS CLI receives the
    # exact JSON array instead of malformed command-line text.
    $inputDirectory = Join-Path $env:LOCALAPPDATA 'CampusLostFound\aws-cli-input'
    if (-not (Test-Path -LiteralPath $inputDirectory)) {
        New-Item -ItemType Directory -Path $inputDirectory -Force | Out-Null
    }
    Set-PrivateAcl -Path $inputDirectory
    $inputPath = Join-Path $inputDirectory ([guid]::NewGuid().ToString('N') + '.json')
    $json = ConvertTo-Json -InputObject @($Permission) -Depth 5 -Compress
    try {
        Write-PrivateText -Path $inputPath -Text ($json + "`n")
        return Invoke-CampusAwsJson -Arguments @(
            'ec2', 'authorize-security-group-ingress',
            '--group-id', [string]$Config.securityGroupId,
            '--ip-permissions', ('file://' + $inputPath)
        )
    }
    finally {
        if (Test-Path -LiteralPath $inputPath -PathType Leaf) {
            [IO.File]::Delete($inputPath)
        }
    }
}

function Invoke-StrictProjectSsh {
    param([object]$Config, [string]$PublicIp, [string]$RemoteScript)
    if (-not (Get-Command ssh -ErrorAction SilentlyContinue) -or -not (Get-Command ssh-keygen -ErrorAction SilentlyContinue)) {
        throw 'OpenSSH client tools are unavailable; no SSH connection was attempted.'
    }
    Set-PrivateAcl -Path $Config.privateKeyPath
    if (-not (Test-CampusTrustedEd25519HostKey -KnownHostsFile $Config.knownHostsFile)) {
        throw 'The trusted ED25519 host-key alias is not present in the private known-hosts file.'
    }
    $alias = 'campus-lf-project'
    $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($RemoteScript))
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
    if ($sshResult.ExitCode -ne 0) {
        $text = [string]($sshResult.CombinedOutput -join ' ')
        if ($text -match 'Host key verification failed|REMOTE HOST IDENTIFICATION HAS CHANGED') {
            throw 'Strict SSH host-key verification failed; no insecure fallback was attempted.'
        }
        throw 'Strict SSH operation failed; raw remote output was suppressed.'
    }
}

$config = $null
$statePath = Join-Path $env:LOCALAPPDATA 'CampusLostFound\member5-run-state.json'
$state = $null
$statePersisted = $false

try {
    $config = Read-CampusResourceConfig
    Assert-CampusAwsEnvironment
    if (Test-Path -LiteralPath $statePath -PathType Leaf) {
        throw 'A prior private AWS run record exists. Run stop-aws.ps1 and verify cleanup before starting again.'
    }
    $approvedCidr = [IO.File]::ReadAllText([string]$config.approvedSshCidrFile).Trim()
    if ($approvedCidr -notmatch '^\d{1,3}(\.\d{1,3}){3}/32$') {
        throw 'The saved SSH source file must contain one approved IPv4 /32.'
    }
    $approvedAddress = $null
    if (-not [Net.IPAddress]::TryParse($approvedCidr.Substring(0, $approvedCidr.Length - 3), [ref]$approvedAddress) -or $approvedAddress.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork) {
        throw 'The saved SSH source file is not a valid IPv4 /32.'
    }
    $null = Get-ExactInstance -Config $config
    $sourceCidr = Get-ExternalIPv4

    $groupResponse = Invoke-CampusAwsJson -Arguments @('ec2', 'describe-security-groups', '--group-ids', [string]$config.securityGroupId)
    $groups = @($groupResponse.SecurityGroups)
    if ($groups.Count -ne 1 -or $groups[0].VpcId -ne $config.vpcId) { throw 'The exact security group is not in the expected project VPC.' }
    $ruleResponse = Invoke-CampusAwsJson -Arguments @('ec2', 'describe-security-group-rules', '--filters', "Name=group-id,Values=$($config.securityGroupId)")
    $ingress = @($ruleResponse.SecurityGroupRules | Where-Object { -not $_.IsEgress })
    if ($ingress.Count -ne 1 -or $ingress[0].IpProtocol -ne 'tcp' -or $ingress[0].FromPort -ne 22 -or $ingress[0].ToPort -ne 22 -or $ingress[0].CidrIpv4 -ne $approvedCidr) {
        throw 'Security group does not match the recorded single-rule SSH baseline; no rules were changed.'
    }

    $volumeResponse = Invoke-CampusAwsJson -Arguments @('ec2', 'describe-volumes', '--volume-ids', [string]$config.dataVolumeId)
    $volumes = @($volumeResponse.Volumes)
    if ($volumes.Count -ne 1 -or -not $volumes[0].Encrypted -or @($volumes[0].Attachments | Where-Object { $_.InstanceId -eq $config.instanceId }).Count -ne 1) {
        throw 'The expected encrypted data volume is not attached to the exact project instance.'
    }

    $instanceBefore = Get-ExactInstance -Config $config
    if ($instanceBefore.State.Name -notin @('stopped', 'running')) {
        throw 'The project instance is changing state; retry after a read-only state check.'
    }
    if (-not $PSCmdlet.ShouldProcess('existing project EC2 and one security group', 'Start the guarded app with operator-scoped temporary ingress')) { return }

    $state = [ordered]@{
        Schema = 1
        InstanceId = [string]$config.instanceId
        SecurityGroupId = [string]$config.securityGroupId
        StartedAtUtc = [DateTime]::UtcNow.ToString('o')
        StartedByThisRun = ($instanceBefore.State.Name -eq 'stopped')
        BaselineSshCidr = $approvedCidr
        OperatorCidr = $sourceCidr
        AddedRuleIds = @()
        PublicIp = ''
        AdminStarted = [bool]$StartAdmin
    }
    Write-RunState -State $state -Path $statePath
    $statePersisted = $true

    if ($sourceCidr -ne $approvedCidr) {
        $sshPermission = @{ IpProtocol = 'tcp'; FromPort = 22; ToPort = 22; IpRanges = @(@{ CidrIp = $sourceCidr; Description = 'Temporary campus-lf operator SSH' }) }
        $sshRule = Invoke-ProjectIngressAuthorization -Config $config -Permission $sshPermission
        $state.AddedRuleIds += [string]$sshRule.SecurityGroupRules[0].SecurityGroupRuleId
        Write-RunState -State $state -Path $statePath
    }
    $webPermission = @{ IpProtocol = 'tcp'; FromPort = 8080; ToPort = 8080; IpRanges = @(@{ CidrIp = $sourceCidr; Description = 'Temporary campus-lf operator web demo' }) }
    $webRule = Invoke-ProjectIngressAuthorization -Config $config -Permission $webPermission
    $state.AddedRuleIds += [string]$webRule.SecurityGroupRules[0].SecurityGroupRuleId
    Write-RunState -State $state -Path $statePath

    if ($instanceBefore.State.Name -eq 'stopped') {
        Invoke-CampusAwsJson -Arguments @('ec2', 'start-instances', '--instance-ids', [string]$config.instanceId) | Out-Null
    }
    $healthyInstance = Wait-InstanceHealthy -Config $config
    if (-not $healthyInstance.PublicIpAddress) { throw 'The existing instance has no ephemeral public IPv4 address.' }
    $publicIp = [string]$healthyInstance.PublicIpAddress
    $state.PublicIp = $publicIp
    Write-RunState -State $state -Path $statePath

    $startAdminFlag = if ($StartAdmin) { 'True' } else { 'False' }
    $remote = @(
        'set -euo pipefail',
        "python3 - '$publicIp' <<'PY'",
        'from pathlib import Path',
        'import sys',
        "path = Path('/opt/campus-lf/.env')",
        'if path.is_symlink() or not path.is_file():',
        '    raise SystemExit(20)',
        "lines = path.read_text(encoding='utf-8').splitlines()",
        "lines = [line for line in lines if not line.startswith('PUBLIC_ORIGIN=')]",
        "lines.append('PUBLIC_ORIGIN=http://' + sys.argv[1] + ':8080')",
        "path.write_text('\n'.join(lines) + '\n', encoding='utf-8')",
        'path.chmod(0o600)',
        'PY',
        'systemctl restart campus-lf-compose.service',
        'systemctl start nginx',
        'systemctl is-active --quiet campus-lf-compose.service',
        'systemctl is-active --quiet nginx',
        'curl --fail --silent --show-error --max-time 5 http://127.0.0.1:8080/health >/dev/null',
        "if [ '$startAdminFlag' = 'True' ]; then systemctl start campus-lf-admin.service; fi"
    ) -join "`n"
    Invoke-StrictProjectSsh -Config $config -PublicIp $publicIp -RemoteScript $remote
    $external = Invoke-WebRequest -UseBasicParsing -Uri "http://$publicIp`:8080/health" -TimeoutSec 10
    if ([int]$external.StatusCode -ne 200) { throw 'The public application health check did not return HTTP 200.' }
    Write-Output ('PASS: existing project application is healthy at http://' + $publicIp + ':8080/')
    if ($StartAdmin) { Write-Output 'Admin remains loopback-only on the instance; use the strict-SSH tunnel command in the README.' }
    Write-Output 'Use stop-aws.ps1 to remove temporary ingress and stop the project instance when the validation window ends.'
}
catch {
    if (-not $statePersisted) {
        Write-Output ('BLOCKED: ' + $_.Exception.Message + ' No AWS writes were issued.')
        exit 1
    }
    $cleanupComplete = $true
    if ($statePersisted -and $state) {
        $cleanupComplete = Invoke-TemporaryRuleCleanup -State $state
        if ($state.StartedByThisRun) {
            try {
                Invoke-CampusAwsJson -Arguments @('ec2', 'stop-instances', '--instance-ids', [string]$config.instanceId) | Out-Null
                $stopped = $false
                for ($attempt = 0; $attempt -lt 40; $attempt++) {
                    if ((Get-ExactInstance -Config $config).State.Name -eq 'stopped') { $stopped = $true; break }
                    Start-Sleep -Seconds 10
                }
                if (-not $stopped) { $cleanupComplete = $false }
            }
            catch { $cleanupComplete = $false }
        }
        if ($cleanupComplete) {
            Remove-Item -LiteralPath $statePath -ErrorAction SilentlyContinue
        }
    }
    if ($cleanupComplete) { Write-Output ('FAILED: ' + $_.Exception.Message + ' Temporary ingress was rolled back where recorded.') }
    else { Write-Output ('FAILED: ' + $_.Exception.Message + ' Cleanup is incomplete; retain the private run record and retry stop-aws.ps1.') }
    exit 1
}
