[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$OutputPath
)

$ErrorActionPreference = 'Stop'
$secureFingerprint = $null
$fingerprintBstr = [IntPtr]::Zero
$fingerprint = $null
$temporaryPath = $null
$createdOutput = $false

try {
    $privateDirectory = [IO.Path]::GetFullPath((Join-Path $env:USERPROFILE '.ssh\campus-lab'))
    $targetPath = [IO.Path]::GetFullPath($OutputPath)
    $targetDirectory = [IO.Path]::GetDirectoryName($targetPath)
    $fileName = [IO.Path]::GetFileName($targetPath)
    if ($targetDirectory.TrimEnd('\') -ine $privateDirectory.TrimEnd('\')) { throw 'Invalid destination' }
    if ($fileName -cnotmatch '^phase03-guest-fingerprint-[0-9a-f]{12}\.json$') { throw 'Invalid destination' }
    if (-not (Test-Path -LiteralPath $privateDirectory -PathType Container)) { throw 'Private directory unavailable' }
    if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'direct_console_runner.py') -PathType Leaf)) { throw 'Runner unavailable' }
    if (Test-Path -LiteralPath $targetPath) { throw 'Destination already exists' }

    $secureFingerprint = Read-Host -Prompt 'Paste only the SHA256 fingerprint token (input is masked)' -AsSecureString
    $fingerprintBstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureFingerprint)
    $fingerprint = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($fingerprintBstr)
    $fingerprint = [regex]::Replace($fingerprint, '\s', '')
    if (-not [regex]::IsMatch($fingerprint, '\ASHA256:[A-Za-z0-9+/]{43}=?\z')) { throw 'Invalid fingerprint' }

    $document = [ordered]@{
        fingerprint = $fingerprint
        browser_session_closed = $true
    }
    $json = ConvertTo-Json -InputObject $document -Compress
    $temporaryPath = $targetPath + '.' + [guid]::NewGuid().ToString('N') + '.tmp'
    $utf8WithoutBom = New-Object System.Text.UTF8Encoding -ArgumentList $false
    [IO.File]::WriteAllText($temporaryPath, $json, $utf8WithoutBom)

    $runnerPath = Join-Path $PSScriptRoot 'direct_console_runner.py'
    $validation = & py -3 -B $runnerPath --validate-fingerprint-evidence $temporaryPath 2>$null
    if ($LASTEXITCODE -ne 0 -or (@($validation) -join '').Trim() -cne 'PASS') { throw 'Evidence validation failed' }

    [IO.File]::Move($temporaryPath, $targetPath)
    $temporaryPath = $null
    $createdOutput = $true

    $validation = & py -3 -B $runnerPath --validate-fingerprint-evidence $targetPath 2>$null
    if ($LASTEXITCODE -ne 0 -or (@($validation) -join '').Trim() -cne 'PASS') { throw 'Evidence validation failed' }

    Write-Output 'PASS'
    exit 0
}
catch {
    if ($temporaryPath -and (Test-Path -LiteralPath $temporaryPath)) {
        Remove-Item -LiteralPath $temporaryPath -Force -ErrorAction SilentlyContinue
    }
    if ($createdOutput -and (Test-Path -LiteralPath $targetPath)) {
        Remove-Item -LiteralPath $targetPath -Force -ErrorAction SilentlyContinue
    }
    Write-Output 'FAIL'
    exit 1
}
finally {
    if ($fingerprintBstr -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($fingerprintBstr)
    }
    if ($secureFingerprint) { $secureFingerprint.Dispose() }
    $fingerprint = $null
    $json = $null
    $document = $null
}
