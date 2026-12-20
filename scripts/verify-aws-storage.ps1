[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'ops\common.ps1')
$config = Read-CampusResourceConfig
$null = Invoke-CampusAwsJson -Arguments @('sts','get-caller-identity')

$volumes = @((Invoke-CampusAwsJson -Arguments @('ec2','describe-volumes','--volume-ids',$config.dataVolumeId)).Volumes)
$snapshots = @((Invoke-CampusAwsJson -Arguments @('ec2','describe-snapshots','--snapshot-ids',$config.snapshotId)).Snapshots)
if ($volumes.Count -ne 1 -or -not $volumes[0].Encrypted -or $volumes[0].VolumeType -ne 'gp3' -or $volumes[0].Size -ne 8 -or
    @($volumes[0].Attachments | Where-Object { $_.InstanceId -eq $config.instanceId -and $_.State -eq 'attached' }).Count -ne 1) {
    throw 'Expected attached encrypted gp3 project data volume was not verified.'
}
if ($snapshots.Count -ne 1 -or -not $snapshots[0].Encrypted -or $snapshots[0].State -ne 'completed' -or
    $snapshots[0].VolumeId -ne $config.dataVolumeId) { throw 'Expected completed encrypted project snapshot was not verified.' }

$bucket = $config.bucketName
$version = Invoke-CampusAwsJson -Arguments @('s3api','get-bucket-versioning','--bucket',$bucket)
$block = (Invoke-CampusAwsJson -Arguments @('s3api','get-public-access-block','--bucket',$bucket)).PublicAccessBlockConfiguration
$encryption = (Invoke-CampusAwsJson -Arguments @('s3api','get-bucket-encryption','--bucket',$bucket)).ServerSideEncryptionConfiguration
$ownership = (Invoke-CampusAwsJson -Arguments @('s3api','get-bucket-ownership-controls','--bucket',$bucket)).OwnershipControls
if ($version.Status -ne 'Enabled' -or -not ($block.BlockPublicAcls -and $block.IgnorePublicAcls -and
    $block.BlockPublicPolicy -and $block.RestrictPublicBuckets) -or
    $encryption.Rules[0].ApplyServerSideEncryptionByDefault.SSEAlgorithm -ne 'AES256' -or
    $ownership.Rules[0].ObjectOwnership -ne 'BucketOwnerEnforced') { throw 'Project bucket protections did not match the baseline.' }

Write-Output 'EBS: exact attached encrypted 8 GiB gp3 data volume.'
Write-Output 'Snapshot: existing encrypted data snapshot completed. No restore was run.'
Write-Output 'S3: versioning enabled; SSE-S3 default encryption; bucket-owner enforced; all four Block Public Access settings enabled.'
Write-Output 'Overall operator storage: PASS'
