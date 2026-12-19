[CmdletBinding(SupportsShouldProcess = $true)]
param([switch]$EnableInstanceConnect)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'ops\common.ps1')
. (Join-Path $PSScriptRoot 'ops\aws-ingress.ps1')
$lock = $null

try {
    $config = Read-CampusResourceConfig
    $lock = Enter-CampusIngressLock
    $path = Join-Path $env:LOCALAPPDATA 'CampusLostFound\member5-run-state.json'
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw 'A running guarded demo is required.' }
    $state = Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
    $baseline = [IO.File]::ReadAllText($config.approvedSshCidrFile).Trim()
    if ($state.Schema -ne 1 -or $state.InstanceId -ne $config.instanceId -or
        $state.SecurityGroupId -ne $config.securityGroupId -or $state.BaselineSshCidr -ne $baseline) {
        throw 'Private run record does not match the configured resources and original ingress.'
    }
    $null = Invoke-CampusAwsJson -Arguments @('sts','get-caller-identity')
    $instances = @((Invoke-CampusAwsJson -Arguments @('ec2','describe-instances','--instance-ids',
        $config.instanceId)).Reservations | ForEach-Object { $_.Instances })
    if ($instances.Count -ne 1 -or $instances[0].State.Name -ne 'running' -or
        $instances[0].InstanceType -ne 't3.small' -or -not $instances[0].PublicIpAddress -or
        $instances[0].VpcId -ne $config.vpcId -or $instances[0].SubnetId -ne $config.subnetId -or
        @($instances[0].SecurityGroups).Count -ne 1 -or $instances[0].SecurityGroups[0].GroupId -ne $config.securityGroupId) {
        throw 'The running EC2 and its exact project security group could not be verified.'
    }
    if (-not (Test-CampusTrustedEd25519HostKey -KnownHostsFile $config.knownHostsFile)) {
        throw 'The saved trusted EC2 host identity is missing.'
    }
    $source = Get-CampusOperatorCidr
    if (-not $PSCmdlet.ShouldProcess('existing guarded session', 'Reconcile temporary IPv4 ingress and optional console SSH')) { return }
    Sync-CampusPendingIngress $config $state $path
    if ($state.PSObject.Properties['PendingIngress'] -and $state.PendingIngress) {
        throw 'A previous ingress response is unresolved. Keep the private run record and reconcile through guarded stop.'
    }
    $rules = @(Get-CampusIngress $config)
    $baselines = @($rules | Where-Object { Test-CampusScopedRule $_ 22 $baseline })
    if ($baselines.Count -ne 1 -or $baselines[0].SecurityGroupRuleId -in @($state.AddedRuleIds)) {
        throw 'Original SSH rule does not match the saved baseline.'
    }
    $prefixRules = @($rules | Where-Object { $_.PSObject.Properties['PrefixListId'] })
    $prefix = if ($EnableInstanceConnect -or $prefixRules.Count) { Get-CampusEicPrefix }
    if ($prefixRules.Count -gt 1) { throw 'Unexpected number of prefix-list ingress rules.' }
    foreach ($rule in $rules | Where-Object { $_.SecurityGroupRuleId -ne $baselines[0].SecurityGroupRuleId }) {
        if ($rule.SecurityGroupRuleId -notin @($state.AddedRuleIds) -or
            -not (($rule.PSObject.Properties['CidrIpv4'] -and $rule.CidrIpv4 -match '^\d{1,3}(\.\d{1,3}){3}/32$' -and
                $rule.FromPort -in @(22,8080) -and (Test-CampusScopedRule $rule $rule.FromPort $rule.CidrIpv4)) -or
                ($prefix -and (Test-CampusScopedRule $rule 22 $prefix -Prefix)))) {
            throw 'Unexpected ingress exists. Review the private run record before changing rules.'
        }
    }
    if ($source -ne $baseline -and -not ($rules | Where-Object { Test-CampusScopedRule $_ 22 $source })) {
        Add-CampusScopedIngress $config $state $path 22 $source
    }
    if (-not ($rules | Where-Object { Test-CampusScopedRule $_ 8080 $source })) {
        Add-CampusScopedIngress $config $state $path 8080 $source
    }
    if ($EnableInstanceConnect -and -not $prefixRules.Count) {
        Add-CampusScopedIngress $config $state $path 22 $prefix -Prefix
    }
    Remove-CampusOwnedIngress $config $state $path -KeepCidr $source -KeepPrefix
    $finalRules = @(Get-CampusIngress $config)
    $wantedCount = 2 + [int]($source -ne $baseline) + [int]([bool]$prefix)
    if ($finalRules.Count -ne $wantedCount -or
        @($finalRules | Where-Object { Test-CampusScopedRule $_ 22 $source }).Count -ne 1 -or
        @($finalRules | Where-Object { Test-CampusScopedRule $_ 8080 $source }).Count -ne 1 -or
        ($prefix -and @($finalRules | Where-Object { Test-CampusScopedRule $_ 22 $prefix -Prefix }).Count -ne 1)) {
        throw 'Final live ingress did not match the guarded rules.'
    }
    $state.OperatorCidr = $source
    $state.PublicIp = [string]$instances[0].PublicIpAddress
    Write-CampusPrivateJson -Path $path -Value $state
    Write-Output 'PASS: current IPv4 ingress verified. Stale temporary sources removed; original SSH rule preserved.'
    if ($prefix) { Write-Output 'PASS: temporary AWS-managed us-east-1 Instance Connect prefix on TCP/22; exact rule recorded.' }
    try {
        $response = Invoke-WebRequest -UseBasicParsing -Uri "http://$($state.PublicIp):8080/health" -TimeoutSec 8
        if ($response.StatusCode -ne 200 -or ($response.Content | ConvertFrom-Json).status -ne 'ready') { throw 'Unexpected health response.' }
        Write-Output 'PASS: HTTP 8080 returned 200 ready from this workstation.'
    } catch {
        Write-Output 'HTTP 8080 was not verified from this network. Try EC2 Instance Connect or Session Manager for guest access.'
        exit 1
    }
} catch {
    Write-Output ('FAILED/BLOCKED: ' + $_.Exception.Message)
    exit 1
} finally {
    if ($lock) { $lock.Dispose() }
}
