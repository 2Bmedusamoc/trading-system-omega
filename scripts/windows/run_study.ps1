<#
Trading System Omega - one-click local study (Windows PowerShell).
SIMULATION ONLY - NO REAL FINANCIAL TRANSACTIONS.

What it does:
  1. installs uv (if missing) in your user profile,
  2. installs the project's locked dependencies in .venv (global Python untouched),
  3. downloads/refreshes daily history on THIS machine,
  4. trains strategies with walk-forward validation,
  5. writes exports\STUDY-....zip (derived results only, no raw prices).

Send the zip back in the Claude project chat so the bot can be improved.

Usage (from the project folder):
  powershell -ExecutionPolicy Bypass -File scripts\windows\run_study.ps1
  powershell -ExecutionPolicy Bypass -File scripts\windows\run_study.ps1 -Config studies\etf_core.toml -Holdout
#>
param(
    [string]$Config = "studies\etf_core.toml",
    [switch]$Holdout,
    [switch]$NoRefresh
)
$ErrorActionPreference = "Stop"
Set-Location (Resolve-Path "$PSScriptRoot\..\..")

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "Installing uv (https://docs.astral.sh/uv/)..."
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
}

Write-Host "Syncing dependencies (locked)..."
uv sync --all-extras --locked
if ($LASTEXITCODE -ne 0) {
    # "os error 17" (cross-drive move) happens when %LOCALAPPDATA% is redirected, e.g. when
    # launched from a sandboxed app: retry with uv cache/temp in the user folder.
    Write-Host "Retrying with uv cache/temp in $env:USERPROFILE ..."
    $env:UV_CACHE_DIR = "$env:USERPROFILE\.uv-cache"
    $env:TMP = "$env:USERPROFILE\.uv-tmp"; $env:TEMP = $env:TMP
    New-Item -ItemType Directory -Force -Path $env:UV_CACHE_DIR, $env:TMP | Out-Null
    uv sync --all-extras --locked
    if ($LASTEXITCODE -ne 0) { throw "uv sync failed" }
}

$cmd = @("run", "omega", "study", "--config", $Config)
if ($Holdout) { $cmd += "--holdout" }
if ($NoRefresh) { $cmd += "--no-refresh" }
uv @cmd
if ($LASTEXITCODE -ne 0) { throw "study failed" }

$zip = Get-ChildItem exports\*.zip | Sort-Object LastWriteTime -Descending | Select-Object -First 1
Write-Host ""
Write-Host "Done. File to send back:" $zip.FullName -ForegroundColor Green
explorer.exe /select,"$($zip.FullName)"
