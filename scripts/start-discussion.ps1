[CmdletBinding()]
param([switch]$OpenBrowser)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'ops\common.ps1')
. (Join-Path $PSScriptRoot 'ops\aws-ingress.ps1')
. (Join-Path $PSScriptRoot 'ops\demo-session.ps1')
. (Join-Path $PSScriptRoot 'ops\admin-tunnel.ps1')

function Invoke-DiscussionStep([string]$Name, [string[]]$Arguments) {
    $lines = @(& pwsh -NoProfile -File (Join-Path $PSScriptRoot $Name) @Arguments)
    if ($LASTEXITCODE -ne 0) {
        $lines | ForEach-Object { ([string]$_) -replace 'http://[0-9.]+:8080/?','[project address]' }
        throw "Guarded operation failed in $Name."
    }
}

function Save-DiscussionTunnel($Session, $Identity, [string]$Address = $Session.State.PublicIp) {
    $record = $Session.State
    $record | Add-Member -NotePropertyName TunnelProcessId -NotePropertyValue $Identity.ProcessId -Force
    $record | Add-Member -NotePropertyName TunnelStartedAtUtc -NotePropertyValue $Identity.StartedAtUtc -Force
    $record | Add-Member -NotePropertyName TunnelPublicIp -NotePropertyValue $Address -Force
    Write-CampusPrivateJson -Path $statePath -Value $record
}

$launcherLock = $null
$ingressLock = $null
$startedCold = $false
$newTunnel = $null
$stage = 'manifest and campus-lab authentication'
try {
    $config = Read-CampusResourceConfig
    $null = Invoke-CampusAwsJson -Arguments @('sts','get-caller-identity')
    $statePath = Join-Path $env:LOCALAPPDATA 'CampusLostFound\member5-run-state.json'
    $directory = Split-Path -Parent $statePath
    if (-not (Test-Path -LiteralPath $directory -PathType Container)) {
        New-Item -ItemType Directory -Path $directory -Force | Out-Null
        Set-PrivateAcl -Path $directory
    }
    try { $launcherLock = [IO.File]::Open((Join-Path $directory 'discussion-launcher.lock'), 'OpenOrCreate', 'ReadWrite', 'None') }
    catch { throw 'Another discussion launcher is already in progress on this workstation.' }

    $stage = 'operator source and exact project instance'
    $null = Get-CampusOperatorCidr
    $instances = @((Invoke-CampusAwsJson -Arguments @('ec2','describe-instances','--instance-ids',$config.instanceId)).Reservations |
        ForEach-Object { $_.Instances })
    if ($instances.Count -ne 1 -or $instances[0].InstanceType -ne 't3.small' -or
        $instances[0].VpcId -ne $config.vpcId -or $instances[0].SubnetId -ne $config.subnetId -or
        @($instances[0].SecurityGroups).Count -ne 1 -or $instances[0].SecurityGroups[0].GroupId -ne $config.securityGroupId -or
        $instances[0].State.Name -notin @('stopped','running')) {
        throw 'The exact project instance could not be verified in a startable state.'
    }
    if (-not (Test-CampusTrustedEd25519HostKey -KnownHostsFile $config.knownHostsFile)) {
        throw 'The saved trusted ED25519 host identity is unavailable.'
    }
    $cold = $instances[0].State.Name -eq 'stopped'
    $prior = if (Test-Path -LiteralPath $statePath -PathType Leaf) { Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json }
    if ($prior -and ($prior.Schema -ne 1 -or $prior.InstanceId -ne $config.instanceId -or $prior.SecurityGroupId -ne $config.securityGroupId)) {
        throw 'The existing private guard does not match the project instance and security group.'
    }
    if ($cold -and $prior) {
        $stage = 'cleanup of the earlier guard on the stopped instance'
        Invoke-DiscussionStep 'stop-aws.ps1' @('-Confirm:$false')
        $prior = $null
    }
    $stage = 'guarded start or network reconciliation'
    if ($prior) {
        Write-Output 'Reusing the running guarded session and reconciling scoped access.'
        Invoke-DiscussionStep 'switch-aws-network.ps1' @('-EnableInstanceConnect')
    } else {
        if (Get-CampusAdminListener) { throw 'Local port 18001 is already occupied before guarded startup.' }
        Write-Output 'Opening one guarded session with browser EC2 access.'
        Invoke-DiscussionStep 'start-aws.ps1' @('-StartAdmin','-EnableInstanceConnect','-Confirm:$false')
        $startedCold = $cold
    }

    # The child scripts own the ingress lock while they run. Hold it again
    # while verifying the resulting guard, configuring admin and writing the PID.
    $ingressLock = Enter-CampusIngressLock
    $session = Get-CampusDemoSession
    $freshSource = Get-CampusOperatorCidr
    if ($session.State.OperatorCidr -ne $freshSource) {
        throw 'The public source changed during startup. Run the launcher again on the intended network.'
    }
    $stage = 'guest health, EBS mount and loopback admin'
    $null = Invoke-CampusDemoGuest $session @'
set -Eeuo pipefail
timeout -k 2 10 python3 /usr/local/sbin/campus-lf-ebs-guard.py >/dev/null
test "$(timeout 8 docker inspect -f '{{.State.Health.Status}}' campus-lf-app-1)" = healthy
test "$(timeout 8 docker inspect -f '{{.State.Health.Status}}' campus-lf-db-1)" = healthy
test "$(timeout 8 docker inspect -f '{{len .HostConfig.PortBindings}}' campus-lf-db-1)" = 0
test -z "$(ss -Hltn 'sport = :5432')"
test "$(timeout 8 docker inspect -f '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql"}}{{.Type}}:{{.Source}}{{end}}{{end}}' campus-lf-db-1)" = bind:/srv/campus-lf/postgres/postgres
test "$(curl -fsS --max-time 5 http://127.0.0.1:8080/health)" = '{"status":"ready"}'
timeout -k 5 65 systemctl start campus-lf-admin.service
for attempt in {1..20}; do
    if [[ $(ss -Hltn 'sport = :8001' | awk '{print $4}') == 127.0.0.1:8001 ]]; then exit 0; fi
    sleep 1
