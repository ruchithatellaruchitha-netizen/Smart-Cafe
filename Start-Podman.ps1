param(
    [int]$Port = 8090,
    [string]$DbPassword = 'local-demo-password',
    [string]$RootPassword = 'local-demo-root-password',
    [string]$Volume = 'smart-cafe-mysql-trd'
)

$ErrorActionPreference = 'Stop'
$network = 'smart-cafe-local'
$db = 'smart-cafe-db'
$api = 'smart-cafe-api'
$web = 'smart-cafe-web'

function Assert-Podman {
    if ($LASTEXITCODE -ne 0) { throw 'Podman command failed. See output above.' }
}

podman info --format '{{.Host.OS}}' | Out-Null
Assert-Podman

$existing = @(podman ps -a --format '{{.Names}}')
Assert-Podman
if ($existing -contains $db -or $existing -contains $api -or $existing -contains $web) {
    throw 'Smart Cafe containers already exist. Run ./Stop-Podman.ps1 first.'
}

$networks = @(podman network ls --format '{{.Name}}')
Assert-Podman
if ($networks -notcontains $network) {
    podman network create $network | Out-Null
    Assert-Podman
}

$volumes = @(podman volume ls --format '{{.Name}}')
Assert-Podman
if ($volumes -notcontains $Volume) {
    podman volume create $Volume | Out-Null
    Assert-Podman
}

podman build -t localhost/smart-cafe-backend:dev -f backend/Containerfile backend
Assert-Podman
podman build -t localhost/smart-cafe-frontend:dev -f frontend/Containerfile frontend
Assert-Podman

podman run -d --name $db --network $network --network-alias db -v "${Volume}:/var/lib/mysql" `
    -e MYSQL_DATABASE=smart_cafeteria -e MYSQL_USER=cafeteria `
    -e "MYSQL_PASSWORD=$DbPassword" -e "MYSQL_ROOT_PASSWORD=$RootPassword" `
    docker.io/library/mysql:8.4 | Out-Null
Assert-Podman

$ready = $false
for ($i = 0; $i -lt 60; $i++) {
    podman exec -e "MYSQL_PWD=$RootPassword" $db mysqladmin ping --silent -h 127.0.0.1 -u root | Out-Null
    if ($LASTEXITCODE -eq 0) { $ready = $true; break }
    Start-Sleep -Seconds 2
}
if (-not $ready) { throw 'MySQL did not become ready. Run podman logs smart-cafe-db.' }

$databaseUrl = "mysql+pymysql://cafeteria:${DbPassword}@db:3306/smart_cafeteria"
podman run --rm --network $network -e "DATABASE_URL=$databaseUrl" `
    localhost/smart-cafe-backend:dev alembic upgrade head
Assert-Podman

podman run --rm --network $network -e "DATABASE_URL=$databaseUrl" `
    localhost/smart-cafe-backend:dev python -m app.seed_demo live
Assert-Podman

# Optional chatbot LLM settings come from continue-config.yaml (kept out of the image).
$llmConfigPath = Join-Path $PSScriptRoot 'continue-config.yaml'
$llmBase = ''
$llmKey = ''
$llmModel = ''
if (Test-Path $llmConfigPath) {
    $llmText = Get-Content $llmConfigPath -Raw
    if ($llmText -match '(?m)^\s*apiBase:\s*(\S+)\s*$') { $llmBase = $Matches[1] }
    if ($llmText -match '(?m)^\s*apiKey:\s*(\S+)\s*$') { $llmKey = $Matches[1] }
    if ($llmText -match '(?m)^\s*model:\s*(\S+)\s*$') { $llmModel = $Matches[1] }
}
$apiArgs = @(
    '-d', '--name', $api, '--network', $network, '--network-alias', 'backend',
    '-e', "DATABASE_URL=$databaseUrl", '-e', 'DEMO_MODE=1'
)
if ($llmBase -and $llmModel) {
    $apiArgs += @('-e', "CHATBOT_LLM_BASE_URL=$llmBase", '-e', "CHATBOT_LLM_MODEL=$llmModel")
    if ($llmKey) { $apiArgs += @('-e', "CHATBOT_LLM_API_KEY=$llmKey") }
}
$apiArgs += 'localhost/smart-cafe-backend:dev'
podman run @apiArgs | Out-Null
Assert-Podman
podman run -d --name $web --network $network -p "127.0.0.1:${Port}:8080" `
    localhost/smart-cafe-frontend:dev | Out-Null
Assert-Podman

Write-Host "Smart Cafe: http://localhost:$Port"
Write-Host 'Demo accounts: staff / staff-demo-pass and student / student-demo-pass'
Write-Host 'Stop with ./Stop-Podman.ps1'
