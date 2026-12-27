# Local, single-worker VisionGuard production launcher.
param([string]$DatabasePath = "", [int]$Port = 8000)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not $DatabasePath) { $DatabasePath = Join-Path $Root "data\visionguard.db" }
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw "Project virtual environment missing." }
if (-not (Test-Path -LiteralPath (Join-Path $Root "frontend\dist\index.html") -PathType Leaf)) { throw "Build the frontend first." }
if (-not (Test-Path -LiteralPath $DatabasePath -PathType Leaf)) { throw "Database missing. Create and migrate it explicitly before startup." }
$Model = Join-Path $Root "models\ppe_v2a_960_best.pt"
if (-not (Test-Path -LiteralPath $Model -PathType Leaf)) { throw "Obtain the approved model legitimately first." }
if ((Get-FileHash -LiteralPath $Model -Algorithm SHA256).Hash -ne "E539A255C6B900F397CA6D2322A05D31129758FD64D7D7F98ABEB9635898379D") { throw "Selected model checksum mismatch." }
if ($Port -ne 8000) { throw "Use the approved localhost port 8000." }
$Db = (Resolve-Path -LiteralPath $DatabasePath).Path
$OldDb = $env:VISIONGUARD_DATABASE_URL
$OldMode = $env:VISIONGUARD_SERVE_FRONTEND
$OldCors = $env:VISIONGUARD_CORS_ORIGINS
Push-Location $Root
try {
    $env:VISIONGUARD_DATABASE_URL = "sqlite:///" + ($Db -replace '\\','/')
    $env:VISIONGUARD_SERVE_FRONTEND = "true"
    $env:VISIONGUARD_CORS_ORIGINS = "http://127.0.0.1:8000,http://localhost:8000"
    & $Python -c "import sys,sqlite3,pathlib; p=pathlib.Path(sys.argv[1]).resolve(); c=sqlite3.connect(p.as_uri()+'?mode=ro', uri=True); assert c.execute('PRAGMA quick_check').fetchone()==('ok',); assert c.execute('SELECT version_num FROM alembic_version').fetchone()==('2f81eba0a14f',); c.close()" $Db
    if ($LASTEXITCODE -ne 0) { throw "Database integrity or migration check failed." }
    Write-Host "VisionGuard AI: http://127.0.0.1:8000" -ForegroundColor Cyan
    Write-Host "Stop monitoring in the UI, then press Ctrl+C to shut down."
    & $Python -m uvicorn backend.main:app --host 127.0.0.1 --port $Port --workers 1 --no-proxy-headers
    if ($LASTEXITCODE -ne 0) { throw "Server exited with code $LASTEXITCODE" }
} finally {
    $env:VISIONGUARD_DATABASE_URL = $OldDb
    $env:VISIONGUARD_SERVE_FRONTEND = $OldMode
    $env:VISIONGUARD_CORS_ORIGINS = $OldCors
    Pop-Location
}
