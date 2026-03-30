import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROJECT_OLLAMA_MODELS = PROJECT_ROOT / "ollama_models"
FAST_OLLAMA_MODEL = "llama3.2:latest"
QUALITY_OLLAMA_MODEL = "qwen2.5"
COMMON_OLLAMA_MODEL = FAST_OLLAMA_MODEL
COMMON_OLLAMA_BASE_URL = "http://localhost:11434"


def ensure_project_ollama_env() -> None:
    PROJECT_OLLAMA_MODELS.mkdir(exist_ok=True)
    os.environ.setdefault("OLLAMA_MODELS", str(PROJECT_OLLAMA_MODELS))
