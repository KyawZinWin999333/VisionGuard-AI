# Rebuild with existing pinned Node dependencies; no npm install.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$OldApi = $env:VITE_API_BASE_URL
Push-Location (Join-Path $Root "frontend")
try {
    if (-not (Test-Path ".\node_modules")) { throw "Install frontend dependencies with npm ci first." }
    $env:VITE_API_BASE_URL = "/api/v1"
    npm.cmd run lint
    if ($LASTEXITCODE -ne 0) { throw "Lint failed." }
    npm.cmd run build
    if ($LASTEXITCODE -ne 0) { throw "Build failed." }
} finally {
    $env:VITE_API_BASE_URL = $OldApi
    Pop-Location
}
