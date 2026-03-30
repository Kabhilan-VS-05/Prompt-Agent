import json
import os
import re
from typing import Any, Dict

import requests
from utils.project_ollama import COMMON_OLLAMA_BASE_URL, COMMON_OLLAMA_MODEL, FAST_OLLAMA_MODEL, QUALITY_OLLAMA_MODEL, ensure_project_ollama_env


DEFAULT_OLLAMA_MODEL = COMMON_OLLAMA_MODEL
DEFAULT_OLLAMA_URL = COMMON_OLLAMA_BASE_URL
DEFAULT_OLLAMA_TIMEOUT = 180


def resolve_ollama_config(model: str | None = None, base_url: str | None = None, purpose: str = "default") -> Dict[str, str]:
    ensure_project_ollama_env()
    purpose_defaults = {
        "default": DEFAULT_OLLAMA_MODEL,
        "planning": os.getenv("OLLAMA_FAST_MODEL") or FAST_OLLAMA_MODEL,
        "quality": os.getenv("OLLAMA_QUALITY_MODEL") or QUALITY_OLLAMA_MODEL,
    }
    resolved_model = model or os.getenv("OLLAMA_MODEL") or purpose_defaults.get(purpose, DEFAULT_OLLAMA_MODEL)
    resolved_base_url = base_url or os.getenv("OLLAMA_URL") or DEFAULT_OLLAMA_URL
    resolved_timeout = int(os.getenv("OLLAMA_TIMEOUT", str(DEFAULT_OLLAMA_TIMEOUT)))
    return {
        "model": resolved_model,
        "base_url": resolved_base_url.rstrip("/"),
        "timeout": resolved_timeout,
    }


def call_ollama(
    prompt: str,
    model: str,
    base_url: str,
    timeout: int = DEFAULT_OLLAMA_TIMEOUT,
    options: Dict[str, Any] | None = None,
) -> str:
    response = requests.post(
        f"{base_url}/api/generate",
        json={
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": options or {},
        },
        timeout=timeout,
    )
    response.raise_for_status()
    payload = response.json()
    return payload["response"]


def extract_json(response: str) -> Dict[str, Any]:
    if not isinstance(response, str):
        return {"error": "Model response is not text", "raw_output": response}

    candidates = []
    tagged_match = re.search(r"<json>(.*?)</json>", response, re.DOTALL | re.IGNORECASE)
    if tagged_match:
        candidates.append(tagged_match.group(1).strip())

    fenced_match = re.search(r"```json\s*(.*?)\s*```", response, re.DOTALL | re.IGNORECASE)
    if fenced_match:
        candidates.append(fenced_match.group(1).strip())

    generic_fenced_match = re.search(r"```\s*(.*?)\s*```", response, re.DOTALL)
    if generic_fenced_match:
        candidates.append(generic_fenced_match.group(1).strip())

    brace_match = re.search(r"(\{.*\})", response, re.DOTALL)
    if brace_match:
        candidates.append(brace_match.group(1).strip())

    candidates.append(response.strip())

    for candidate in candidates:
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue

    return {"error": "JSON extraction failed", "raw_output": response}


def generate_json_with_ollama(prompt: str, ollama_config: Dict[str, str]) -> Dict[str, Any]:
    retry_prompt = prompt
    last_response = ""
    options = {
        "temperature": 0.1,
        "top_p": 0.9,
        "num_predict": 350,
    }
    for _ in range(3):
        try:
            last_response = call_ollama(
                prompt=retry_prompt,
                model=ollama_config["model"],
                base_url=ollama_config["base_url"],
                timeout=int(ollama_config.get("timeout", DEFAULT_OLLAMA_TIMEOUT)),
                options=options,
            )
        except Exception as error:
            return {"error": str(error)}

        parsed = extract_json(last_response)
        if "error" not in parsed:
            return parsed
        retry_prompt += "\nReturn valid JSON only."

    return {"error": "Failed to generate valid JSON", "raw_output": last_response}


def generate_text_with_ollama(prompt: str, ollama_config: Dict[str, str]) -> str:
    try:
        return call_ollama(
            prompt=prompt,
            model=ollama_config["model"],
            base_url=ollama_config["base_url"],
            timeout=int(ollama_config.get("timeout", DEFAULT_OLLAMA_TIMEOUT)),
            options={
                "temperature": 0.2,
                "top_p": 0.9,
                "num_predict": 700,
            },
        ).strip()
    except Exception as error:
        return f"Error: {error}"
