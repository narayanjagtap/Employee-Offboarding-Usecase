<#
  SupportFlo demo-data preparation - outside the Control Centre (monitoring only) and outside the offboarding
  execution (AutomationEdge only). Runs app.demo_data inside the orchestrator container (or the local .venv with -Local).

  .\scripts\demo_data.ps1 reset                 reset all simulators, close demo tickets, clear the monitor
  .\scripts\demo_data.ps1 reset --notice-running
  .\scripts\demo_data.ps1 sn-setup              ServiceNow users (incl. HITL approvers), catalogue item, assets
  .\scripts\demo_data.ps1 status
  Test-only stand-ins (see app\demo_data.py): kt, hitl, devices, payroll-approve, payroll-complete, intune, cyberark-unknown
#>
param([switch]$Local, [Parameter(ValueFromRemainingArguments = $true)][string[]]$CliArgs)
$ErrorActionPreference = "Stop"
$orch = Join-Path (Split-Path -Parent $PSScriptRoot) "SupportFlo_Orchestrator"
if ($Local) {
    Push-Location $orch
    try { & (Join-Path $orch ".venv\Scripts\python.exe") -m app.demo_data @CliArgs } finally { Pop-Location }
} else {
    docker exec supportflo-orchestrator python -m app.demo_data @CliArgs
}
exit $LASTEXITCODE
