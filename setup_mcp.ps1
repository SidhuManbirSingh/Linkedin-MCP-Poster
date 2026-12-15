<#
.SYNOPSIS
    Idempotent Windows setup script for stickerdaniel/linkedin-mcp-server (mcp-server-linkedin).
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

$uvCmd = Get-Command uv -ErrorAction SilentlyContinue
if (-not $uvCmd) {
    Write-Host "uv not found in PATH. Installing astral-sh.uv via winget..." -ForegroundColor Cyan
    winget install --id=astral-sh.uv -e --accept-source-agreements --accept-package-agreements
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "winget install returned exit code $LASTEXITCODE. Falling back to pip..."
        python -m pip install --upgrade uv
    }
    Refresh-SessionPath
}

Write-Host "uv version: $(uv --version)" -ForegroundColor Green
Write-Host "uvx version: $(uvx --version)" -ForegroundColor Green

$env:UV_HTTP_TIMEOUT = "300"

Write-Host "`nConfiguring MCP JSON files and profile directory..." -ForegroundColor Cyan
python "$PSScriptRoot\configure_mcp_json.py"

Write-Host "`nPre-caching mcp-server-linkedin@latest and Patchright Chromium..." -ForegroundColor Cyan
uvx mcp-server-linkedin@latest --help | Out-Null
uvx --from mcp-server-linkedin@latest patchright install chromium

Write-Host "`nVerifying MCP stdio connection..." -ForegroundColor Cyan
python "$PSScriptRoot\verify_mcp.py"