done
exit 1
'@
    $session.State.AdminStarted = $true
    Write-CampusPrivateJson -Path $statePath -Value $session.State

    $stage = 'strict SSH admin tunnel'
    $owner = Get-CampusAdminListener
    $identity = $null
    if ($owner) {
        $previousIp = if ($prior -and $prior.PublicIp) { $prior.PublicIp } else { $session.State.PublicIp }
        $previousTarget = "$($config.sshUser)@$previousIp"
        $identity = Get-CampusAdminTunnelIdentity $config $previousTarget $owner
        if (-not $identity) { throw 'The existing local tunnel exited during validation. Run the launcher again.' }
        if (($prior -and $prior.OperatorCidr -ne $freshSource) -or $previousTarget -cne $session.Target) {
            Save-DiscussionTunnel $session $identity $previousIp
            Stop-CampusRecordedAdminTunnel $config $session.State
            $identity = $null
        } else {
            try { Test-CampusAdminChallenge }
            catch {
                Save-DiscussionTunnel $session $identity
                Stop-CampusRecordedAdminTunnel $config $session.State
                $identity = $null
            }
        }
    }
    if ($identity) {
        Save-DiscussionTunnel $session $identity
        Write-Output 'Reused the verified strict SSH admin tunnel.'
    } else {
        $newTunnel = Start-CampusAdminTunnel $session
        $identity = Get-CampusAdminTunnelIdentity $config $session.Target $newTunnel.Id
        if (-not $identity) { throw 'The new tunnel exited before it could be recorded.' }
        Save-DiscussionTunnel $session $identity
        Wait-CampusAdminTunnel $newTunnel
        Test-CampusAdminChallenge
        Write-Output 'Opened and recorded one strict SSH admin tunnel.'
    }
    $stage = 'operator website readiness'
    $website = "http://$($session.State.PublicIp):8080/"
    $admin = 'http://127.0.0.1:18001/admin'
    $health = Invoke-WebRequest -UseBasicParsing -Uri ($website + 'health') -TimeoutSec 8
    if ($health.StatusCode -ne 200 -or ($health.Content | ConvertFrom-Json).status -ne 'ready') {
        throw 'The public application did not return HTTP 200 ready.'
    }
    $newTunnel = $null
    Write-Output "Website: $website (HTTP 200 ready)"
    Write-Output "Admin:   $admin (HTTP 401 Basic challenge)"
    Write-Output 'Guest: AWS EC2 console / us-east-1 / project instance / Connect / EC2 Instance Connect / public IPv4. Session Manager is the fallback.'
    Write-Output 'Guest demos: sudo campus-lf-deployment-demo | sudo campus-lf-iam-demo | sudo campus-lf-storage-demo | sudo campus-lf-recovery-demo'
    Write-Output 'Recovery interruption: sudo campus-lf-recovery-demo --execute (requires confirmation).'
    Write-Output 'Stop: .\scripts\stop-aws.ps1 -StopPreexistingInstance -Confirm:$false'
    if ($OpenBrowser) {
        try { Start-Process $website; Start-Process $admin }
        catch { Write-Output 'Could not open the browser automatically. Use the two URLs above.' }
    }
} catch {
    if ($newTunnel -and -not $newTunnel.HasExited) {
        try { $newTunnel.Kill(); $null = $newTunnel.WaitForExit(3000) } catch { Write-Output 'The new tunnel still needs guarded cleanup.' }
    }
    if ($ingressLock) { $ingressLock.Dispose(); $ingressLock = $null }
    if ($startedCold) {
        try { Invoke-DiscussionStep 'stop-aws.ps1' @('-Confirm:$false') }
        catch { Write-Output 'Cold-start cleanup needs attention. Keep the private guard and run stop-aws.ps1.' }
    }
    $message = $_.Exception.Message
    Write-Output "Discussion launcher BLOCKED during ${stage}: $message"
    exit 1
} finally {
    if ($ingressLock) { $ingressLock.Dispose() }
    if ($launcherLock) { $launcherLock.Dispose() }
}
