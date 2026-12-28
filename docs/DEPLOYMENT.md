# VisionGuard AI — native Windows local deployment

## Supported scope

Local single-user prototype on a trusted Windows machine, not a public service
or certified occupational safety system. Human review is required. No login,
role-based authorization, or TLS. Do not use a reverse proxy, LAN binding,
tunnel, or public hosting. Keep one backend worker.

## Prerequisites

- Windows 11, Python 3.12.10, Node.js/npm compatible with frontend/package.json,
  Git, installed NVIDIA driver compatible with CUDA 13.0.
- Verified baseline: RTX 5050 laptop GPU, PyTorch 2.12.0+cu130 and matching
  torchvision 0.27.0+cu130. Preserve the validated environment for this demo.
- Obtain selected weights legitimately; verify SHA256 against the documented
  baseline. Do not redistribute weights, datasets, private media or database.
- Read SECURITY.md and THIRD_PARTY_LICENSES.md before sharing.

For a fresh installation, create a new venv (do not overwrite an existing one):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
# Review the pinned lock files, package sources and current security advisories.
# Obtain the matching CUDA wheels from the official PyTorch package index.
python -m pip install --index-url https://download.pytorch.org/whl/cu130 "torch==2.12.0+cu130" "torchvision==0.27.0+cu130"
python -m pip install -r requirements-ai-lock.txt
python -m pip install -r requirements-backend.txt
python -m pip check
python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
cd frontend
npm ci
cd ..
```

These are baseline reproduction instructions, not security clearance or a
certified fresh-install result. Review and reconcile any pinned installer
versions, and use official compatible wheels only. The known dependency
advisories must be resolved/retested before broader release. Never upgrade the
validated GPU environment blindly. If a lock or package index differs, stop
and resolve the discrepancy.

## Build and run

### First run with an isolated demo database

The following commands target the validated checkout. Adjust the root for a new clone. Use a **new** filename in the data directory. The migration uses the project Python interpreter and a temporary process-level URL. The command restores its previous value even on failure.

```powershell
Set-Location -LiteralPath 'C:\my proj\VisionGuard-AI' -ErrorAction Stop
& {
    $ErrorActionPreference = 'Stop'
    $python = '.\.venv\Scripts\python.exe'
    $demo = '.\data\new_local.db'
    if (Test-Path -LiteralPath $demo) { throw 'Choose a fresh file or use the reopen command.' }
    .\scripts\build_visionguard.ps1
    New-Item -ItemType Directory -Path '.\data' -Force | Out-Null
    $old = $env:VISIONGUARD_DATABASE_URL
    try {
        $path = [IO.Path]::GetFullPath((Join-Path $PWD.Path $demo)).Replace('\','/')
        $env:VISIONGUARD_DATABASE_URL = "sqlite:///$path"
        & $python -m alembic upgrade head
        if ($LASTEXITCODE -ne 0) { throw 'Migration failed. Do not start the server.' }
    } finally {
        $env:VISIONGUARD_DATABASE_URL = $old
    }
    .\scripts\start_visionguard.ps1 -DatabasePath $demo
}
```

### Reopen the demo

With an existing build and migrated demonstration file, run only the launcher from the repository root. Always pass the demo path. Omitting it selects the original database by default.

```powershell
.\scripts\start_visionguard.ps1 -DatabasePath '.\data\new_local.db'
```

The [launcher](../scripts/start_visionguard.ps1) verifies the selected SHA-256, SQLite quick check and Alembic revision `2f81eba0a14f`. It sets `VISIONGUARD_SERVE_FRONTEND=true` for one Uvicorn worker and restores its environment on exit. The validated build uses relative API paths. Vite is only needed for frontend development.

### Acceptance and shutdown

1. Open [the dashboard](http://127.0.0.1:8000) on the host and refresh [Monitoring History](http://127.0.0.1:8000/history). Both should load. Inspect [OpenAPI](http://127.0.0.1:8000/docs) locally if needed.
2. In a second PowerShell window, run the read-only checks below. Expect `ok`, a VisionGuard service name and an idle state before starting a session.

```powershell
$api = 'http://127.0.0.1:8000/api/v1'
Invoke-RestMethod "$api/health"
Invoke-RestMethod "$api/live/status" | Select-Object status, persistence_state
```

3. For an optional smoke test, use authorized demo media only. Check that the selected source appears, frames advance and the annotated stream updates. A session can complete with zero incidents.
4. Stop monitoring explicitly. Check the final status and `persistence_state` using the previous command. Confirm `persisted` and the saved row in History before pressing Ctrl+C in the server terminal. Closing the browser alone does not stop capture.
5. If persistence failed, record the sanitized error and keep the database and sidecars intact. Do not retry against the original database.

## Troubleshooting

- Port 8000 in use: stop only the known VisionGuard server from its own terminal.
- Missing frontend build: run build_visionguard.ps1; inspect lint/build output.
- Database revision mismatch: select the correct database; back up any
  existing data and migrate an approved database explicitly.
- GPU/camera unavailable: check driver, CUDA and camera permissions. Do not
  disable Windows security controls or change model weights blindly.
- Browser refresh: exact UI routes are served by FastAPI; missing API and asset
  paths return errors instead of the dashboard.
