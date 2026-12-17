<#
.SYNOPSIS
  Starts the whole SupportFlo offboarding demo stack and checks that every system is healthy.

  Docker (default, all 7 compose projects on the shared network "supportflo-demo"):
            Workday (8040 API, 3040 UI), Entra ID (8030), Payroll (8060), M365 + Purview (8020), Intune (5001),
            Active Directory (5000), CyberArk PAM (8070), SupportFlo Orchestrator + Control Centre (8000, mail catcher 2525)
  -Local:   fallback; M365, Intune, AD and the Orchestrator run in their own .venv instead of Docker
  External: the real ServiceNow instance and AutomationEdge (checked by the Control Centre, not started here)

.PARAMETER Open
  Open the Control Centre in the default browser when everything is up.
.PARAMETER Build
  Rebuild the Docker images (needed after any code change in a simulator or the orchestrator).
.PARAMETER Local
  Fallback: run M365 + Purview, Intune, AD and the Orchestrator locally in .venv (Workday, Entra and Payroll stay in Docker).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\start_demo.ps1 -Open
#>
param([switch]$Open, [switch]$Build, [switch]$Local)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$logs = Join-Path $root ".demo_logs"
New-Item -ItemType Directory -Force $logs | Out-Null

function Test-Port([int]$port) {
    return [bool](Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
}

function Wait-Http([string]$url, [int]$seconds = 90) {
    $end = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $end) {
        try {
            $r = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 5
            if ($r.StatusCode -lt 400) { return $true }
        } catch { }
        Start-Sleep -Seconds 2
    }
    return $false
}

