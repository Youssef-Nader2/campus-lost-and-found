# Demo scene 3: Codex using the Campus Lost & Found MCP server.
# Loads CAMPUS_MCP_TOKEN from the Windows user environment into this terminal
# (it is never printed), then opens Codex. Inside Codex type /mcp, then a task.
$env:CAMPUS_MCP_TOKEN = [Environment]::GetEnvironmentVariable('CAMPUS_MCP_TOKEN', 'User')
if (-not $env:CAMPUS_MCP_TOKEN) { throw 'Set the CAMPUS_MCP_TOKEN user environment variable first (see mcp_bonus/README.md).' }
Write-Host 'Token loaded (hidden). Inside Codex: /mcp, then ask:' -ForegroundColor Green
Write-Host '  Using campus_lost_found, search my reports, then fetch the first one with get_report and show it in full.'
codex
