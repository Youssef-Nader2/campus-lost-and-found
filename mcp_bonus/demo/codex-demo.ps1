# Demo scene 3: Codex using the Campus Lost & Found MCP server.
# Loads CAMPUS_MCP_TOKEN from the Windows user environment into this terminal
# (it is never printed), then opens Codex. Inside Codex type /mcp, then a task.
[CmdletBinding()]
param([switch] $LearnerLab)

if ($LearnerLab) {
    . (Join-Path $PSScriptRoot '../../scripts/mcp-bonus.common.ps1')
    $instance = Get-BonusInstance
    if ($instance.State.Name -ne 'running') { throw 'Start the dedicated bonus instance first.' }
    $hostname = Get-BonusHostname $instance
    $tokens = Invoke-BonusSsh $instance 'cat campus-mcp/.local-data/mcp-public/mcp_user_tokens'
    $env:CAMPUS_MCP_LAB_TOKEN = ($tokens | ConvertFrom-Json).alice
    if ($env:CAMPUS_MCP_LAB_TOKEN -notmatch '^[A-Za-z0-9_-]{43}$') {
        Remove-Item Env:CAMPUS_MCP_LAB_TOKEN -ErrorAction SilentlyContinue
        throw 'The demo identity token is missing or invalid.'
    }
    try {
        Write-Host 'In Codex, type /mcp, then ask it to search by the synthetic report title and retrieve the matching UUID.'
        & codex --sandbox read-only `
            -c ('mcp_servers.campus_mcp_live.url="https://' + $hostname + '/mcp"') `
            -c 'mcp_servers.campus_mcp_live.bearer_token_env_var="CAMPUS_MCP_LAB_TOKEN"' `
            -c 'mcp_servers.campus_mcp_live.enabled_tools=["search_reports","get_report"]' `
            -c 'mcp_servers.campus_mcp_live.tools.search_reports.approval_mode="approve"' `
            -c 'mcp_servers.campus_mcp_live.tools.get_report.approval_mode="approve"'
        if ($LASTEXITCODE -ne 0) { throw 'Codex client failed.' }
    } finally { Remove-Item Env:CAMPUS_MCP_LAB_TOKEN }
    return
}

$env:CAMPUS_MCP_TOKEN = [Environment]::GetEnvironmentVariable('CAMPUS_MCP_TOKEN', 'User')
if (-not $env:CAMPUS_MCP_TOKEN) { throw 'Set the CAMPUS_MCP_TOKEN user environment variable first (see mcp_bonus/README.md).' }
Write-Host 'Token loaded (hidden). Inside Codex: /mcp, then ask:' -ForegroundColor Green
Write-Host '  Using campus_lost_found, search my reports, then fetch the first one with get_report and show it in full.'
codex
