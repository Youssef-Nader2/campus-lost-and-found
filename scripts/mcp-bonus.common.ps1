Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$script:BonusName = 'campus-mcp-bonus'
$script:BonusLocal = Join-Path $env:LOCALAPPDATA 'CampusMcpBonus'
$script:BonusKey = Join-Path $BonusLocal 'operator-ed25519'
$script:BonusKnownHosts = Join-Path $BonusLocal 'known_hosts'
$script:BonusRoot = Split-Path $PSScriptRoot -Parent

function Invoke-BonusAws {
    param([Parameter(Mandatory)][string[]] $Arguments)
    $json = & aws @Arguments --profile campus-lab --region us-east-1 --no-cli-pager --output json --cli-connect-timeout 10 --cli-read-timeout 25
    if ($LASTEXITCODE -ne 0) { throw "AWS $($Arguments[0..1] -join ' ') failed." }
    if ($json) { $json | ConvertFrom-Json }
}

function Get-BonusInstance {
    $null = Invoke-BonusAws @('sts', 'get-caller-identity')
    $inventory = Invoke-BonusAws @('ec2', 'describe-instances', '--filters',
        "Name=tag:Name,Values=$BonusName", "Name=tag:Project,Values=$BonusName",
        'Name=instance-state-name,Values=pending,running,stopping,stopped')
    $instances = @($inventory.Reservations | ForEach-Object { $_.Instances })
    if ($instances.Count -ne 1) { throw 'Expected exactly one dedicated bonus EC2 instance in campus-lab.' }
    $instance = $instances[0]
    if ($instance.KeyName -ne $BonusName -or
        $instance.SecurityGroups.Count -ne 1 -or $instance.SecurityGroups[0].GroupName -ne $BonusName -or
        $instance.MetadataOptions.HttpTokens -ne 'required' -or
        $instance.MetadataOptions.HttpPutResponseHopLimit -ne 1 -or
        $instance.PSObject.Properties['IamInstanceProfile']) {
        throw 'The instance does not meet the dedicated bonus identity and security requirements.'
    }
    $instance
}

function Get-BonusRules {
    param($Instance)
    $group = $Instance.SecurityGroups[0].GroupId
    $interfaces = Invoke-BonusAws @('ec2', 'describe-network-interfaces', '--filters', "Name=group-id,Values=$group")
    if (@($interfaces.NetworkInterfaces).Count -ne 1 -or
        $interfaces.NetworkInterfaces[0].Attachment.InstanceId -ne $Instance.InstanceId) {
        throw 'The bonus security group must belong exclusively to this instance.'
    }
    $inventory = Invoke-BonusAws @('ec2', 'describe-security-group-rules', '--filters', "Name=group-id,Values=$group")
    $rules = @($inventory.SecurityGroupRules | Where-Object { !$_.IsEgress })
    $https = @($rules | Where-Object {
        $_.IpProtocol -eq 'tcp' -and $_.FromPort -eq 443 -and $_.ToPort -eq 443 -and
        $_.PSObject.Properties['CidrIpv4'] -and $_.CidrIpv4 -eq '0.0.0.0/0'
    })
    $ssh = @($rules | Where-Object {
        $_.IpProtocol -eq 'tcp' -and $_.FromPort -eq 22 -and $_.ToPort -eq 22 -and
        $_.PSObject.Properties['CidrIpv4'] -and $_.CidrIpv4 -match '^\d+(\.\d+){3}/32$'
    })
    if ($https.Count -ne 1 -or $ssh.Count -gt 1 -or $rules.Count -ne ($https.Count + $ssh.Count)) {
        throw 'Unexpected ingress on the dedicated bonus security group.'
    }
    $ssh
}

function Set-BonusOperatorIngress {
    param($Instance)
    $existing = Get-BonusRules $Instance
    $group = $Instance.SecurityGroups[0].GroupId
    $ip = (& curl.exe --ipv4 --fail --silent --show-error --max-time 15 https://checkip.amazonaws.com)
    if ($LASTEXITCODE -ne 0 -or "$ip".Trim() -notmatch '^\d{1,3}(\.\d{1,3}){3}$') {
        throw 'Unable to determine public operator IPv4.'
    }
    $cidr = "$(([ipaddress]$ip.Trim()).IPAddressToString)/32"
    if ($existing -and $existing.CidrIpv4 -eq $cidr) { return }
    if ($existing) {
        $temp = New-TemporaryFile
        try {
            @{ GroupId=$group; SecurityGroupRules=@(@{
                SecurityGroupRuleId=$existing.SecurityGroupRuleId
                SecurityGroupRule=@{ IpProtocol='tcp'; FromPort=22; ToPort=22; CidrIpv4=$cidr }
            }) } | ConvertTo-Json -Depth 5 | Set-Content $temp.FullName -Encoding ascii
            $null = Invoke-BonusAws @('ec2', 'modify-security-group-rules', '--cli-input-json', "file://$($temp.FullName)")
        } finally { Remove-Item -LiteralPath $temp.FullName }
    } else {
        $null = Invoke-BonusAws @('ec2', 'authorize-security-group-ingress', '--group-id', $group,
            '--protocol', 'tcp', '--port', '22', '--cidr', $cidr)
    }
}

function Get-BonusSshOptions {
    param($Instance)
    if (!(Test-Path -LiteralPath $BonusKey) -or !(Test-Path -LiteralPath $BonusKnownHosts)) {
        throw 'The operator key and AWS-console-verified host key are required in LocalAppData/CampusMcpBonus.'
    }
    @('-i', $BonusKey, '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes',
      '-o', 'StrictHostKeyChecking=yes', '-o', "UserKnownHostsFile=$BonusKnownHosts",
      '-o', "HostKeyAlias=$($Instance.InstanceId)", '-o', 'ConnectTimeout=8')
}

function Invoke-BonusSsh {
    param($Instance, [string] $Command)
    $options = Get-BonusSshOptions $Instance
    & ssh @options "ubuntu@$($Instance.PublicIpAddress)" $Command.Replace("`r", '')
    if ($LASTEXITCODE -ne 0) { throw 'Bonus SSH command failed.' }
}

function Get-BonusHostname {
    param($Instance)
    if ($Instance.PublicIpAddress -notmatch '^\d{1,3}(\.\d{1,3}){3}$') {
        throw 'The running bonus instance has no public IPv4.'
    }
    ($Instance.PublicIpAddress -replace '\.', '-') + '.sslip.io'
}

function Test-BonusHttps {
    param([string] $Hostname)
    $deadline = [datetime]::UtcNow.AddMinutes(3)
    do {
        $agentStatus = & curl.exe --silent --max-time 10 --output NUL --write-out '%{http_code}' "https://$Hostname/agent/"
        $mcpStatus = & curl.exe --silent --max-time 10 --output NUL --write-out '%{http_code}' -X POST "https://$Hostname/mcp"
        if ($agentStatus -eq '200' -and $mcpStatus -eq '401') {
            Write-Host 'Public HTTPS PASS. Agent HTTP 200. Unauthenticated MCP HTTP 401.'
            return
        }
        Start-Sleep -Seconds 5
    } while ([datetime]::UtcNow -lt $deadline)
    throw "Public TLS or readiness probe failed (agent HTTP $agentStatus, MCP HTTP $mcpStatus)."
}
