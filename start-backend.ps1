# Starts the MedCheck backend and, if you want, turns on the AI explanations.
# Run from the repo root:
#   powershell -ExecutionPolicy Bypass -File .\start-backend.ps1
#
# Your API key is typed into a hidden prompt and kept only for this window.
# It is never written to a file, so it cannot end up on GitHub.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "backend")
. .\.venv\Scripts\Activate.ps1

if (Test-Path ".\.env") {
    Write-Host "Found backend\.env, using the settings saved there (AI explanations follow LLM_PROVIDER)."
    uvicorn app.main:app --reload
    exit
}

$answer = Read-Host "Turn on AI explanations with Gemini? (y/n)"
if ($answer -eq "y") {
    $key = Read-Host "Paste your Gemini API key (it will not be shown)" -AsSecureString
    $env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new("", $key).Password
    $env:LLM_PROVIDER = "gemini"
    $model = Read-Host "Model name (press Enter for gemini-3.5-flash-lite)"
    if (-not $model) { $model = "gemini-3.5-flash-lite" }
    $env:LLM_MODEL = $model
    Write-Host "AI explanations on, using $model"
} else {
    Write-Host "AI explanations off: the built-in explanations will be used."
}

Write-Host "Starting the backend on http://127.0.0.1:8000 (press Ctrl+C to stop)"
uvicorn app.main:app --reload
