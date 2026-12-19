[CmdletBinding()]
param([switch]$PreflightOnly)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'ops\common.ps1')

function Write-Observation([string]$Message) {
    Write-Output ('{0:yyyy-MM-ddTHH:mm:ssZ} {1}' -f [DateTime]::UtcNow, $Message)
}

function Get-ProjectInstance {
    $response = Invoke-CampusAwsJson -Arguments @('ec2', 'describe-instances', '--instance-ids', $config.instanceId)
    $instances = @($response.Reservations | ForEach-Object { $_.Instances })
    if ($instances.Count -ne 1) { throw 'Exact project EC2 lookup failed.' }
    return $instances[0]
}

function Confirm-IngressBaseline {
    $rules = Invoke-CampusAwsJson -Arguments @('ec2', 'describe-security-group-rules', '--filters', "Name=group-id,Values=$($config.securityGroupId)")
    $ingress = @($rules.SecurityGroupRules | Where-Object { -not $_.IsEgress })
    if ($ingress.Count -ne 1 -or $ingress[0].IpProtocol -ne 'tcp' -or
        $ingress[0].FromPort -ne 22 -or $ingress[0].ToPort -ne 22 -or $ingress[0].CidrIpv4 -ne $approvedCidr) {
        throw 'The recorded SSH-only ingress baseline did not match.'
    }
}

function Invoke-RuntimeCheck([string]$Address, [string[]]$PolicyArns) {
    $selectorJson = @{
        bucket = $config.bucketName
        instance = $config.instanceId
        policies = @($PolicyArns)
    } | ConvertTo-Json -Compress
    $selectorArg = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($selectorJson))
    $runtime = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'deploy\verify_iam_runtime.py'))
    $guest = @'
set -euo pipefail
app=campus-lf-app-1
test "$(docker inspect -f '{{.State.Health.Status}}' "$app")" = healthy
test "$(docker inspect -f '{{.State.Health.Status}}' campus-lf-db-1)" = healthy
test "$(docker image inspect "$(docker inspect -f '{{.Image}}' "$app")" -f '{{index .Config.Labels "org.opencontainers.image.revision"}}')" = 72a371c3220e7bacfdc9aca03954f7ebbc84bc1b
echo 'Deployed revision 72a371c and app/database container health: PASS'
'@
    $guest = $guest + "`ndocker exec -i `"`$app`" python - '$selectorArg' <<'CAMPUS_IAM_PY'`n" +
        $runtime.TrimEnd() + "`nCAMPUS_IAM_PY`n"
    $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($guest.Replace("`r`n", "`n")))
    $ssh = Invoke-CampusNativeCommand -Command 'ssh' -Arguments @(
        '-T', '-i', $config.privateKeyPath, '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes',
        '-o', 'StrictHostKeyChecking=yes', '-o', 'HostKeyAlgorithms=ssh-ed25519',
        '-o', "UserKnownHostsFile=$($config.knownHostsFile)", '-o', 'HostKeyAlias=campus-lf-project',
        '-o', 'GlobalKnownHostsFile=NUL', '-o', 'UpdateHostKeys=no',
        '-o', 'ConnectTimeout=10', "$($config.sshUser)@$Address",
        "printf '%s' '$encoded' | base64 -d | sudo -n bash -s"
    )
    $observations = @($ssh.Output | Where-Object {
        $_ -ceq 'Deployed revision 72a371c and app/database container health: PASS' -or
        $_ -cmatch '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z (Runtime identity: (LabRole|FAIL)|Allowed action: (PASS|FAIL)|Denied action: (PASS|FAIL)|Denied candidate: (ALLOWED|INCONCLUSIVE)|Phase 01 IAM: FAIL) \([A-Za-z0-9:; /,.=()_-]+\)$'
    })
    $observations | Write-Output
    if ($ssh.ExitCode -ne 0) {
        throw 'Phase 01 check: strict SSH or app container verification failed. Raw remote output was suppressed.'
    }
    foreach ($required in @(' Runtime identity: LabRole ', ' Allowed action: PASS ', ' Denied action: PASS ')) {
        if (-not ($observations -cmatch $required)) { throw 'Phase 01 check: the runtime did not emit all required PASS observations.' }
    }
}

