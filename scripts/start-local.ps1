[CmdletBinding()]
param([Security.SecureString]$AdminPassword)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'ops\common.ps1')

function Set-ProcessEnvironment {
    param([hashtable]$Values, [string[]]$RemoveNames = @())

    $saved = @{}
    foreach ($name in @($Values.Keys) + $RemoveNames) {
        if (-not $saved.ContainsKey($name)) {
            $saved[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        }
    }
    foreach ($name in $RemoveNames) {
        [Environment]::SetEnvironmentVariable($name, $null, 'Process')
    }
    foreach ($name in $Values.Keys) {
        [Environment]::SetEnvironmentVariable($name, [string]$Values[$name], 'Process')
    }
    return $saved
}

function Restore-ProcessEnvironment {
    param([hashtable]$Saved)
    foreach ($name in $Saved.Keys) {
        [Environment]::SetEnvironmentVariable($name, $Saved[$name], 'Process')
    }
}

function Wait-LocalHttp {
    param([string]$Url, [hashtable]$Headers = @{}, [int]$Attempts = 30)
    for ($attempt = 0; $attempt -lt $Attempts; $attempt++) {
        try {
            $response = Invoke-WebRequest -UseBasicParsing -Uri $Url -Headers $Headers -TimeoutSec 3
            if ([int]$response.StatusCode -eq 200) { return $true }
        }
        catch { }
        Start-Sleep -Seconds 2
    }
    return $false
}

function Wait-AdminChallenge {
    param([int]$Attempts = 6)
    for ($attempt = 0; $attempt -lt $Attempts; $attempt++) {
        try {
            $response = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8001/admin' -TimeoutSec 3
            if ([int]$response.StatusCode -eq 200) { return $false }
        }
        catch {
            if ($_.Exception.Response -and [int]$_.Exception.Response.StatusCode -eq 401) { return $true }
        }
        Start-Sleep -Seconds 1
    }
    return $false
}

function Ensure-LocalPython {
    $python = Join-Path $script:OpsRoot '.venv\Scripts\python.exe'
    if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
        throw 'Python Launcher is missing; install Python 3.12 and retry.'
    }
    $version = Invoke-CampusNativeCommand -Command 'py' -Arguments @('-3.12', '--version')
    if ($version.ExitCode -ne 0 -or [string]($version.Output -join ' ') -notmatch 'Python 3\.12\.') {
        throw 'Python 3.12 is required for the host-native admin listener.'
    }
    if (-not (Test-Path -LiteralPath $python)) {
        $venvResult = Invoke-CampusNativeCommand -Command 'py' -Arguments @('-3.12', '-m', 'venv', (Join-Path $script:OpsRoot '.venv'))
        if ($venvResult.ExitCode -ne 0) { throw 'Could not create the isolated Python environment.' }
    }
    $imports = Invoke-CampusNativeCommand -Command $python -Arguments @('-c', 'import alembic, fastapi, psycopg, uvicorn')
    if ($imports.ExitCode -ne 0) {
        $install = Invoke-CampusNativeCommand -Command $python -Arguments @('-m', 'pip', 'install', '--disable-pip-version-check', '--require-hashes', '-r', (Join-Path $script:OpsRoot 'requirements.lock'))
        if ($install.ExitCode -ne 0) { throw 'Locked host-native admin dependencies could not be installed.' }
    }
    return $python
}

$savedEnvironment = $null
$plainAdminPassword = $null
$passwordPointer = [IntPtr]::Zero
$adminStartedHere = $false

