[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'ops\common.ps1')
. (Join-Path $PSScriptRoot 'ops\aws-ingress.ps1')
. (Join-Path $PSScriptRoot 'ops\demo-session.ps1')
$tunnel = $null
$restoreAdmin = $false
$lock = $null
$passed = $false
$stage = 'operator preflight'
try {
    $lock = Enter-CampusIngressLock
    $session = Get-CampusDemoSession
    $config = $session.Config
    $state = $session.State
    $source = Get-CampusOperatorCidr
    $status = @((Invoke-CampusAwsJson -Arguments @('ec2','describe-instance-status','--instance-ids',$config.instanceId)).InstanceStatuses)
    if ($status.Count -ne 1 -or $status[0].InstanceStatus.Status -ne 'ok' -or $status[0].SystemStatus.Status -ne 'ok') {
        throw 'EC2 instance and system checks must both be OK.'
    }
    Write-Output 'EC2 status: instance and system checks OK.'
    if ($source -ne $state.OperatorCidr) { throw 'Current operator source changed. Run switch-aws-network.ps1 first.' }
    $baseline = [IO.File]::ReadAllText($config.approvedSshCidrFile).Trim()
    if ($baseline -ne $state.BaselineSshCidr) { throw 'Saved SSH baseline differs from the private run record.' }
    $vpc = @( (Invoke-CampusAwsJson -Arguments @('ec2','describe-vpcs','--vpc-ids',$config.vpcId)).Vpcs )
    $subnets = (Invoke-CampusAwsJson -Arguments @('ec2','describe-subnets','--filters',"Name=vpc-id,Values=$($config.vpcId)")).Subnets
    $public = @($subnets | Where-Object { $_.SubnetId -eq $config.subnetId -and $_.CidrBlock -eq '10.0.1.0/24' })
    $private = @($subnets | Where-Object { $_.CidrBlock -eq '10.0.2.0/24' })
    $tables = (Invoke-CampusAwsJson -Arguments @('ec2','describe-route-tables','--filters',"Name=vpc-id,Values=$($config.vpcId)")).RouteTables
    $gateways = @((Invoke-CampusAwsJson -Arguments @('ec2','describe-internet-gateways','--filters',
        "Name=attachment.vpc-id,Values=$($config.vpcId)")).InternetGateways)
    if ($vpc.Count -ne 1 -or $vpc[0].CidrBlock -ne '10.0.0.0/16' -or
        $public.Count -ne 1 -or $private.Count -ne 1 -or $gateways.Count -ne 1) { throw 'Project VPC topology differs.' }
    $publicTable = @($tables | Where-Object {
        @($_.Associations | Where-Object { $_.PSObject.Properties['SubnetId'] -and $_.SubnetId -eq $public[0].SubnetId }).Count -eq 1
    })
    $privateTable = @($tables | Where-Object {
        @($_.Associations | Where-Object { $_.PSObject.Properties['SubnetId'] -and $_.SubnetId -eq $private[0].SubnetId }).Count -eq 1
    })
    if ($publicTable.Count -ne 1 -or $privateTable.Count -ne 1 -or @($privateTable[0].Routes).Count -ne 1 -or
        $privateTable[0].Routes[0].GatewayId -ne 'local' -or
        @($publicTable[0].Routes | Where-Object { $_.DestinationCidrBlock -eq '0.0.0.0/0' -and
            $_.PSObject.Properties['GatewayId'] -and $_.GatewayId -eq $gateways[0].InternetGatewayId -and $_.State -eq 'active' }).Count -ne 1) {
        throw 'Public IGW and private local-only routes could not be verified.'
    }
    Write-Output 'VPC: exact project public subnet routes to its IGW; private subnet has only its local route.'

    $ingress = @(Get-CampusIngress $config)
    $savedRule = @($ingress | Where-Object { Test-CampusScopedRule $_ 22 $baseline })
    $operatorSsh = @($ingress | Where-Object { Test-CampusScopedRule $_ 22 $source })
    $operatorWeb = @($ingress | Where-Object { Test-CampusScopedRule $_ 8080 $source })
    $prefixRules = @($ingress | Where-Object { $_.PSObject.Properties['PrefixListId'] })
    $prefixId = if ($prefixRules.Count) { Get-CampusEicPrefix }
    if ($savedRule.Count -ne 1 -or $operatorSsh.Count -ne 1 -or $operatorWeb.Count -ne 1 -or
        $prefixRules.Count -gt 1 -or ($prefixId -and -not (Test-CampusScopedRule $prefixRules[0] 22 $prefixId -Prefix)) -or
        $ingress.Count -ne (2 + [int]($baseline -ne $source) + $prefixRules.Count) -or
        @($ingress | Where-Object { $_.SecurityGroupRuleId -ne $savedRule[0].SecurityGroupRuleId -and
            $_.SecurityGroupRuleId -notin @($state.AddedRuleIds) }).Count) { throw 'Actual ingress differs from the guarded allowlist.' }
    Write-Output 'Security group: current operator IPv4 /32 for HTTP 8080 and direct SSH; no internet DB/admin ingress.'
    $eic = if ($prefixRules.Count) { 'AWS-managed us-east-1 IPv4 prefix on TCP 22' } else { 'optional console rule off' }
    $ssm = @((Invoke-CampusAwsJson -Arguments @('ssm','describe-instance-information','--filters',
        "Key=InstanceIds,Values=$($config.instanceId)")).InstanceInformationList)
    if ($ssm.Count -ne 1 -or $ssm[0].PingStatus -ne 'Online') { throw 'Session Manager agent is not verifiably online.' }
    $eicSetup = @(Invoke-CampusDemoGuest $session @'
set -euo pipefail
rpm -q ec2-instance-connect >/dev/null
/usr/sbin/sshd -T | awk '/^authorizedkeyscommand \/opt\/aws\/bin\/eic_run_authorized_keys / {ready=1} END {exit !ready}'
if systemctl is-active --quiet campus-lf-admin.service; then echo active; else echo inactive; fi
'@)
    Write-Output "Guest access: strict SSH and EC2 Instance Connect helper verified; $eic; SSM agent online."

    $address = [string]$state.PublicIp
    $web = Invoke-WebRequest -UseBasicParsing -Uri "http://$address`:8080/health" -TimeoutSec 8
    if ($web.StatusCode -ne 200 -or ($web.Content | ConvertFrom-Json).status -ne 'ready') { throw 'External 8080 did not return HTTP 200 ready.' }
    Write-Output 'External TCP 8080: HTTP 200 ready.'

    if ($eicSetup -ccontains 'inactive') {
        $restoreAdmin = $true
        $null = Invoke-CampusDemoGuest $session 'timeout -k 5 60 systemctl start campus-lf-admin.service'
    }
    $null = Invoke-CampusDemoGuest $session @'
set -euo pipefail
for i in {1..15}; do
    if [[ $(ss -Hltn 'sport = :8001' | awk '{print $4}') == 127.0.0.1:8001 ]]; then break; fi
    sleep 1
done
test "$(ss -Hltn 'sport = :8001' | awk '{print $4}')" = 127.0.0.1:8001
test -z "$(ss -Hltn 'sport = :5432')"
test "$(docker inspect -f '{{len .HostConfig.PortBindings}}' campus-lf-db-1)" = 0
'@
    Write-Output 'Guest: PostgreSQL has no host listener or port binding; admin listens only on 127.0.0.1:8001.'
    foreach ($port in @(5432,8001)) {
        $client = [Net.Sockets.TcpClient]::new()
        try {
            $probe = $client.ConnectAsync($address,$port)
            $outcome = if ($probe.Wait(3000)) { 'connected' } else { 'timeout' }
        } catch {
            $socket = $_.Exception.GetBaseException()
            if ($socket -isnot [Net.Sockets.SocketException] -or $socket.SocketErrorCode -notin @('ConnectionRefused','TimedOut')) { throw }
            $outcome = [string]$socket.SocketErrorCode
        } finally { $client.Dispose() }
        if ($outcome -eq 'connected') { throw "Unexpected direct connection on TCP $port." }
        Write-Output "External TCP ${port}: $outcome (corroborated by SG and guest checks)."
    }

    $stage = 'strict loopback admin tunnel'
    if (Test-LoopbackTcpPort -Port 18001) {
        $listeners = @(Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort 18001 -State Listen)
        if ($listeners.Count -ne 1) { throw 'Existing loopback listener cannot be verified.' }
        $process = Get-CimInstance Win32_Process -Filter "ProcessId = $($listeners[0].OwningProcess)"
        if ($process.Name -ne 'ssh.exe' -or $process.CommandLine -notmatch 'HostKeyAlias=campus-lf-project' -or
            $process.CommandLine -notmatch 'StrictHostKeyChecking=yes' -or
            $process.CommandLine -notmatch '-L\s+["]?(?:127\.0\.0\.1:)?18001:127\.0\.0\.1:8001' -or
            $process.CommandLine -notmatch [regex]::Escape($session.Target)) {
            throw 'Existing local listener is not a verified strict project tunnel. Close it and rerun.'
        }
    } else {
        $argsSsh = $session.Options + @('-o','ExitOnForwardFailure=yes','-N','-L','127.0.0.1:18001:127.0.0.1:8001',$session.Target)
        $quoted = $argsSsh | ForEach-Object { '"' + $_ + '"' }
        $tunnel = Start-Process -FilePath (Get-Command ssh).Source -ArgumentList $quoted -WindowStyle Hidden -PassThru
        for ($attempt=0; $attempt -lt 16 -and -not $tunnel.HasExited; $attempt++) {
            if (Test-LoopbackTcpPort -Port 18001) { break }
            Start-Sleep -Milliseconds 250
        }
        if ($tunnel.HasExited -or -not (Test-LoopbackTcpPort -Port 18001)) { throw 'Strict loopback admin SSH tunnel did not start.' }
    }
    $stage = 'admin authentication challenge'
    try {
        $reply = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:18001/admin' -TimeoutSec 6
        $challenge = [int]$reply.StatusCode
    } catch {
        if (-not $_.Exception.PSObject.Properties['Response'] -or -not $_.Exception.Response) { throw }
        $challenge = [int]$_.Exception.Response.StatusCode
    }
    if ($challenge -ne 401) { throw 'The tunneled admin route did not return HTTP 401.' }
    Write-Output 'Strict SSH admin tunnel: HTTP 401 authentication challenge.'
    try {
        $end = [DateTime]::UtcNow
        $metric = Invoke-CampusAwsJson -Arguments @('cloudwatch','get-metric-statistics','--namespace','AWS/EC2','--metric-name','CPUUtilization',
            '--dimensions',"Name=InstanceId,Value=$($config.instanceId)",'--start-time',$end.AddMinutes(-30).ToString('o'),
            '--end-time',$end.ToString('o'),'--period','300','--statistics','Average')
        $samples = @($metric.Datapoints | Sort-Object Timestamp)
        if ($samples.Count) { Write-Output ('CloudWatch: latest 5-minute EC2 CPU average {0:F2}%.' -f $samples[-1].Average) }
        else { Write-Output 'CloudWatch: no CPU datapoints yet in the bounded window.' }
    } catch {
        if ($_.Exception.Message -cmatch '^AWS CLI operation [A-Za-z0-9 -]+ failed: [A-Za-z0-9_.-]+$') {
            Write-Output $_.Exception.Message
        }
        Write-Output 'CloudWatch CPU unavailable to the operator; use EC2 status and guest monitoring.'
    }
    $passed = $true
} catch {
    Write-Output "Network verification failed during $stage; check the last successful stage and the guarded run."
    if ($_.Exception.Message -cmatch '^AWS CLI operation [A-Za-z0-9 -]+ failed: [A-Za-z0-9_.-]+$') {
        Write-Output $_.Exception.Message
    }
} finally {
    try {
        if ($tunnel -and -not $tunnel.HasExited) {
            Stop-Process -Id $tunnel.Id
            if (-not $tunnel.WaitForExit(3000)) { throw 'Diagnostic tunnel did not close.' }
        }
        if ($restoreAdmin) { $null = Invoke-CampusDemoGuest $session 'timeout -k 5 60 systemctl stop campus-lf-admin.service' }
    } catch {
        $passed = $false
        Write-Output 'Diagnostic cleanup failed; inspect the local tunnel and guest admin service.'
    } finally {
        if ($lock) { $lock.Dispose() }
    }
}
if (-not $passed) { Write-Output 'Overall network: FAIL'; exit 1 }
Write-Output 'Overall network: PASS'
