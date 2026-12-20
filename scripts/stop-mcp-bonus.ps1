[CmdletBinding()]
param()
. (Join-Path $PSScriptRoot 'mcp-bonus.common.ps1')

$instance = Get-BonusInstance
$sshRule = Get-BonusRules $instance
if ($instance.State.Name -eq 'running' -and $sshRule) {
    try {
        Invoke-BonusSsh $instance 'cd campus-mcp && docker compose -p campus-mcp --env-file .local-data/mcp-public/.env -f mcp_bonus/deploy/compose.yaml stop -t 30'
    } catch {
        Write-Warning 'SSH shutdown failed. EC2 will still perform a normal operating-system shutdown.'
    }
}
if ($instance.State.Name -eq 'pending') {
    $null = Invoke-BonusAws @('ec2', 'wait', 'instance-running', '--instance-ids', $instance.InstanceId)
}
if ($instance.State.Name -in 'pending', 'running') {
    $null = Invoke-BonusAws @('ec2', 'stop-instances', '--instance-ids', $instance.InstanceId)
}
$null = Invoke-BonusAws @('ec2', 'wait', 'instance-stopped', '--instance-ids', $instance.InstanceId)
if ($sshRule) {
    $null = Invoke-BonusAws @('ec2', 'revoke-security-group-ingress', '--group-id', $instance.SecurityGroups[0].GroupId,
        '--security-group-rule-ids', $sshRule.SecurityGroupRuleId)
}
Write-Host 'Bonus EC2 stopped. Operator SSH ingress removed. Runtime keys and volumes retained.'
