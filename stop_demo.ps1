<#
.SYNOPSIS
  Stops the demo stack: local (.venv) services started with start_demo.ps1 -Local (by their recorded process ids) and
  all seven Docker compose projects ("docker compose stop": containers and data volumes are kept; never "down -v").
.PARAMETER LocalOnly
  Only stop the local .venv processes and leave the containers running.
.PARAMETER Docker
  Kept for compatibility (Docker is now stopped by default).
#>
param([switch]$LocalOnly, [switch]$Docker)

$root = $PSScriptRoot
$logs = Join-Path $root ".demo_logs"
foreach ($pidFile in Get-ChildItem -Path $logs -Filter *.pid -ErrorAction SilentlyContinue) {
    $id = [int](Get-Content $pidFile.FullName)
    $p = Get-Process -Id $id -ErrorAction SilentlyContinue
    if ($p) { Stop-Process -Id $id -Confirm:$false; Write-Host "stopped $($pidFile.BaseName) (pid $id)" }
    Remove-Item $pidFile.FullName
}
if (-not $LocalOnly) {
    foreach ($dir in "SupportFlo_Orchestrator", "M365PurviewSimulator", "Intune_Simulator", "AD_Simulator", "Workday", "MicrosoftEntraID", "Payrole", "CyberArk_Simulator") {
        Push-Location (Join-Path $root $dir)
        cmd /c "docker compose stop >nul 2>&1"
        Write-Host "stopped docker: $dir"
        Pop-Location
    }
}
