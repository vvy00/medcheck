# Starts the MedCheck website. Run from the repo root in a second window:
#   powershell -ExecutionPolicy Bypass -File .\start-frontend.ps1
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "frontend")
Write-Host "Starting the website on http://localhost:3000 (press Ctrl+C to stop)"
npm run dev
