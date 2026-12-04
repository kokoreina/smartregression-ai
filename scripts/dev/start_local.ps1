<#
.SYNOPSIS
  Khoi chay SmartRegression AI local bang 1 lenh duy nhat (tu dong chuan bi DB & chay migration khi pull code moi).

.DESCRIPTION
  - Kiem tra moi truong (.venv, frontend/node_modules, Docker Desktop).
  - Tu dong goi scripts/auth/ensure_local_db.py:
      * Clone lan dau: tao DB PostgreSQL local, chay Alembic upgrade head & cap day du quyen runtime.
      * Sau khi git pull co migration moi: tu dong backup DB, upgrade head & cap nhat quyen runtime.
      * Neu DB da o phien ban moi nhat: bo qua trong < 1 giay.
  - Khoi chay Backend (uvicorn, che do product, role DB least-privilege) va Frontend (Vite).
  - Nhan Ctrl+C de dung sach ca backend va frontend.

.EXAMPLE
  .\scripts\dev\start_local.ps1
  .\scripts\dev\start_local.ps1 -MigrateOnly
  .\scripts\dev\start_local.ps1 -WithWorker
#>
[CmdletBinding()]
param(
    [switch]$MigrateOnly,
    [switch]$WithWorker,
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 5173
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$PythonExe = Join-Path $RepoRoot '.venv\Scripts\python.exe'
$NodeModules = Join-Path $RepoRoot 'frontend\node_modules'

if (-not (Test-Path -LiteralPath $PythonExe)) {
    Write-Error "Chua thay .venv tai '$PythonExe'. Hay chay: uv sync --locked"
    exit 1
}

if (-not $MigrateOnly -and -not (Test-Path -LiteralPath $NodeModules)) {
    Write-Error "Chua thay frontend/node_modules. Hay chay: npm --prefix frontend ci"
    exit 1
}

$null = docker info --format "{{.ServerVersion}}" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Error "Docker Desktop chua chay. Hay mo Docker Desktop (Linux containers) roi chay lai."
    exit 1
}

Push-Location -LiteralPath $RepoRoot
try {
    $env:PYTHONPATH = Join-Path $RepoRoot 'backend\src'
    Write-Host "[1/3] Kiem tra & dong bo DB local + migration..." -ForegroundColor Cyan
    & $PythonExe (Join-Path $RepoRoot 'scripts\auth\ensure_local_db.py')
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }

    if ($MigrateOnly) {
        Write-Host "Hoan tat kiem tra/migration DB local." -ForegroundColor Green
        exit 0
    }

    $WebEnvFile = Join-Path $RepoRoot 'var\auth\web.env'
    $BackendEnvFile = Join-Path $RepoRoot 'backend\.env'
    $env:SMARTREGRESSION_WEB_ENV_FILE = $WebEnvFile
    $env:SMARTREGRESSION_WEB_MODE = 'product'
    if ((Test-Path -LiteralPath $BackendEnvFile) -and (-not $env:SMARTREGRESSION_GEMINI_ENV_FILE)) {
        $env:SMARTREGRESSION_GEMINI_ENV_FILE = $BackendEnvFile
    }

    $children = @()
    try {
        Write-Host "[2/3] Khoi chay Backend API tai http://127.0.0.1:$BackendPort ..." -ForegroundColor Cyan
        $backendProc = Start-Process -FilePath $PythonExe `
            -ArgumentList @('-m', 'uvicorn', 'smartregression.api.main:app', '--host', '127.0.0.1', '--port', "$BackendPort", '--no-access-log', '--no-proxy-headers') `
            -WorkingDirectory $RepoRoot `
            -NoNewWindow -PassThru
        $children += $backendProc

        if ($WithWorker) {
            Write-Host "[+] Khoi chay Repository Sync Worker..." -ForegroundColor Cyan
            $workerProc = Start-Process -FilePath $PythonExe `
                -ArgumentList @('-m', 'smartregression.workers.repository_sync') `
                -WorkingDirectory $RepoRoot `
                -NoNewWindow -PassThru
            $children += $workerProc
        }

        Write-Host "[3/3] Khoi chay Frontend tai http://127.0.0.1:$FrontendPort (nhan Ctrl+C de dung tat ca)..." -ForegroundColor Green
        & npm.cmd --prefix frontend run dev -- --port $FrontendPort --strictPort
    }
    finally {
        foreach ($proc in $children) {
            if ($proc -and -not $proc.HasExited) {
                Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
            }
        }
        Write-Host "`nDa dung cac tien trinh SmartRegression local." -ForegroundColor Yellow
    }
}
finally {
    Pop-Location
}
