<#
.SYNOPSIS
  One-time copy of the data the four formerly-local services kept in their folders into their Docker volumes.

  M365 + Purview  M365PurviewSimulator\data\m365_purview_sim.db (+ -wal)   -> m365-sim:/data
  Intune          Intune_Simulator\intune_directory.json                  -> intune-sim:/data
  AD              AD_Simulator\ad_directory.json (+ _offboarding_state)    -> ad-sim:/data
  Orchestrator    SupportFlo_Orchestrator\data\orchestrator.db (+ -wal)    -> supportflo-orchestrator:/data

  Runs per service only once: a marker /data/.imported is written in the volume. The local files are only read, never
  changed. Each service's container is stopped while its files are copied (SQLite must not be open), then started again.
  Stop the local (.venv) processes first (stop_demo.ps1), so the SQLite files are complete.
#>
param()
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent

$jobs = @(
    @{ Dir = "M365PurviewSimulator";    Svc = "m365-sim";                Files = @("data\m365_purview_sim.db", "data\m365_purview_sim.db-wal") },
    @{ Dir = "Intune_Simulator";        Svc = "intune-sim";              Files = @("intune_directory.json") },
    @{ Dir = "AD_Simulator";            Svc = "ad-sim";                  Files = @("ad_directory.json", "ad_directory_offboarding_state.json") },
    @{ Dir = "SupportFlo_Orchestrator"; Svc = "supportflo-orchestrator"; Files = @("data\orchestrator.db", "data\orchestrator.db-wal") }
)

function Invoke-Docker([string]$cmdline) {
    # through cmd so Windows PowerShell 5.1 does not turn docker's stderr progress into errors
    cmd /c "$cmdline >nul 2>&1"
    return $LASTEXITCODE
}

foreach ($j in $jobs) {
    Push-Location (Join-Path $root $j.Dir)
    try {
        if ((Invoke-Docker "docker compose run --rm --no-deps -u root $($j.Svc) sh -c `"test -f /data/.imported`"") -eq 0) {
            Write-Host "   $($j.Svc): already imported"; continue
        }
        $present = @($j.Files | Where-Object { Test-Path (Join-Path (Get-Location) $_) })
        $mounts = ($present | ForEach-Object {
            $full = (Resolve-Path $_).Path
            "-v `"${full}:/import/$(Split-Path $_ -Leaf):ro`""
        }) -join " "
        Invoke-Docker "docker compose stop $($j.Svc)" | Out-Null
        $copy = if ($present.Count) { "cp /import/* /data/ && rm -f /data/*-shm && " } else { "" }
        $rc = Invoke-Docker "docker compose run --rm --no-deps -u root $mounts $($j.Svc) sh -c `"${copy}chown -R appuser:appuser /data && touch /data/.imported`""
        if ($rc -ne 0) { throw "import failed for $($j.Svc)" }
        Invoke-Docker "docker compose start $($j.Svc)" | Out-Null
        Write-Host "   $($j.Svc): imported $($present.Count) file(s): $($present -join ', ')"
    } finally { Pop-Location }
}
