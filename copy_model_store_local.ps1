$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$sourceStore = Join-Path $env:USERPROFILE ".ollama\models"
$targetStore = Join-Path $projectRoot "ollama_models"

if (-not (Test-Path $sourceStore)) {
    throw "Source model store not found: $sourceStore"
}

if (-not (Test-Path $targetStore)) {
    New-Item -ItemType Directory -Path $targetStore | Out-Null
}

Write-Host "Copying Ollama models into project-local folder..."
Write-Host "  Source: $sourceStore"
Write-Host "  Target: $targetStore"

robocopy $sourceStore $targetStore /E /R:1 /W:1 | Out-Null

Write-Host "Done."
