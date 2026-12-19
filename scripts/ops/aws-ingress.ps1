# Shared guarded ingress operations. Resource selectors remain in the private run record.

function Enter-CampusIngressLock {
    $file = Join-Path $env:LOCALAPPDATA 'CampusLostFound\aws-ingress.lock'
    try { [IO.File]::Open($file, 'OpenOrCreate', 'ReadWrite', 'None') }
    catch { throw 'Another guarded start, switch, or stop is in progress on this workstation.' }
}

function Get-CampusOperatorCidr {
    $value = ([string](Invoke-RestMethod -Uri 'https://checkip.amazonaws.com' -TimeoutSec 10)).Trim()
    $ip = $null
    if ($value -notmatch '^\d{1,3}(\.\d{1,3}){3}$' -or
        -not [Net.IPAddress]::TryParse($value, [ref]$ip) -or
        $ip.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork) {
        throw 'Could not verify the current public IPv4 address.'
    }
    $ip.ToString() + '/32'
}

function Get-CampusEicPrefix {
    $name = 'com.amazonaws.us-east-1.ec2-instance-connect'
    $lists = (Invoke-CampusAwsJson -Arguments @('ec2', 'describe-managed-prefix-lists', '--filters',
        'Name=owner-id,Values=AWS', "Name=prefix-list-name,Values=$name")).PrefixLists
    if (@($lists).Count -ne 1 -or $lists[0].OwnerId -cne 'AWS' -or $lists[0].PrefixListName -cne $name -or
        $lists[0].AddressFamily -ne 'IPv4' -or $lists[0].State -notin @('create-complete','modify-complete','restore-complete') -or
        $lists[0].PrefixListId -notmatch '^pl-[0-9a-f]+$') {
        throw 'The AWS-owned us-east-1 IPv4 EC2 Instance Connect prefix list could not be verified.'
    }
    $lists[0].PrefixListId
}

function Get-CampusIngress($Config) {
    (Invoke-CampusAwsJson -Arguments @('ec2','describe-security-group-rules','--filters',"Name=group-id,Values=$($Config.securityGroupId)")).SecurityGroupRules |
        Where-Object { -not $_.IsEgress }
}

function Test-CampusScopedRule($Rule, [int]$Port, [string]$Source, [switch]$Prefix) {
    $property = if ($Prefix) { 'PrefixListId' } else { 'CidrIpv4' }
    return ($Rule.IpProtocol -eq 'tcp' -and $Rule.FromPort -eq $Port -and $Rule.ToPort -eq $Port -and
        $Rule.PSObject.Properties[$property] -and $Rule.$property -ceq $Source)
}

function Sync-CampusPendingIngress($Config, $State, [string]$Path) {
    if (-not $State.PSObject.Properties['PendingIngress'] -or -not $State.PendingIngress) { return }
    $pending = $State.PendingIngress
    $matches = @(Get-CampusIngress $Config | Where-Object {
        $_.PSObject.Properties['Description'] -and $_.Description -ceq $pending.Description -and
        (Test-CampusScopedRule $_ $pending.Port $pending.Source -Prefix:$pending.Prefix)
    })
    if ($matches.Count -gt 1) { throw 'More than one ingress rule matches the private operation record.' }
    if ($matches.Count -eq 1) {
        $id = [string]$matches[0].SecurityGroupRuleId
        if ($id -notmatch '^sgr-[0-9a-f]{8,17}$') { throw 'AWS returned an invalid ingress rule selector.' }
        $State.AddedRuleIds = @($State.AddedRuleIds | Where-Object { $_ -and $_ -ne $id }) + @($id)
        $State.PendingIngress = $null
        Write-CampusPrivateJson -Path $Path -Value $State
    }
}

