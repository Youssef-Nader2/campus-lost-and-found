[CmdletBinding()]
param([switch]$VerifyOnly)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'ops\common.ps1')

$config = Read-CampusResourceConfig
$statePath = Join-Path $env:LOCALAPPDATA 'CampusLostFound\member5-run-state.json'
if (-not (Test-Path -LiteralPath $statePath -PathType Leaf)) { throw 'An active guarded AWS run is required.' }
$state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
$caller = Invoke-CampusAwsJson -Arguments @('sts', 'get-caller-identity')
$response = Invoke-CampusAwsJson -Arguments @('ec2', 'describe-instances', '--instance-ids', $config.instanceId)
$instances = @($response.Reservations | ForEach-Object { $_.Instances })
if ($instances.Count -ne 1) { throw 'Exact EC2 lookup failed.' }
$instance = $instances[0]
if ($state.Schema -ne 1 -or $state.InstanceId -ne $config.instanceId -or $state.SecurityGroupId -ne $config.securityGroupId -or
    $instance.State.Name -ne 'running' -or -not $instance.PublicIpAddress -or $state.PublicIp -ne $instance.PublicIpAddress -or
    $instance.VpcId -ne $config.vpcId -or $instance.SubnetId -ne $config.subnetId -or
    @($instance.SecurityGroups).Count -ne 1 -or $instance.SecurityGroups[0].GroupId -ne $config.securityGroupId) {
    throw 'The guarded run does not match the running project instance.'
}
$profile = (Invoke-CampusAwsJson -Arguments @('iam', 'get-instance-profile', '--instance-profile-name', 'LabInstanceProfile')).InstanceProfile
if ($instance.IamInstanceProfile.Arn -cne $profile.Arn -or @($profile.Roles).Count -ne 1 -or $profile.Roles[0].RoleName -cne 'LabRole') {
    throw 'The attached instance profile does not match LabRole.'
}
if (-not (Test-CampusTrustedEd25519HostKey -KnownHostsFile $config.knownHostsFile)) { throw 'Saved ED25519 host key is missing.' }

$target = "$($config.sshUser)@$($instance.PublicIpAddress)"
$options = @('-T', '-i', $config.privateKeyPath, '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes',
    '-o', 'StrictHostKeyChecking=yes', '-o', 'HostKeyAlgorithms=ssh-ed25519',
    '-o', "UserKnownHostsFile=$($config.knownHostsFile)", '-o', 'GlobalKnownHostsFile=NUL',
    '-o', 'UpdateHostKeys=no', '-o', 'HostKeyAlias=campus-lf-project', '-o', 'ConnectTimeout=10', $target)

if (-not $VerifyOnly) {
    $policyList = (Invoke-CampusAwsJson -Arguments @('iam', 'list-attached-role-policies', '--role-name', 'LabRole')).AttachedPolicies
    $account = [regex]::Escape([string]$caller.Account)
    $policyArns = @($policyList.PolicyArn | Where-Object { $_ -cmatch "^arn:aws:iam::${account}:policy/[\w+=,.@/-]+$" } | Sort-Object)
    if ($policyArns.Count -eq 0) { throw 'No account-local managed policy attachment was found on LabRole.' }
    $selectors = @{bucket = $config.bucketName; instance = $config.instanceId; policies = $policyArns} | ConvertTo-Json -Compress
    function Encode([string]$Value) {
        [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Value.Replace("`r`n", "`n")))
    }
    $selectorData = Encode $selectors
    $runtimeData = Encode ([IO.File]::ReadAllText((Join-Path $PSScriptRoot 'deploy\verify_iam_runtime.py')))
    $commandData = Encode ([IO.File]::ReadAllText((Join-Path $PSScriptRoot 'deploy\campus-lf-iam-demo')))
    $install = @'
set -Eeuo pipefail
umask 077
dir=/etc/campus-lf-iam-demo
command=/usr/bin/campus-lf-iam-demo
[[ ! -L "$dir" && ! -L "$command" ]]
if [[ -e "$dir" ]]; then
    [[ -d "$dir" && $(stat -c '%u:%g:%a' "$dir") == 0:0:700 ]]
else
    install -d -m 0700 -o root -g root "$dir"
fi
for file in selectors.b64 verify_iam_runtime.py; do
    [[ ! -L "$dir/$file" ]]
    [[ ! -e "$dir/$file" || ( -f "$dir/$file" &&
        $(stat -c '%u:%g:%a' "$dir/$file") == 0:0:600 ) ]]
done
if [[ -e "$command" ]]; then
    [[ -f "$command" && $(stat -c '%u:%g:%a' "$command") == 0:0:755 ]]
    grep -Fq 'Overall IAM demo:' "$command"
fi
stage=$(mktemp -d "$dir/.install.XXXXXXXX")
cmdstage=$(mktemp /usr/bin/.campus-lf-iam-demo.XXXXXXXX)
trap 'rm -f -- "$stage/selectors.b64" "$stage/verify_iam_runtime.py" "$cmdstage"; rmdir -- "$stage"' EXIT
printf '%s\n' '__SELECTOR_DATA__' >"$stage/selectors.b64"
printf '%s' '__RUNTIME_DATA__' | base64 -d >"$stage/verify_iam_runtime.py"
printf '%s' '__COMMAND_DATA__' | base64 -d >"$cmdstage"
bash -n "$cmdstage"
chmod 0755 "$cmdstage"
mv -fT -- "$stage/selectors.b64" "$dir/selectors.b64"
mv -fT -- "$stage/verify_iam_runtime.py" "$dir/verify_iam_runtime.py"
mv -fT -- "$cmdstage" "$command"
echo 'Guest IAM command installed (root-owned; selectors private).'
'@
    $install = $install.Replace('__SELECTOR_DATA__', $selectorData).Replace('__RUNTIME_DATA__', $runtimeData).Replace('__COMMAND_DATA__', $commandData)
    $null = (Encode ($install + "`n")) | & ssh @options "bash -o pipefail -c 'base64 --ignore-garbage | sudo -n /bin/bash -s'" 2>&1
    if ($LASTEXITCODE -ne 0) { throw 'Trusted guest installation failed; raw SSH output suppressed.' }
    Write-Output 'Guest IAM command installed (root-owned; selectors private).'
}

$result = Invoke-CampusNativeCommand -Command ssh -Arguments ($options + @('sudo -n campus-lf-iam-demo'))
$result.Output | Where-Object {
    $_ -cmatch '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z (Runtime identity|Allowed action|Denied action|Denied candidate|Phase 01 IAM): [A-Za-z0-9:; /,.=()_-]+$' -or
    $_ -ceq 'Overall IAM demo: PASS'
}
if ($result.ExitCode -ne 0 -or $result.Output -cnotcontains 'Overall IAM demo: PASS') {
    throw 'Guest IAM command did not pass; raw SSH diagnostics suppressed.'
}
