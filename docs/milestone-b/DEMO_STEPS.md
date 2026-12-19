# Milestone B demo
From the repository root in Windows PowerShell 5.1, with Docker Desktop running, the standard team demo is:

```powershell
.\scripts\start-local.ps1
Invoke-RestMethod http://127.0.0.1:18080/health
docker ps -a --filter "label=com.docker.compose.project=campus-lf-local"
```

Open http://127.0.0.1:18080/. Select the report creation link, publish a synthetic Lost report with a unique title, category Keys, demo location and date. Optionally attach a generated PNG. Return to the board, enter the title and category, open the matching result and reload its detail. The report and photo should remain visible. The standard script may prompt locally for admin setup. AWS credentials are unnecessary.

```powershell
.\scripts\stop-local.ps1
```

For a clean reproduction with disposable data, open a fresh PowerShell 5.1 window from a clean checkout and use an unused project name and free port 18413:

```powershell
$project = 'campus-mb-' + [guid]::NewGuid().ToString('N')
$env:POSTGRES_DB = 'campus'
$env:POSTGRES_USER = 'campus'
$env:POSTGRES_PASSWORD = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$env:APP_IMAGE_TAG = $project
$env:APP_PORT = '18413'
$env:PUBLIC_ORIGIN = 'http://127.0.0.1:18413'
$env:STORAGE_MODE = 'local'
$compose = @('--env-file','NUL','-p',$project,'-f','compose.yaml','-f','compose.local.yaml')
docker compose @compose up -d --build --wait --wait-timeout 120
docker compose @compose ps -a
Invoke-RestMethod http://127.0.0.1:18413/health
```

Open http://127.0.0.1:18413/ and use the same browser steps. For the automated browser evidence, use Edge and a Python environment with Pillow and Playwright. Run `python evidence/milestone-b/browser_workflow.py` in a separate disposable checkout since it rewrites the browser evidence files.

```powershell
docker compose @compose down --volumes
docker image rm "campus-lost-and-found-api:$env:APP_IMAGE_TAG"
```

The volume removal command applies only to the unique disposable project above. Close the PowerShell window to discard its temporary environment. See [recorded status and SQL](../../evidence/milestone-b/local-checkpoint.txt), [screenshots and workflow results](../../evidence/milestone-b/), and the [checkpoint PDF](MILESTONE_B_TECHNICAL_CHECKPOINT_FINAL.pdf).