$passed = $false
$started = $false
$attemptedStart = $false
$statePath = Join-Path $env:LOCALAPPDATA 'CampusLostFound\member5-run-state.json'
$shellPath = (Get-Process -Id $PID).Path
try {
    $config = Read-CampusResourceConfig
    $null = Invoke-CampusAwsJson -Arguments @('sts', 'get-caller-identity')
    Write-Observation 'campus-lab authentication: PASS (operator preflight)'
    if (Test-Path -LiteralPath $statePath) { throw 'Phase 01 check: an earlier guarded run record exists.' }
    if (-not (Test-CampusTrustedEd25519HostKey -KnownHostsFile $config.knownHostsFile)) {
        throw 'Phase 01 check: the saved trusted ED25519 host alias is missing.'
    }
    $approvedCidr = [IO.File]::ReadAllText($config.approvedSshCidrFile).Trim()
    $instance = Get-ProjectInstance
    $group = Invoke-CampusAwsJson -Arguments @('ec2', 'describe-security-groups', '--group-ids', $config.securityGroupId)
    $profile = (Invoke-CampusAwsJson -Arguments @('iam', 'get-instance-profile', '--instance-profile-name', 'LabInstanceProfile')).InstanceProfile
    $associations = (Invoke-CampusAwsJson -Arguments @(
        'ec2', 'describe-iam-instance-profile-associations', '--filters', "Name=instance-id,Values=$($config.instanceId)"
    )).IamInstanceProfileAssociations
    if ($instance.State.Name -notin @('stopped', 'running') -or $instance.InstanceType -ne 't3.small' -or
        $instance.VpcId -ne $config.vpcId -or $instance.SubnetId -ne $config.subnetId -or
        @($instance.SecurityGroups).Count -ne 1 -or $instance.SecurityGroups[0].GroupId -ne $config.securityGroupId -or
        @($group.SecurityGroups).Count -ne 1 -or $group.SecurityGroups[0].VpcId -ne $config.vpcId -or
        @($profile.Roles).Count -ne 1 -or $profile.Roles[0].RoleName -cne 'LabRole' -or
        $instance.IamInstanceProfile.Arn -cne $profile.Arn -or @($associations).Count -ne 1 -or
        $associations[0].State -ne 'associated' -or $associations[0].IamInstanceProfile.Arn -cne $profile.Arn -or
        $instance.MetadataOptions.HttpEndpoint -ne 'enabled' -or $instance.MetadataOptions.HttpTokens -ne 'required' -or
        $instance.MetadataOptions.HttpPutResponseHopLimit -ne 2) {
        throw 'Phase 01 check: EC2 network, instance profile or IMDSv2 settings did not match the deployment baseline.'
    }
    Confirm-IngressBaseline
    Write-Observation ('EC2, LabInstanceProfile, IMDSv2 and SSH-only security group: PASS (initial EC2 state=' + $instance.State.Name + ')')

    $versioning = Invoke-CampusAwsJson -Arguments @('s3api', 'get-bucket-versioning', '--bucket', $config.bucketName)
    $block = (Invoke-CampusAwsJson -Arguments @('s3api', 'get-public-access-block', '--bucket', $config.bucketName)).PublicAccessBlockConfiguration
    if ($versioning.Status -ne 'Enabled' -or -not ($block.BlockPublicAcls -and $block.IgnorePublicAcls -and $block.BlockPublicPolicy -and $block.RestrictPublicBuckets)) {
        throw 'Phase 01 check: the configured project bucket did not match its versioning and public access baseline.'
    }
    Write-Observation 'S3 project bucket: PASS (versioning and all four Block Public Access settings enabled)'
    $policies = (Invoke-CampusAwsJson -Arguments @('iam', 'list-attached-role-policies', '--role-name', 'LabRole')).AttachedPolicies
    $policyArns = @($policies.PolicyArn | Where-Object { $_ -cmatch '^arn:aws:iam::\d{12}:policy/[\w+=,.@/-]+$' } | Sort-Object)
    if ($policyArns.Count -eq 0) { throw 'Phase 01 check: no existing customer-managed policy attached to LabRole.' }
    Write-Observation 'IAM denial target: PASS (customer-managed attachment verified on LabRole)'
    if ($PreflightOnly) { exit 0 }

    $attemptedStart = $true
    $start = Invoke-CampusNativeCommand -Command $shellPath -Arguments @(
        '-NoProfile', '-File', (Join-Path $PSScriptRoot 'start-aws.ps1'), '-Confirm:$false'
    )
    if ($start.ExitCode -ne 0) { throw 'Phase 01 check: guarded start failed. Check the project run record for any pending cleanup.' }
    $started = $true
    Write-Observation 'Guarded start: PASS (EC2 system/instance checks OK; operator-scoped application health HTTP 200)'
    $record = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
    $instance = Get-ProjectInstance
    if ($record.InstanceId -ne $config.instanceId -or $record.SecurityGroupId -ne $config.securityGroupId -or
        $instance.State.Name -ne 'running' -or -not $instance.PublicIpAddress -or
        $record.PublicIp -ne $instance.PublicIpAddress -or $instance.IamInstanceProfile.Arn -cne $profile.Arn) {
        throw 'Phase 01 check: the guarded run record or current EC2 runtime target did not match.'
    }
    Invoke-RuntimeCheck -Address $instance.PublicIpAddress -PolicyArns $policyArns
    $passed = $true
}
catch {
    # Show only fixed check messages or output from the project's AWS error sanitizer.
    $message = $_.Exception.Message
    if ($message -cmatch '^AWS CLI operation [A-Za-z0-9 -]+ failed: [A-Za-z0-9_.-]+$') {
        Write-Observation "Phase 01 preflight or transport: BLOCKED ($message)"
    }
    elseif ($message.StartsWith('Phase 01 check: ')) {
        Write-Observation ('Phase 01 preflight or transport: BLOCKED (' + $message.Substring(16) + ')')
    }
    else {
        Write-Observation ('Phase 01 preflight or transport: BLOCKED (check failed; raw diagnostics suppressed)')
    }
}
finally {
    if ($started) {
        try {
            $stop = Invoke-CampusNativeCommand -Command $shellPath -Arguments @(
                '-NoProfile', '-File', (Join-Path $PSScriptRoot 'stop-aws.ps1'), '-StopPreexistingInstance', '-Confirm:$false'
            )
            if ($stop.ExitCode -ne 0 -or (Test-Path -LiteralPath $statePath) -or (Get-ProjectInstance).State.Name -ne 'stopped') {
                throw 'Guarded closeout failed.'
            }
            Confirm-IngressBaseline
            Write-Observation 'Closeout: PASS (EC2 stopped; original SSH-only ingress restored; guarded run record removed)'
        }
        catch {
            $passed = $false
            Write-Observation 'Closeout: FAIL (verify EC2 and ingress using the guarded stop workflow)'
        }
    }
    elseif ($attemptedStart -and (Test-Path -LiteralPath $statePath)) {
        Write-Observation 'Closeout: INCOMPLETE (private run record retained; use guarded stop workflow)'
    }
}

if ($passed) {
    Write-Observation 'Phase 01 IAM: PASS'
    exit 0
}
Write-Observation 'Phase 01 IAM: INCOMPLETE'
exit 1
