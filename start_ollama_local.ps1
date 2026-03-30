$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$modelStore = Join-Path $projectRoot "ollama_models"
$env:OLLAMA_MODELS = $modelStore
$env:OLLAMA_MODEL = "llama3.2:latest"

if (-not (Test-Path $modelStore)) {
    New-Item -ItemType Directory -Path $modelStore | Out-Null
}

Write-Host "Starting Ollama with project-local model store:"
Write-Host "  OLLAMA_MODELS=$modelStore"
Write-Host "  OLLAMA_MODEL=$env:OLLAMA_MODEL"

& ollama serve
