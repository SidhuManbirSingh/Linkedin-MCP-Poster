<#
.SYNOPSIS
    Launch local Patchright Chromium to authenticate with LinkedIn for mcp-server-linkedin.
#>

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Refresh-SessionPath {
    $machinePath = [System.Environment]::GetEnvironmentVariable("Path", "Machine")
    $userPath = [System.Environment]::GetEnvironmentVariable("Path", "User")
    $extraPaths = @(
        "$env:USERPROFILE\.local\bin",
        "$env:LOCALAPPDATA\Microsoft\WinGet\Links"
    )

    $pythonCmd = Get-Command python -ErrorAction SilentlyContinue
    if ($pythonCmd) {
        $pythonDir = Split-Path -Parent $pythonCmd.Source
        $extraPaths += (Join-Path $pythonDir "Scripts")
    }

    $combined = @($extraPaths + ($machinePath -split ';') + ($userPath -split ';') + ($env:Path -split ';')) |
        Where-Object { $_ -and $_.Trim() -ne "" } |
        Select-Object -Unique

    $env:Path = ($combined -join ';')
}

Refresh-SessionPath
$env:UV_HTTP_TIMEOUT = "300"

if (-not (Get-Command uvx -ErrorAction SilentlyContinue)) {
    throw "uvx was not found on PATH. Run .\setup_mcp.ps1 first."
}

$profileDir = Join-Path $env:USERPROFILE ".linkedin-mcp\profile"
New-Item -ItemType Directory -Force -Path $profileDir | Out-Null

Write-Host "Launching local Chromium login window for mcp-server-linkedin..." -ForegroundColor Cyan
Write-Host "Sign in manually in the browser window that opens. Your session will be stored locally at:" -ForegroundColor Gray
Write-Host "  $profileDir`n" -ForegroundColor Yellow

uvx mcp-server-linkedin@latest --login

if (Test-Path $profileDir) {
    $items = Get-ChildItem -Force -Path $profileDir -ErrorAction SilentlyContinue
    Write-Host "`nProfile directory exists ($($items.Count) top-level item(s)): $profileDir" -ForegroundColor Green
} else {
    Write-Warning "Expected profile directory was not found at $profileDir"
}
