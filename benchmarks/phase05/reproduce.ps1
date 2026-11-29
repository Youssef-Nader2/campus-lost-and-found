param(
    [string]$Revision = '2d4ae7f5c0de62ce15d6f5250c0a4d8d29626aa7',
    [string]$TagPrefix = ('campus-phase05-replay-' + [guid]::NewGuid().ToString('N').Substring(0, 12))
)
$ErrorActionPreference = 'Stop'
$taskRepo = (git rev-parse --show-toplevel).Trim()
if ($LASTEXITCODE -ne 0) { throw 'Run from the repository' }
$taskBase = Join-Path $taskRepo '.venv'
if (-not (Test-Path -LiteralPath $taskBase)) { New-Item -ItemType Directory -Path $taskBase | Out-Null }
$taskContext = Join-Path $taskBase ('phase05-context-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $taskContext | Out-Null
$taskArchive = Join-Path $taskBase ('phase05-source-' + [guid]::NewGuid().ToString('N') + '.tar')
git archive --format=tar -o $taskArchive $Revision -- app migrations alembic.ini requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Source archive failed' }
tar -xf $taskArchive -C $taskContext
if ($LASTEXITCODE -ne 0) { throw 'Archive extraction failed' }
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Dockerfile') -Destination (Join-Path $taskContext 'Dockerfile')
Copy-Item -LiteralPath (Join-Path $PSScriptRoot '.dockerignore') -Destination (Join-Path $taskContext '.dockerignore')
Write-Output "Review isolated context: $taskContext"
$taskStandard = 'python@sha256:91487c05f87617b9d1165274c07a9b0040dfef21a855b5b418a0ebc6aa26c5de'
$taskSlim = 'python@sha256:fd95fa221297a88e1cf49c55ec1828edd7c5a428187e67b5d1805692d11588db'
docker build --platform linux/amd64 --progress plain --build-arg "BASE_IMAGE=$taskStandard" --tag "${TagPrefix}:standard" $taskContext
if ($LASTEXITCODE -ne 0) { throw 'Standard image build failed' }
docker build --platform linux/amd64 --progress plain --build-arg "BASE_IMAGE=$taskSlim" --tag "${TagPrefix}:slim" $taskContext
if ($LASTEXITCODE -ne 0) { throw 'Slim image build failed' }
docker image inspect --format '{{.Id}} {{.Size}}' "${TagPrefix}:standard" "${TagPrefix}:slim"
Write-Output 'Context and archive are left under .venv for inspection and manual cleanup. This script does not modify production Docker files.'
