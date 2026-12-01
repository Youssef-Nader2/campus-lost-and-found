Set-StrictMode -Version Latest

$script:OpsRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).ProviderPath
$script:OpsProjectName = 'campus-lf-local'
$script:OpsEnvPath = Join-Path $script:OpsRoot '.env'
$script:OpsDataRoot = Join-Path $script:OpsRoot '.local-data\ops'
$script:OpsAdminPidPath = Join-Path $script:OpsDataRoot 'admin-process.json'

function Invoke-CampusNativeCommand {
    param(
        [Parameter(Mandatory = $true)][string]$Command,
        [string[]]$Arguments = @()
    )

    if (-not (Get-Command $Command -ErrorAction SilentlyContinue)) {
        return [pscustomobject]@{ ExitCode = 127; Output = @(); ErrorOutput = @(); CombinedOutput = @() }
    }
    $previousErrorAction = $ErrorActionPreference
    $exitCode = 1
    $output = @()
    $errorOutput = @()
    $combinedOutput = @()
    try {
        # Windows PowerShell 5.1 surfaces native stderr as error records. BuildKit
        # progress is commonly written there even when docker exits successfully.
        $ErrorActionPreference = 'Continue'
        $combinedOutput = @(& $Command @Arguments 2>&1)
        $exitCode = [int]$LASTEXITCODE
        foreach ($entry in $combinedOutput) {
            if ($entry -is [System.Management.Automation.ErrorRecord]) { $errorOutput += $entry }
            else { $output += $entry }
        }
    }
    catch {
        # The process could not be launched; callers still receive a nonzero result.
        $exitCode = 1
    }
    finally { $ErrorActionPreference = $previousErrorAction }

    return [pscustomobject]@{
        ExitCode = $exitCode
        Output = @($output)
        ErrorOutput = @($errorOutput)
        CombinedOutput = @($combinedOutput)
    }
}

function Set-PrivateAcl {
    param([Parameter(Mandatory = $true)][string]$Path)

    $item = Get-Item -LiteralPath $Path -ErrorAction Stop
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent().User
    $grant = "*$($identity.Value):(F)"
    if ($item.PSIsContainer) {
        $grant = "*$($identity.Value):(OI)(CI)(F)"
    }
    $result = Invoke-CampusNativeCommand -Command 'icacls.exe' -Arguments @($Path, '/inheritance:r', '/grant:r', $grant)
    if ($result.ExitCode -ne 0) {
        throw 'Could not restrict local file permissions; the configuration was not started.'
    }
}

function Ensure-PrivateOpsDirectory {
    if (-not (Test-Path -LiteralPath $script:OpsDataRoot)) {
        New-Item -ItemType Directory -Path $script:OpsDataRoot -Force | Out-Null
    }
    Set-PrivateAcl -Path $script:OpsDataRoot
}

function Write-PrivateText {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Text
    )

    $parent = Split-Path -Parent $Path
    if (-not (Test-Path -LiteralPath $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        [IO.File]::WriteAllText($Path, '', (New-Object Text.UTF8Encoding($false)))
    }
    Set-PrivateAcl -Path $Path
    [IO.File]::WriteAllText($Path, $Text, (New-Object Text.UTF8Encoding($false)))
}

