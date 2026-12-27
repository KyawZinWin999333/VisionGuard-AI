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

From repository root:

```powershell
.\scripts\build_visionguard.ps1
# For a NEW database only; choose a separate path, never replace existing data:
$env:VISIONGUARD_DATABASE_URL = "sqlite:///./data/new_local.db"
python -m alembic upgrade head
# Explicitly select the intended database:
.\scripts\start_visionguard.ps1 -DatabasePath ".\data\new_local.db"
```

For an existing approved database, skip creating a new one and pass its path
to the launcher. The launcher checks schema, model hash and database integrity.
Production mode is opt-in through VISIONGUARD_SERVE_FRONTEND=true. It serves the
compiled dashboard at http://127.0.0.1:8000 and OpenAPI at
http://127.0.0.1:8000/docs. Development mode remains unchanged (Vite 5173,
FastAPI 8000; leave VISIONGUARD_SERVE_FRONTEND unset/false).

Use only allowed JPEG/PNG uploads and authorized local camera/video sources.
Stop monitoring explicitly and verify persistence before Ctrl+C in the backend
terminal. The launcher restores its environment variables when it exits.
Do not terminate unrelated processes or delete databases during troubleshooting.

## Troubleshooting

- Port 8000 in use: stop only the known VisionGuard server from its own terminal.
- Missing frontend build: run build_visionguard.ps1; inspect lint/build output.
- Database revision mismatch: select the correct database; back up any
  existing data and migrate an approved database explicitly.
- GPU/camera unavailable: check driver, CUDA and camera permissions. Do not
  disable Windows security controls or change model weights blindly.
- Browser refresh: exact UI routes are served by FastAPI; missing API and asset
  paths return errors instead of the dashboard.
