# Load after common.ps1. Resolve all operator-only selectors from the current guard.
function Get-CampusDemoSession {
    $config = Read-CampusResourceConfig
    $path = Join-Path $env:LOCALAPPDATA 'CampusLostFound\member5-run-state.json'
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw 'An active guarded run is required.' }
    $state = Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
    $null = Invoke-CampusAwsJson -Arguments @('sts','get-caller-identity')
    $instances = @((Invoke-CampusAwsJson -Arguments @('ec2','describe-instances','--instance-ids',$config.instanceId)).Reservations |
        ForEach-Object { $_.Instances })
    if ($instances.Count -ne 1 -or $state.Schema -ne 1 -or
        $state.InstanceId -ne $config.instanceId -or $state.SecurityGroupId -ne $config.securityGroupId -or
        $instances[0].State.Name -ne 'running' -or $instances[0].VpcId -ne $config.vpcId -or
        $instances[0].SubnetId -ne $config.subnetId -or $instances[0].InstanceType -ne 't3.small' -or
        @($instances[0].SecurityGroups).Count -ne 1 -or $instances[0].SecurityGroups[0].GroupId -ne $config.securityGroupId -or
        -not $instances[0].PublicIpAddress -or $instances[0].PublicIpAddress -ne $state.PublicIp) {
        throw 'The current EC2 target differs from the active guarded record. Reconcile with switch-aws-network.ps1.'
    }
    if (-not (Test-CampusTrustedEd25519HostKey -KnownHostsFile $config.knownHostsFile)) {
        throw 'The saved trusted ED25519 host identity is unavailable.'
    }
    [pscustomobject]@{
        Config = $config; State = $state; Instance = $instances[0]
        Target = "$($config.sshUser)@$($state.PublicIp)"
        Options = @('-i',$config.privateKeyPath,'-o','IdentitiesOnly=yes','-o','BatchMode=yes',
            '-o','StrictHostKeyChecking=yes','-o','HostKeyAlgorithms=ssh-ed25519',
            '-o',"UserKnownHostsFile=$($config.knownHostsFile)",'-o','GlobalKnownHostsFile=NUL','-o','UpdateHostKeys=no',
            '-o','HostKeyAlias=campus-lf-project','-o','ConnectTimeout=8')
    }
}

function ConvertTo-CampusDemoBase64([string]$Value) {
    [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Value.Replace("`r`n","`n")))
}

function Invoke-CampusDemoGuest($Session, [string]$Script) {
    $options = $Session.Options + @('-T',$Session.Target,'sudo -n /bin/bash -s')
    $start = [Diagnostics.ProcessStartInfo]::new((Get-Command ssh).Source)
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.RedirectStandardInput = $true
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    $start.Arguments = ($options | ForEach-Object { '"' + $_ + '"' }) -join ' '
    $process = [Diagnostics.Process]::Start($start)
    try {
        $stdout = $process.StandardOutput.ReadToEndAsync()
        $stderr = $process.StandardError.ReadToEndAsync()
        $process.StandardInput.Write($Script.Replace("`r`n","`n") + "`n")
        $process.StandardInput.Close()
        if (-not $process.WaitForExit(720000)) {
            $process.Kill()
            throw 'Strict SSH guest operation exceeded the bounded wait.'
        }
        $output = $stdout.GetAwaiter().GetResult() -split '\r?\n'
        $diagnostics = $stderr.GetAwaiter().GetResult() -split '\r?\n'
        $output | Where-Object { $_ }
        if ($process.ExitCode -ne 0) {
            $diagnostics | Where-Object { $_ -cmatch '^(Overall: FAIL \([A-Za-z ,/()-]+\)|Live verification failed: [A-Za-z0-9 .-]+)$' } |
                Write-Output
            throw "Strict SSH guest operation failed (exit $($process.ExitCode)); raw diagnostics suppressed."
        }
    } finally { $process.Dispose() }
}
