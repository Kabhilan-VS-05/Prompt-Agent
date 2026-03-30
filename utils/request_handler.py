from __future__ import annotations

from typing import Any, Dict

from utils.agent_builder import build_agent_config
from utils.executor import execute_agent
from utils.safety import validate_agent_request


def handle_request(
    user_input: str,
    ollama_config: Dict[str, str],
    file_path: str | None = None,
    memory_enabled: bool = False,
    real_execution: bool = False,
    task_spec: Dict[str, Any] | None = None,
    agent_profile: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    agent_config = build_agent_config(
        user_input=user_input,
        file_path=file_path,
        ollama_config=ollama_config,
        memory_enabled=memory_enabled,
        real_execution=real_execution,
        task_spec=task_spec,
        agent_profile=agent_profile,
    )

    validation = validate_agent_request(agent_config)
    if validation["status"] != "ok":
        return {
            "status": "blocked",
            "agent_config": agent_config,
            "validation": validation,
        }

    execution_result = execute_agent(agent_config, ollama_config)
    return {
        "status": "executed",
        "agent_config": agent_config,
        "execution_result": execution_result,
    }