# ---------------------------------------------------------------- Docker
Write-Host "== Docker" -ForegroundColor Cyan
cmd /c "docker info >nul 2>&1"
if ($LASTEXITCODE -ne 0) {
    $dd = @("$env:LOCALAPPDATA\Programs\DockerDesktop\Docker Desktop.exe", "C:\Program Files\Docker\Docker\Docker Desktop.exe") |
        Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $dd) { throw "Docker is not running and Docker Desktop was not found. Start Docker, then re-run." }
    Write-Host "   starting Docker Desktop..."
    Start-Process $dd
    $end = (Get-Date).AddSeconds(180)
    do { Start-Sleep -Seconds 4; cmd /c "docker info >nul 2>&1" } while ($LASTEXITCODE -ne 0 -and (Get-Date) -lt $end)
    if ($LASTEXITCODE -ne 0) { throw "Docker did not become ready within 3 minutes." }
}
cmd /c "docker network inspect supportflo-demo >nul 2>&1"
if ($LASTEXITCODE -ne 0) { cmd /c "docker network create supportflo-demo >nul 2>&1"; Write-Host "   created network supportflo-demo" }
$dockerDirs = @("Workday", "MicrosoftEntraID", "Payrole", "CyberArk_Simulator")
$movable = @(
    @{ Dir = "M365PurviewSimulator"; Port = 8020 }, @{ Dir = "Intune_Simulator"; Port = 5001 },
    @{ Dir = "AD_Simulator"; Port = 5000 }, @{ Dir = "SupportFlo_Orchestrator"; Port = 8000 }
)
if (-not $Local) {
    foreach ($m in $movable) {
        $owner = Get-NetTCPConnection -LocalPort $m.Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($owner -and (Get-Process -Id $owner.OwningProcess -ErrorAction SilentlyContinue).ProcessName -like "python*") {
            throw "$($m.Dir) is running locally on port $($m.Port). Run .\stop_demo.ps1 first (or start with -Local)."
        }
    }
    $dockerDirs += $movable | ForEach-Object { $_.Dir }
} else {
    foreach ($m in $movable) {   # -Local: make sure the Docker copies of these four are not holding the ports
        Push-Location (Join-Path $root $m.Dir); cmd /c "docker compose stop >nul 2>&1"; Pop-Location
    }
}
foreach ($dir in $dockerDirs) {
    Write-Host "   docker compose up: $dir"
    Push-Location (Join-Path $root $dir)
    try {
        # native output goes through cmd so Windows PowerShell 5.1 does not turn docker's stderr progress into errors
        $log = Join-Path $logs "docker-$dir.log"
        $flags = if ($Build) { "-d --build" } else { "-d" }
        cmd /c "docker compose up $flags >> `"$log`" 2>&1"
        if ($LASTEXITCODE -ne 0) { throw "docker compose failed for $dir (see .demo_logs\docker-$dir.log)" }
    } finally { Pop-Location }
}

if (-not $Local) {
    Write-Host "== One-time import of local data into Docker volumes" -ForegroundColor Cyan
    & (Join-Path $root "scripts\docker_import_local_data.ps1")
}

# ---------------------------------------------------------------- local services (fallback: each in its own .venv)
if ($Local) { Write-Host "== Local services (-Local fallback)" -ForegroundColor Cyan }
$localSvcs = @(
    @{ Name = "M365 + Purview"; Dir = "M365PurviewSimulator"; Port = 8020; Args = @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8020") },
    @{ Name = "Intune"; Dir = "Intune_Simulator"; Port = 5001; Args = @("intune_rest_server.py") },
    @{ Name = "Active Directory"; Dir = "AD_Simulator"; Port = 5000; Args = @("ad_rest_server.py") },
    @{ Name = "Orchestrator"; Dir = "SupportFlo_Orchestrator"; Port = 8000; Args = @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000") }
)
# AutomationEdge is the only execution engine; the orchestrator started locally is monitoring-only (16 Dec)
if ($Local) { $env:ORCH_EXECUTION_ENGINE = "ae"; $env:ORCH_DEFAULT_EXECUTOR = "ae_staged" }
foreach ($svc in $(if ($Local) { $localSvcs } else { @() })) {
    if (Test-Port $svc.Port) { Write-Host "   $($svc.Name): already listening on $($svc.Port)"; continue }
    $dir = Join-Path $root $svc.Dir
    $py = Join-Path $dir ".venv\Scripts\python.exe"
    if (-not (Test-Path $py)) {
        Write-Host "   $($svc.Name): creating .venv (first run)..."
        & py -3.11 -m venv (Join-Path $dir ".venv")
        & $py -m pip install -q -r (Join-Path $dir "requirements.txt")
    }
    $safe = $svc.Dir
    $p = Start-Process -FilePath $py -ArgumentList $svc.Args -WorkingDirectory $dir -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $logs "$safe.out.log") -RedirectStandardError (Join-Path $logs "$safe.err.log")
    Set-Content -Path (Join-Path $logs "$safe.pid") -Value $p.Id
    Write-Host "   $($svc.Name): started (pid $($p.Id))"
}

# ---------------------------------------------------------------- health
Write-Host "== Health" -ForegroundColor Cyan
$checks = [ordered]@{
    "Workday API"            = "http://127.0.0.1:8040/health"
    "Workday console"        = "http://127.0.0.1:3040/"
    "Entra ID"               = "http://127.0.0.1:8030/health"
    "M365 + Purview"         = "http://127.0.0.1:8020/health"
    "Intune"                 = "http://127.0.0.1:5001/api/intune/health"
    "Active Directory"       = "http://127.0.0.1:5000/health"
    "Payroll"                = "http://127.0.0.1:8060/health"
    "CyberArk PAM"           = "http://127.0.0.1:8070/health"
    "Orchestrator"           = "http://127.0.0.1:8000/api/health"
}
$allOk = $true
foreach ($k in $checks.Keys) {
    $ok = Wait-Http $checks[$k]
    if (-not $ok) { $allOk = $false }
    Write-Host ("   {0,-18} {1}" -f $k, $(if ($ok) { "OK" } else { "NOT READY (see .demo_logs)" })) -ForegroundColor $(if ($ok) { "Green" } else { "Red" })
}

Write-Host ""
Write-Host "Control Centre   http://127.0.0.1:8000        (Systems page has every portal link + sign-in hint)" -ForegroundColor Yellow
Write-Host "Workday console  http://127.0.0.1:3040"
Write-Host "Entra ID portal  http://127.0.0.1:8030/ui"
Write-Host "M365 + Purview   http://127.0.0.1:8020/ui"
Write-Host "Intune portal    http://127.0.0.1:5001"
Write-Host "AD portal        http://127.0.0.1:5000/#offboarding"
Write-Host "Payroll portal   http://127.0.0.1:8060/ui/"
Write-Host "CyberArk portal  http://127.0.0.1:8070/ui"
Write-Host "Runbook          docs\DEMO_RUNBOOK.md"
if (-not $allOk) { Write-Host "Some systems are not ready. Check the logs in .demo_logs\." -ForegroundColor Red; exit 1 }
if ($Open) { Start-Process "http://127.0.0.1:8000" }
