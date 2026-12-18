$ErrorActionPreference = 'Stop'
foreach ($name in @('smart-cafe-web', 'smart-cafe-api', 'smart-cafe-db')) {
    $existing = @(podman ps -a --format '{{.Names}}')
    if ($LASTEXITCODE -ne 0) { throw 'Podman is unavailable.' }
    if ($existing -contains $name) {
        podman rm -f $name | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Could not remove $name." }
    }
}
Write-Host 'Smart Cafe containers stopped. MySQL data volume was kept.'
