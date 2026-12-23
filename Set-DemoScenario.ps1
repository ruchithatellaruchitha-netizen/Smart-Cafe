param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('live', 'seating-open', 'mixed', 'stale', 'closed', 'empty')]
    [string]$Scenario
)

$ErrorActionPreference = 'Stop'
podman exec smart-cafe-api python -m app.seed_demo $Scenario
if ($LASTEXITCODE -ne 0) { throw 'Could not seed the demo scenario.' }
Write-Host "Refresh http://localhost:8090 to view the $Scenario scenario."