try {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw 'Docker CLI is missing; install Docker Desktop with the Linux engine.'
    }
    $dockerInfo = Invoke-CampusNativeCommand -Command 'docker' -Arguments @('info', '--format', '{{.OSType}}')
    if ($dockerInfo.ExitCode -ne 0 -or ([string]($dockerInfo.Output -join '')).Trim() -ne 'linux') {
        throw 'Docker Desktop Linux engine is unavailable.'
    }

    $envValues = Ensure-LocalEnvFile
    $containers = Get-ProjectContainers
    foreach ($portCheck in @(
        @{Port = 18080; Service = 'app'; ContainerPort = '8000/tcp'},
        @{Port = 15432; Service = 'db'; ContainerPort = '5432/tcp'}
    )) {
        if (-not (Test-LocalPortFree -Port $portCheck.Port) -and
            -not (Test-ProjectPortBinding -Containers $containers -Service $portCheck.Service -ContainerPort $portCheck.ContainerPort -HostPort $portCheck.Port)) {
            throw "Required loopback port $($portCheck.Port) is busy outside this project. No service was started."
        }
    }

    Ensure-PrivateOpsDirectory
    $existingAdmin = Get-AdminProcessRecord
    if (-not (Test-LocalPortFree -Port 8001) -and -not $existingAdmin) {
        throw 'Loopback admin port 8001 is busy outside this project; no process was stopped.'
    }

    $python = Ensure-LocalPython
    $envPath = $script:OpsEnvPath
    $localValues = @{
        POSTGRES_DB = $envValues.POSTGRES_DB
        POSTGRES_USER = $envValues.POSTGRES_USER
        POSTGRES_PASSWORD = $envValues.POSTGRES_PASSWORD
        APP_PORT = '18080'
        ADMIN_DB_PORT = '15432'
        STORAGE_MODE = 'local'
        S3_BUCKET = 'REPLACE_WHEN_NEEDED'
        AWS_REGION = 'us-east-1'
        PUBLIC_ORIGIN = 'http://127.0.0.1:18080'
        ADMIN_ORIGIN = 'http://127.0.0.1:8001'
        ADMIN_ENABLED = 'false'
        LOCAL_STORAGE_DIR = (Join-Path $script:OpsRoot '.local-data\photos')
    }
    $savedEnvironment = Set-ProcessEnvironment -Values $localValues
    $composeBase = @(
        'compose', '--project-name', $script:OpsProjectName,
        '--project-directory', $script:OpsRoot,
        '--env-file', $envPath,
        '--file', (Join-Path $script:OpsRoot 'compose.yaml'),
        '--file', (Join-Path $script:OpsRoot 'compose.local.yaml'),
        '--file', (Join-Path $script:OpsRoot 'compose.local-admin.yaml')
    )
    $composeConfig = Invoke-CampusNativeCommand -Command 'docker' -Arguments ($composeBase + @('config', '--quiet'))
    if ($composeConfig.ExitCode -ne 0) { throw 'Local Compose configuration is invalid; sensitive output was suppressed.' }

    # Reuse the already built image. Build only when no local image is available.
    $image = Invoke-CampusNativeCommand -Command 'docker' -Arguments @('image', 'inspect', '--format', '{{.Id}}', 'campus-lost-and-found-api:local')
    if ($image.ExitCode -ne 0) {
        $build = Invoke-CampusNativeCommand -Command 'docker' -Arguments ($composeBase + @('build', 'app'))
        if ($build.ExitCode -ne 0) { throw 'The local app image is missing and its build failed; existing volumes were preserved.' }
    }
    $start = Invoke-CampusNativeCommand -Command 'docker' -Arguments ($composeBase + @('up', '--detach', '--wait'))
    if ($start.ExitCode -ne 0) { throw 'Local Compose startup failed; sensitive output was suppressed. The named data volumes were not removed.' }
    if (-not (Test-LoopbackTcpPort -Port 15432)) {
        $dbRepair = Invoke-CampusNativeCommand -Command 'docker' -Arguments ($composeBase + @('up', '--detach', '--no-deps', '--force-recreate', '--wait', 'db'))
        if ($dbRepair.ExitCode -ne 0) { throw 'The loopback database binding was inactive and its data-preserving repair failed.' }
        if (-not (Test-LoopbackTcpPort -Port 15432)) {
            throw 'The host-side PostgreSQL port is not reachable on loopback; the local admin listener was not started.'
        }
    }
    if (-not (Wait-LocalHttp -Url 'http://127.0.0.1:18080/health')) {
        throw 'The local application did not become healthy within 60 seconds. Use stop-local.ps1 to stop this project without removing data.'
    }

    if (-not $existingAdmin) {
        if (-not $AdminPassword) {
            $AdminPassword = Read-Host 'Enter a strong local admin password (minimum 32 characters)' -AsSecureString
        }
        $passwordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($AdminPassword)
        $plainAdminPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPointer)
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPointer)
        $passwordPointer = [IntPtr]::Zero
        if ($plainAdminPassword.Length -lt 32 -or $plainAdminPassword -match '[\r\n\x00]') {
            throw 'Admin password does not meet the local password policy.'
        }

        $logRoot = Join-Path $script:OpsDataRoot 'admin-logs'
        if (-not (Test-Path -LiteralPath $logRoot)) { New-Item -ItemType Directory -Path $logRoot -Force | Out-Null }
        Set-PrivateAcl -Path $logRoot
        $stdoutPath = Join-Path $logRoot 'stdout.log'
        $stderrPath = Join-Path $logRoot 'stderr.log'
        foreach ($logPath in @($stdoutPath, $stderrPath)) {
            if (-not (Test-Path -LiteralPath $logPath)) { [IO.File]::WriteAllText($logPath, '', (New-Object Text.UTF8Encoding($false))) }
            Set-PrivateAcl -Path $logPath
        }

        $databaseUrl = 'postgresql+psycopg://' + $envValues.POSTGRES_USER + ':' + $envValues.POSTGRES_PASSWORD + '@127.0.0.1:15432/' + $envValues.POSTGRES_DB
        $adminEnvironment = @{
            DATABASE_URL = $databaseUrl
            STORAGE_MODE = 'local'
            LOCAL_STORAGE_DIR = (Join-Path $script:OpsRoot '.local-data\photos')
            ADMIN_ENABLED = 'true'
            ADMIN_PASSWORD = $plainAdminPassword
            ADMIN_ORIGIN = 'http://127.0.0.1:8001'
            PUBLIC_ORIGIN = 'http://127.0.0.1:18080'
            AWS_EC2_METADATA_DISABLED = 'true'
        }
        $awsVariables = @('AWS_ACCESS_KEY_ID', 'AWS_SECRET_ACCESS_KEY', 'AWS_SESSION_TOKEN', 'AWS_SECURITY_TOKEN', 'AWS_PROFILE', 'AWS_DEFAULT_PROFILE', 'AWS_CONFIG_FILE', 'AWS_SHARED_CREDENTIALS_FILE', 'AWS_ROLE_ARN', 'AWS_WEB_IDENTITY_TOKEN_FILE', 'AWS_CONTAINER_CREDENTIALS_RELATIVE_URI', 'AWS_CONTAINER_CREDENTIALS_FULL_URI')
        $adminSavedEnvironment = Set-ProcessEnvironment -Values $adminEnvironment -RemoveNames $awsVariables
        try {
            $process = Start-Process -FilePath $python -ArgumentList '-m app.admin_server' -WorkingDirectory $script:OpsRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath
        }
        finally {
            Restore-ProcessEnvironment -Saved $adminSavedEnvironment
        }
        $adminStartedHere = $true
        $adminCim = $null
        for ($attempt = 0; $attempt -lt 20 -and -not $adminCim; $attempt++) {
            $adminCim = Get-CimInstance Win32_Process -Filter "ProcessId = $($process.Id)" -ErrorAction SilentlyContinue
            if (-not $adminCim) { Start-Sleep -Milliseconds 100 }
        }
        if (-not $adminCim) { throw 'Could not safely record the owned admin process identity.' }
        $record = @{
            ProcessId = $process.Id
            CreationDate = [string]$adminCim.CreationDate
            RepositoryRoot = $script:OpsRoot
            PythonPath = $python
            CommandMarker = 'app.admin_server'
        } | ConvertTo-Json -Compress
        Write-PrivateText -Path $script:OpsAdminPidPath -Text ($record + "`n")

        $authBytes = [Text.Encoding]::UTF8.GetBytes('admin:' + $plainAdminPassword)
        $authHeader = [Convert]::ToBase64String($authBytes)
        $adminHeaders = @{Authorization = "Basic $authHeader"}
        if (-not (Wait-LocalHttp -Url 'http://127.0.0.1:8001/admin' -Headers $adminHeaders -Attempts 15)) {
            Stop-ProjectAdminProcess | Out-Null
            $adminStartedHere = $false
            throw 'The local admin listener did not pass authenticated readiness; its owned process was stopped.'
        }
    }
    elseif (-not (Wait-AdminChallenge -Attempts 6)) {
        throw 'A recorded local admin process did not present its required authentication challenge; it was left untouched.'
    }

    Restore-ProcessEnvironment -Saved $savedEnvironment
    $savedEnvironment = $null
    Write-Output 'PASS: local app and loopback-only admin are ready.'
    Write-Output 'Website: http://127.0.0.1:18080/'
    Write-Output 'Admin:   http://127.0.0.1:8001/admin'
    Write-Output 'Database and photo volumes are retained when stop-local.ps1 is used.'
}
catch {
    if ($passwordPointer -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPointer)
    }
    if ($savedEnvironment) { Restore-ProcessEnvironment -Saved $savedEnvironment }
    if ($plainAdminPassword) { $plainAdminPassword = $null }
    Write-Output ('FAILED: ' + $_.Exception.Message)
    exit 1
}
finally {
    if ($plainAdminPassword) { $plainAdminPassword = $null }
}