function Add-CampusScopedIngress($Config, $State, [string]$Path, [int]$Port, [string]$Source, [switch]$Prefix) {
    if (($Prefix -and ($Port -ne 22 -or $Source -notmatch '^pl-[0-9a-f]+$')) -or
        (-not $Prefix -and ($Port -notin @(22,8080) -or $Source -notmatch '^\d{1,3}(\.\d{1,3}){3}/32$'))) {
        throw 'Invalid guarded ingress port or source.'
    }
    if ($State.PSObject.Properties['PendingIngress'] -and $State.PendingIngress) {
        throw 'Reconcile the earlier ingress operation through guarded stop before adding a rule.'
    }
    $description = 'Temporary campus-lf ' + [guid]::NewGuid().ToString('N')
    $State | Add-Member -NotePropertyName PendingIngress -NotePropertyValue ([pscustomobject]@{
        Description = $description; Port = $Port; Source = $Source; Prefix = [bool]$Prefix
    }) -Force
    Write-CampusPrivateJson -Path $Path -Value $State
    $permission = @{ IpProtocol = 'tcp'; FromPort = $Port; ToPort = $Port }
    if ($Prefix) { $permission.PrefixListIds = @(@{PrefixListId = $Source; Description = $description}) }
    else { $permission.IpRanges = @(@{CidrIp = $Source; Description = $description}) }
    $directory = Join-Path $env:LOCALAPPDATA 'CampusLostFound\aws-cli-input'
    New-Item -ItemType Directory -Path $directory -Force | Out-Null
    Set-PrivateAcl -Path $directory
    $file = Join-Path $directory ([guid]::NewGuid().ToString('N') + '.json')
    try {
        Write-PrivateText -Path $file -Text (ConvertTo-Json -InputObject @($permission) -Depth 5 -Compress)
        try {
            $response = Invoke-CampusAwsJson -Arguments @('ec2','authorize-security-group-ingress','--group-id',
                $Config.securityGroupId,'--ip-permissions',('file://' + $file))
        } catch {
            if ($_.Exception.Message -match 'failed: (AccessDenied|DuplicatePermission|ExpiredToken|CredentialValidationFailed|ResourceNotFound|InvalidCliRequest)$') {
                $State.PendingIngress = $null
                Write-CampusPrivateJson -Path $Path -Value $State
            }
            throw
        }
        $ids = @($response.SecurityGroupRules.SecurityGroupRuleId)
        if ($ids.Count -ne 1 -or $ids[0] -notmatch '^sgr-[0-9a-f]{8,17}$') {
            throw 'AWS did not return exactly one temporary ingress rule ID.'
        }
        $State.AddedRuleIds = @($State.AddedRuleIds | Where-Object { $_ }) + @([string]$ids[0])
        $State.PendingIngress = $null
        Write-CampusPrivateJson -Path $Path -Value $State
    } finally {
        if (Test-Path -LiteralPath $file -PathType Leaf) { [IO.File]::Delete($file) }
    }
}

function Remove-CampusOwnedIngress($Config, $State, [string]$Path, [switch]$KeepPrefix, [string]$KeepCidr) {
    Sync-CampusPendingIngress $Config $State $Path
    $expected = @($State.AddedRuleIds | Where-Object { $_ })
    if (@($expected | Where-Object { $_ -notmatch '^sgr-[0-9a-f]{8,17}$' }).Count) {
        throw 'Private cleanup record contains an invalid ingress rule ID.'
    }
    $rules = @(Get-CampusIngress $Config)
    $baseline = @($rules | Where-Object { Test-CampusScopedRule $_ 22 $State.BaselineSshCidr })
    if ($baseline.Count -ne 1 -or $baseline[0].SecurityGroupRuleId -in $expected) {
        throw 'The saved SSH baseline is absent or incorrectly marked as temporary.'
    }
    $remove = @($rules | Where-Object {
        $_.SecurityGroupRuleId -in $expected -and
        -not ($KeepPrefix -and $_.PSObject.Properties['PrefixListId']) -and
        -not ($KeepCidr -and $_.PSObject.Properties['CidrIpv4'] -and $_.CidrIpv4 -eq $KeepCidr)
    } | ForEach-Object { $_.SecurityGroupRuleId })
    if ($remove.Count) {
        Invoke-CampusAwsJson -Arguments (@('ec2','revoke-security-group-ingress','--group-id',
            $Config.securityGroupId,'--security-group-rule-ids') + $remove) | Out-Null
    }
    $State.AddedRuleIds = @($expected | Where-Object { $_ -notin $remove })
    Write-CampusPrivateJson -Path $Path -Value $State
}
