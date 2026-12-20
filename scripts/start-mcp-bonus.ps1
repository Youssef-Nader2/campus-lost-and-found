[CmdletBinding()]
param(
    [switch] $Install,
    [switch] $SetGeminiKey
)
. (Join-Path $PSScriptRoot 'mcp-bonus.common.ps1')

$instance = Get-BonusInstance
$options = Get-BonusSshOptions $instance
$agentOnly = $SetGeminiKey -and !$Install -and $instance.State.Name -eq 'running'
Set-BonusOperatorIngress $instance
if ($instance.State.Name -eq 'stopping') {
    $null = Invoke-BonusAws @('ec2', 'wait', 'instance-stopped', '--instance-ids', $instance.InstanceId)
    $instance = Get-BonusInstance
}
if ($instance.State.Name -eq 'stopped') {
    $null = Invoke-BonusAws @('ec2', 'start-instances', '--instance-ids', $instance.InstanceId)
}
$null = Invoke-BonusAws @('ec2', 'wait', 'instance-status-ok', '--instance-ids', $instance.InstanceId)
$instance = Get-BonusInstance
$hostname = Get-BonusHostname $instance
$target = "ubuntu@$($instance.PublicIpAddress)"
if ($Install) {
    $archive = New-TemporaryFile
    try {
        & git -C $BonusRoot archive --format=tar.gz "--output=$($archive.FullName)" HEAD
        if ($LASTEXITCODE -ne 0) { throw 'Could not archive the committed bonus revision.' }
        $remoteArchive = Invoke-BonusSsh $instance 'mktemp'
        if ($remoteArchive -notmatch '^/tmp/tmp\.[A-Za-z0-9]+$') { throw 'Unexpected temporary upload path.' }
        try {
            & scp @options $archive.FullName "${target}:$remoteArchive"
            if ($LASTEXITCODE -ne 0) { throw 'Bonus source upload failed.' }
            Invoke-BonusSsh $instance "cloud-init status --wait && install -d -m 700 campus-mcp && tar -xzf $remoteArchive -C campus-mcp && cd campus-mcp && python3 -m venv .venv/mcp && .venv/mcp/bin/pip -q install -r mcp_bonus/requirements.txt"
        } finally { Invoke-BonusSsh $instance "rm -f -- $remoteArchive" }
    } finally { Remove-Item -LiteralPath $archive.FullName }
}

$prepare = @'
set -eu
cd campus-mcp
runtime=.local-data/mcp-public
if test -d "$runtime"; then
    .venv/mcp/bin/python -m mcp_bonus.deploy.prepare "$runtime" --rehost --host HOSTNAME_PLACEHOLDER >/dev/null
else
    umask 077
    .venv/mcp/bin/python -m mcp_bonus.deploy.prepare "$runtime" --public --host HOSTNAME_PLACEHOLDER >/dev/null
fi
'@
if (!$agentOnly) {
    Invoke-BonusSsh $instance $prepare.Replace('HOSTNAME_PLACEHOLDER', $hostname)
}

if ($Install) {
    Invoke-BonusSsh $instance 'cd campus-mcp && docker compose -p campus-mcp --env-file .local-data/mcp-public/.env -f mcp_bonus/deploy/compose.yaml build mcp-api mcp'
}

if ($SetGeminiKey) {
    $buffer = [IntPtr]::Zero
    try {
        $secureKey = Read-Host 'Gemini API key' -AsSecureString
        $buffer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureKey)
        $keyValue = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($buffer)
        $source = [IO.File]::ReadAllBytes((Join-Path $BonusRoot 'mcp_bonus/deploy/set_gemini_key.py'))
        $encoded = [Convert]::ToBase64String($source)
        $validateAndInstall = 'set -eu; umask 077; cd campus-mcp; tmp=$(mktemp); trap ''rm -f $tmp'' EXIT; echo ENCODED_SCRIPT | base64 -d > $tmp; .venv/mcp/bin/python $tmp'
        $previousEncoding = $OutputEncoding
        try {
            $OutputEncoding = New-Object System.Text.UTF8Encoding($false)
            $keyValue | & ssh @options $target $validateAndInstall.Replace('ENCODED_SCRIPT', $encoded)
            if ($LASTEXITCODE -ne 0) { throw 'Gemini setup stopped before restarting the agent. See the validation result above.' }
        } finally { $OutputEncoding = $previousEncoding }
    } finally {
        if ($buffer -ne [IntPtr]::Zero) { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($buffer) }
        Remove-Variable -Name keyValue -ErrorAction SilentlyContinue
    }
}

if ($agentOnly) {
    Invoke-BonusSsh $instance 'cd campus-mcp && docker compose -p campus-mcp --env-file .local-data/mcp-public/.env -f mcp_bonus/deploy/compose.yaml up -d --wait --force-recreate --no-deps agent'
} else {
    Invoke-BonusSsh $instance 'cd campus-mcp && docker compose -p campus-mcp --env-file .local-data/mcp-public/.env -f mcp_bonus/deploy/compose.yaml up -d --wait --wait-timeout 240'
}
Test-BonusHttps $hostname
Write-Host "Agent: https://$hostname/agent/"
Write-Host "MCP:   https://$hostname/mcp"
