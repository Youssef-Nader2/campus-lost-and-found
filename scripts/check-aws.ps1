[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'ops\common.ps1')

function Get-CallerRoleName {
    $identity = Invoke-CampusAwsJson -Arguments @('sts', 'get-caller-identity')
    $resource = ([string]$identity.Arn -split ':')[5]
    $segments = $resource -split '/'
    if ($segments[0] -eq 'assumed-role' -or $segments[0] -eq 'role') {
        return $segments[1]
    }
    return $segments[0]
}

function Write-ProjectInventory {
    param([Parameter(Mandatory = $true)][object]$Config)

    $instanceResponse = Invoke-CampusAwsJson -Arguments @('ec2', 'describe-instances', '--instance-ids', [string]$Config.instanceId)
    $instances = @($instanceResponse.Reservations | ForEach-Object { $_.Instances })
    if ($instances.Count -ne 1 -or $instances[0].VpcId -ne $Config.vpcId -or $instances[0].SubnetId -ne $Config.subnetId -or $instances[0].InstanceType -ne 't3.small') {
        throw 'The exact project EC2 selector did not match its expected network/type.'
    }
    $instance = $instances[0]
    if (@($instance.SecurityGroups | Where-Object { $_.GroupId -eq $Config.securityGroupId }).Count -ne 1) {
        throw 'The exact project EC2 security group association did not match.'
    }
    Write-Output ('EC2 project instance: PASS state=' + [string]$instance.State.Name + ' type=t3.small')

    $volumeResponse = Invoke-CampusAwsJson -Arguments @('ec2', 'describe-volumes', '--volume-ids', [string]$Config.dataVolumeId)
    $volumes = @($volumeResponse.Volumes)
    if ($volumes.Count -ne 1 -or -not $volumes[0].Encrypted -or @($volumes[0].Attachments | Where-Object { $_.InstanceId -eq $Config.instanceId }).Count -ne 1) {
        throw 'The exact encrypted project data volume did not match its expected attachment.'
    }
    Write-Output ('EBS data volume: PASS state=' + [string]$volumes[0].State + ' encrypted=true sizeGiB=' + [string]$volumes[0].Size)

    $snapshotResponse = Invoke-CampusAwsJson -Arguments @('ec2', 'describe-snapshots', '--snapshot-ids', [string]$Config.snapshotId)
    $snapshots = @($snapshotResponse.Snapshots)
    if ($snapshots.Count -ne 1 -or -not $snapshots[0].Encrypted -or $snapshots[0].VolumeId -ne $Config.dataVolumeId) {
        throw 'The exact encrypted project snapshot did not match its source volume.'
    }
    Write-Output ('EBS snapshot: PASS state=' + [string]$snapshots[0].State)

    $versioning = Invoke-CampusAwsJson -Arguments @('s3api', 'get-bucket-versioning', '--bucket', [string]$Config.bucketName)
    $publicBlock = Invoke-CampusAwsJson -Arguments @('s3api', 'get-public-access-block', '--bucket', [string]$Config.bucketName)
    $block = $publicBlock.PublicAccessBlockConfiguration
    $protected = $block.BlockPublicAcls -and $block.IgnorePublicAcls -and $block.BlockPublicPolicy -and $block.RestrictPublicBuckets
    if ($versioning.Status -ne 'Enabled' -or -not $protected) {
        throw 'The project S3 bucket did not match the expected versioning/public-access baseline.'
    }
    Write-Output 'S3 bucket: PASS versioning=Enabled blockPublicAccess=all-four-enabled'
}

try {
    Assert-CampusAwsEnvironment
    $role = Get-CallerRoleName
    Write-Output ('PASS: campus-lab authentication succeeded; role=' + $role)
    $instanceCount = Invoke-CampusAwsText -Arguments @('ec2', 'describe-instances', '--query', 'length(Reservations[].Instances[])')
    $volumeCount = Invoke-CampusAwsText -Arguments @('ec2', 'describe-volumes', '--query', 'length(Volumes[])')
    $bucketCount = Invoke-CampusAwsText -Arguments @('s3api', 'list-buckets', '--query', 'length(Buckets[])')
    Write-Output ('Read-only inventory counts: EC2=' + $instanceCount + ' EBS=' + $volumeCount + ' S3=' + $bucketCount)

    $configPath = Get-CampusResourceConfigPath
    if (Test-Path -LiteralPath $configPath -PathType Leaf) {
        $config = Read-CampusResourceConfig
        Write-ProjectInventory -Config $config
    }
    else {
        Write-Output 'BLOCKED: project-specific state and bucket controls need the private local AWS resource config; no resource identifiers were inferred.'
    }
}
catch {
    $errorText = [string]$_.Exception.Message
    if ($_.ErrorDetails) { $errorText += ' ' + [string]$_.ErrorDetails }
    $errorClass = Get-SanitizedAwsErrorClass -Text $errorText
    if ($errorClass -eq 'AWS_CLI_ERROR') {
        $errorClass = $_.Exception.GetType().Name
    }
    Write-Output ('FAIL/BLOCKED: ' + $errorClass)
    exit 1
}
