<#
.SYNOPSIS
    Authenticate LinkedIn inside the Docker Compose volume via the built-in noVNC login viewer.
#>

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$composeFile = Join-Path $PSScriptRoot "docker-compose.yml"

$runningIds = @(docker compose -f $composeFile ps -q linkedin-mcp 2>$null)
if ($runningIds.Count -gt 0 -and $runningIds[0]) {
    Write-Host "Stopping running linkedin-mcp container to avoid profile lock conflicts..." -ForegroundColor Cyan
    docker compose -f $composeFile stop linkedin-mcp | Out-Null
}

Write-Host "`nStarting interactive noVNC login container..." -ForegroundColor Cyan
Write-Host "Open the http://127.0.0.1:6080/... URL printed below in your browser and sign in to LinkedIn." -ForegroundColor Yellow
Write-Host "Once login completes, this window will close automatically and restart linkedin-mcp.`n" -ForegroundColor Gray

try {
    docker compose -f $composeFile --profile login run --rm --service-ports linkedin-login
}
finally {
    Write-Host "`nChecking saved container session status..." -ForegroundColor Cyan
    $prevPref = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    docker compose -f $composeFile run --rm --no-deps linkedin-mcp --status
    $ErrorActionPreference = $prevPref

    Write-Host "`nStarting linkedin-mcp Streamable HTTP service..." -ForegroundColor Cyan
    docker compose -f $composeFile up -d linkedin-mcp
    docker compose -f $composeFile ps
}