function New-LocalDatabasePassword {
    $bytes = New-Object byte[] 48
    $generator = [Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $generator.GetBytes($bytes)
    }
    finally {
        $generator.Dispose()
    }
    return [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')
}

function Get-LocalEnvValues {
    param([Parameter(Mandatory = $true)][string]$Path)

    $values = @{}
    foreach ($line in [IO.File]::ReadAllLines($Path)) {
        if ($line -match '^\s*(#|$)') { continue }
        if ($line -notmatch '^([A-Z_][A-Z0-9_]*)=(.*)$') {
            throw 'Local .env has an unsupported line; it was left unchanged.'
        }
        $values[$Matches[1]] = $Matches[2]
    }
    return $values
}

function Get-LocalProjectVolumes {
    $result = Invoke-CampusNativeCommand -Command 'docker' -Arguments @('volume', 'ls', '--quiet', '--filter', "label=com.docker.compose.project=$script:OpsProjectName")
    if ($result.ExitCode -ne 0) {
        throw 'Docker volume inventory failed; no local project resources were changed.'
    }
    return @($result.Output | ForEach-Object { ([string]$_).Trim() } | Where-Object { $_ })
}

function Ensure-LocalEnvFile {
    if (-not (Test-Path -LiteralPath $script:OpsEnvPath)) {
        $existingVolumes = @(Get-LocalProjectVolumes)
        if ($existingVolumes.Count -gt 0) {
            throw 'The local database volume exists but .env is missing. Restore its original .env before starting; the password was not replaced.'
        }
        $password = New-LocalDatabasePassword
        $lines = @(
            'POSTGRES_DB=campus',
            'POSTGRES_USER=campus',
            "POSTGRES_PASSWORD=$password",
            'APP_PORT=18080',
            'S3_BUCKET=REPLACE_WHEN_NEEDED',
            'AWS_REGION=us-east-1',
            'STORAGE_MODE=local',
            'PUBLIC_ORIGIN=http://127.0.0.1:18080',
            'ADMIN_ORIGIN=http://127.0.0.1:8001',
            'ADMIN_ENABLED=false',
            'LOCAL_STORAGE_DIR=.local-data/photos'
        )
        Write-PrivateText -Path $script:OpsEnvPath -Text (($lines -join "`n") + "`n")
        $password = $null
    }
    else {
        Set-PrivateAcl -Path $script:OpsEnvPath
    }

    $values = Get-LocalEnvValues -Path $script:OpsEnvPath
    foreach ($required in @('POSTGRES_DB', 'POSTGRES_USER', 'POSTGRES_PASSWORD')) {
        if (-not $values.ContainsKey($required) -or [string]::IsNullOrWhiteSpace($values[$required])) {
            throw 'Local .env is missing required database settings; it was not changed.'
        }
    }
    if ($values.POSTGRES_DB -notmatch '^[A-Za-z_][A-Za-z0-9_]*$' -or $values.POSTGRES_USER -notmatch '^[A-Za-z_][A-Za-z0-9_]*$') {
        throw 'Local database name or user is outside the supported safe format.'
    }
    if ($values.POSTGRES_PASSWORD -match '^(replace-|change-me|password)' -or $values.POSTGRES_PASSWORD -notmatch '^[A-Za-z0-9_-]{32,}$') {
        throw 'Local POSTGRES_PASSWORD must be a strong URL-safe value of at least 32 characters; .env was left unchanged.'
    }
    return $values
}

function Get-ProjectContainers {
    $inventory = Invoke-CampusNativeCommand -Command 'docker' -Arguments @('ps', '--all', '--quiet', '--filter', "label=com.docker.compose.project=$script:OpsProjectName")
    if ($inventory.ExitCode -ne 0) {
        throw 'Docker container inventory failed; no project resources were changed.'
    }
    $containers = @()
    foreach ($id in @($inventory.Output | ForEach-Object { ([string]$_).Trim() } | Where-Object { $_ })) {
        $inspection = Invoke-CampusNativeCommand -Command 'docker' -Arguments @('inspect', [string]$id)
        if ($inspection.ExitCode -ne 0) {
            throw 'A project-labeled Docker container could not be inspected; nothing was stopped.'
        }
        try { $container = @(($inspection.Output -join "`n") | ConvertFrom-Json)[0] }
        catch { throw 'A project-labeled Docker container had unreadable metadata; nothing was stopped.' }
        $labels = $container.Config.Labels
        $expectedRoot = [IO.Path]::GetFullPath($script:OpsRoot).TrimEnd('\')
        $actualRoot = [IO.Path]::GetFullPath([string]$labels.'com.docker.compose.project.working_dir').TrimEnd('\')
        $service = [string]$labels.'com.docker.compose.service'
        if ($labels.'com.docker.compose.project' -ne $script:OpsProjectName -or
            -not [string]::Equals($expectedRoot, $actualRoot, [StringComparison]::OrdinalIgnoreCase) -or
            $service -notin @('db', 'migrate', 'app')) {
            throw 'A container using the local project name does not match this repository; it was not changed.'
        }
        $containers += [pscustomobject]@{
            Id = [string]$container.Id
            Service = $service
            State = [string]$container.State.Status
            HostConfig = $container.HostConfig
            NetworkPorts = $container.NetworkSettings.Ports
        }
    }
    return $containers
}

function Test-ProjectPortBinding {
    param(
        [Parameter(Mandatory = $true)][object[]]$Containers,
        [Parameter(Mandatory = $true)][string]$Service,
        [Parameter(Mandatory = $true)][string]$ContainerPort,
        [Parameter(Mandatory = $true)][int]$HostPort
    )

    foreach ($container in $Containers) {
        if ($container.Service -ne $Service) { continue }
        $bindings = $container.NetworkPorts.$ContainerPort
        foreach ($binding in @($bindings)) {
            if ($binding.HostIp -eq '127.0.0.1' -and [int]$binding.HostPort -eq $HostPort) { return $true }
        }
    }
    return $false
}

function Test-LoopbackTcpPort {
    param([Parameter(Mandatory = $true)][int]$Port)

    $client = New-Object Net.Sockets.TcpClient
    try {
        $pending = $client.BeginConnect([Net.IPAddress]::Loopback, $Port, $null, $null)
        if (-not $pending.AsyncWaitHandle.WaitOne(1000)) { return $false }
        $client.EndConnect($pending)
        return $true
    }
    catch { return $false }
    finally { $client.Dispose() }
}

function Test-LocalPortFree {
    param([Parameter(Mandatory = $true)][int]$Port)

    $listener = New-Object Net.Sockets.TcpListener([Net.IPAddress]::Loopback, $Port)
    try {
        $listener.Start()
        return $true
    }
    catch [Net.Sockets.SocketException] {
        return $false
    }
    finally {
        $listener.Stop()
    }
}

function Get-AdminProcessRecord {
    Ensure-PrivateOpsDirectory
    if (-not (Test-Path -LiteralPath $script:OpsAdminPidPath)) { return $null }
    try { $record = Get-Content -LiteralPath $script:OpsAdminPidPath -Raw | ConvertFrom-Json }
    catch { throw 'The local admin process record is unreadable; no process was stopped.' }
    if (-not $record.ProcessId -or -not $record.CreationDate) {
        throw 'The local admin process record is incomplete; no process was stopped.'
    }
    $process = Get-Process -Id ([int]$record.ProcessId) -ErrorAction SilentlyContinue
    if (-not $process) {
        Remove-Item -LiteralPath $script:OpsAdminPidPath -ErrorAction Stop
        return $null
    }
    $cim = Get-CimInstance Win32_Process -Filter "ProcessId = $([int]$record.ProcessId)" -ErrorAction Stop
    $expectedPython = [IO.Path]::GetFullPath((Join-Path $script:OpsRoot '.venv\Scripts\python.exe'))
    $actualPython = [IO.Path]::GetFullPath([string]$cim.ExecutablePath)
    $command = [string]$cim.CommandLine
    if (-not [string]::Equals($expectedPython, $actualPython, [StringComparison]::OrdinalIgnoreCase) -or
        $command -notmatch '(?i)-m\s+app\.admin_server' -or
        [string]$cim.CreationDate -ne [string]$record.CreationDate -or
        [string]$record.RepositoryRoot -ne $script:OpsRoot) {
        throw 'The recorded PID no longer identifies this project admin process; no process was stopped.'
    }
    return $process
}

function Stop-ProjectAdminProcess {
    $process = Get-AdminProcessRecord
    if (-not $process) { return $false }
    Stop-Process -Id $process.Id -ErrorAction Stop
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        if (-not (Get-Process -Id $process.Id -ErrorAction SilentlyContinue)) { break }
        Start-Sleep -Milliseconds 250
    }
    if (Get-Process -Id $process.Id -ErrorAction SilentlyContinue) {
        throw 'The verified project admin process did not stop within five seconds.'
    }
    Remove-Item -LiteralPath $script:OpsAdminPidPath -ErrorAction Stop
    return $true
}

function Get-CampusResourceConfigPath {
    if ([string]::IsNullOrWhiteSpace($env:CAMPUS_LF_AWS_CONFIG)) {
        return Join-Path $env:LOCALAPPDATA 'CampusLostFound\aws-resources.json'
    }
    return [IO.Path]::GetFullPath($env:CAMPUS_LF_AWS_CONFIG)
}

function Read-CampusResourceConfig {
    $path = [IO.Path]::GetFullPath((Get-CampusResourceConfigPath))
    $repoPrefix = [IO.Path]::GetFullPath($script:OpsRoot).TrimEnd('\') + '\'
    if ($path.StartsWith($repoPrefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'AWS resource configuration must remain outside the Git worktree.'
    }
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw 'Private AWS resource configuration is unavailable; no cloud operation was attempted.'
    }
    try { $config = Get-Content -LiteralPath $path -Raw | ConvertFrom-Json }
    catch { throw 'Private AWS resource configuration is invalid JSON; no cloud operation was attempted.' }
    $required = @('instanceId', 'securityGroupId', 'vpcId', 'subnetId', 'dataVolumeId', 'snapshotId', 'bucketName', 'sshUser', 'privateKeyPath', 'knownHostsFile', 'approvedSshCidrFile')
    foreach ($name in $required) {
        if (-not $config.PSObject.Properties[$name] -or [string]::IsNullOrWhiteSpace([string]$config.$name)) {
            throw 'Private AWS resource configuration is incomplete; no cloud operation was attempted.'
        }
    }
    foreach ($name in @('accessKeyId', 'secretAccessKey', 'sessionToken', 'accountId', 'callerArn')) {
        if ($config.PSObject.Properties[$name]) {
            throw 'Private AWS resource configuration must not contain credentials or account identity fields.'
        }
    }
    if ($config.instanceId -notmatch '^i-[0-9a-f]{8,17}$' -or
        $config.securityGroupId -notmatch '^sg-[0-9a-f]{8,17}$' -or
        $config.vpcId -notmatch '^vpc-[0-9a-f]{8,17}$' -or
        $config.subnetId -notmatch '^subnet-[0-9a-f]{8,17}$' -or
        $config.dataVolumeId -notmatch '^vol-[0-9a-f]{8,17}$' -or
        $config.snapshotId -notmatch '^snap-[0-9a-f]{8,17}$' -or
        $config.bucketName -notmatch '^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$' -or
        $config.sshUser -notmatch '^[A-Za-z_][A-Za-z0-9_-]{0,31}$') {
        throw 'Private AWS resource configuration contains an invalid resource selector.'
    }
    foreach ($name in @('privateKeyPath', 'knownHostsFile', 'approvedSshCidrFile')) {
        $config.$name = [IO.Path]::GetFullPath([string]$config.$name)
        if ($config.$name.StartsWith($repoPrefix, [StringComparison]::OrdinalIgnoreCase)) {
            throw 'Private SSH material must remain outside the Git worktree.'
        }
        if (-not (Test-Path -LiteralPath $config.$name -PathType Leaf)) {
            throw 'Trusted local SSH material is unavailable; no cloud operation was attempted.'
        }
    }
    return $config
}

function Test-CampusTrustedEd25519HostKey {
    param([Parameter(Mandatory = $true)][string]$KnownHostsFile)

    $result = Invoke-CampusNativeCommand -Command 'ssh-keygen' -Arguments @('-F', 'campus-lf-project', '-f', $KnownHostsFile)
    if ($result.ExitCode -ne 0) { return $false }
    foreach ($line in $result.Output) {
        if ([string]$line -match '^\S+\s+ssh-ed25519\s+') { return $true }
    }
    return $false
}

function Write-CampusPrivateJson {
    param([Parameter(Mandatory = $true)][string]$Path, [Parameter(Mandatory = $true)][object]$Value)
    $folder = Split-Path -Parent $Path
    if (-not (Test-Path -LiteralPath $folder)) { New-Item -ItemType Directory -Path $folder -Force | Out-Null }
    Set-PrivateAcl -Path $folder
    $json = $Value | ConvertTo-Json -Depth 8
    Write-PrivateText -Path $Path -Text ($json + "`n")
}

function Assert-CampusAwsEnvironment {
    $credentialVars = @(
        'AWS_ACCESS_KEY_ID', 'AWS_SECRET_ACCESS_KEY', 'AWS_SESSION_TOKEN',
        'AWS_SECURITY_TOKEN', 'AWS_ROLE_ARN', 'AWS_WEB_IDENTITY_TOKEN_FILE',
        'AWS_CONTAINER_CREDENTIALS_RELATIVE_URI', 'AWS_CONTAINER_CREDENTIALS_FULL_URI',
        'AWS_ENDPOINT_URL', 'AWS_ENDPOINT_URL_STS', 'AWS_ENDPOINT_URL_EC2',
        'AWS_ENDPOINT_URL_S3', 'AWS_ENDPOINT_URL_S3API', 'AWS_CONFIG_FILE',
        'AWS_SHARED_CREDENTIALS_FILE'
    )
    $overrides = @($credentialVars | Where-Object { [Environment]::GetEnvironmentVariable($_) })
    if ($overrides.Count -gt 0) {
        throw 'Inherited AWS credential, endpoint, or config overrides are set; clear them before using the campus-lab profile.'
    }
    if ($env:AWS_PROFILE -and $env:AWS_PROFILE -ne 'campus-lab') {
        throw 'AWS_PROFILE selects another profile; unset it before using campus-lab.'
    }
}

function Get-SanitizedAwsErrorClass {
    param([string]$Text)

    if ($Text -match 'ExpiredToken') { return 'ExpiredToken' }
    if ($Text -match 'InvalidClientTokenId|SignatureDoesNotMatch') { return 'CredentialValidationFailed' }
    if ($Text -match 'AccessDenied|UnauthorizedOperation|AuthFailure') { return 'AccessDenied' }
    if ($Text -match 'InvalidPermission\.Duplicate') { return 'DuplicatePermission' }
    if ($Text -match 'InvalidGroup\.NotFound|InvalidInstanceID\.NotFound|InvalidVolume\.NotFound|InvalidSnapshot\.NotFound') { return 'ResourceNotFound' }
    if ($Text -match 'IncorrectInstanceState') { return 'IncorrectInstanceState' }
    if ($Text -match 'Throttl|RequestLimitExceeded|TooManyRequests') { return 'Throttled' }
    if ($Text -match 'Could not connect to endpoint URL|ConnectTimeoutError|ReadTimeoutError') { return 'EndpointUnavailable' }
    if ($Text -match 'Unable to locate credentials|could not be found') { return 'ProfileUnavailable' }
    if ($Text -match 'timed out|Timeout') { return 'Timeout' }
    if ($Text -match 'An error occurred \((?<code>[A-Za-z][A-Za-z0-9_.-]+)\)') { return ('ServiceError_' + $Matches.code) }
    if ($Text -match 'Error parsing parameter|Unknown options|Invalid JSON') { return 'InvalidCliRequest' }
    return 'AWS_CLI_ERROR'
}

function Invoke-CampusAwsJson {
    param([Parameter(Mandatory = $true)][string[]]$Arguments)

    Assert-CampusAwsEnvironment
    $awsArgs = @($Arguments) + @('--profile', 'campus-lab', '--region', 'us-east-1', '--no-cli-pager', '--output', 'json')
    $result = Invoke-CampusNativeCommand -Command 'aws' -Arguments $awsArgs
    if ($result.ExitCode -ne 0) {
        $text = [string]($result.CombinedOutput -join ' ')
        $operation = [string]$Arguments[0]
        if ($Arguments.Count -gt 1) { $operation += ' ' + [string]$Arguments[1] }
        throw ("AWS CLI operation " + $operation + " failed: " + (Get-SanitizedAwsErrorClass -Text $text))
    }
    try { return (($result.Output -join "`n") | ConvertFrom-Json) }
    catch { throw 'AWS CLI returned unreadable JSON.' }
}

function Invoke-CampusAwsText {
    param([Parameter(Mandatory = $true)][string[]]$Arguments)

    Assert-CampusAwsEnvironment
    $awsArgs = @($Arguments) + @('--profile', 'campus-lab', '--region', 'us-east-1', '--no-cli-pager', '--output', 'text')
    $result = Invoke-CampusNativeCommand -Command 'aws' -Arguments $awsArgs
    if ($result.ExitCode -ne 0) {
        $text = [string]($result.CombinedOutput -join ' ')
        $operation = [string]$Arguments[0]
        if ($Arguments.Count -gt 1) { $operation += ' ' + [string]$Arguments[1] }
        throw ("AWS CLI operation " + $operation + " failed: " + (Get-SanitizedAwsErrorClass -Text $text))
    }
    return ([string]($result.Output -join "`n")).Trim()
}
