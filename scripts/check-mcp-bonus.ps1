[CmdletBinding()]
param([switch] $VerifyTools, [switch] $VerifyAgent, [guid] $ReportId)
. (Join-Path $PSScriptRoot 'mcp-bonus.common.ps1')

$instance = Get-BonusInstance
$sshRule = Get-BonusRules $instance
Write-Host "Bonus EC2: $($instance.State.Name)"
if ($instance.State.Name -ne 'running') { return }
if (!$sshRule) { throw 'The running instance has no operator SSH rule. Run start-mcp-bonus.ps1.' }
$hostname = Get-BonusHostname $instance
Test-BonusHttps $hostname
Invoke-BonusSsh $instance 'cd campus-mcp && docker compose -p campus-mcp --env-file .local-data/mcp-public/.env -f mcp_bonus/deploy/compose.yaml ps'
if ($VerifyTools -or $VerifyAgent -or $PSBoundParameters.ContainsKey('ReportId')) {
    $check = 'cd campus-mcp && .venv/mcp/bin/python -m mcp_bonus.deploy.verify .local-data/mcp-public'
    if ($PSBoundParameters.ContainsKey('ReportId')) { $check += " --report-id $ReportId" }
    if ($VerifyAgent) { $check += ' --agent' }
    Invoke-BonusSsh $instance $check
}
Write-Host "Agent: https://$hostname/agent/"
Write-Host "MCP:   https://$hostname/mcp"
