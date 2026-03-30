import hashlib
import uuid
from typing import Any, Dict

from utils.behavior_policy import choose_behavior_policy
from utils.planner import create_execution_plan
from utils.prompt_parser import parse_user_prompt
from utils.task_interpreter import interpret_user_request
from utils.workflow import create_workflow_plan


def build_agent_config(
    user_input: str,
    ollama_config: Dict[str, str],
    file_path: str | None = None,
    memory_enabled: bool = False,
    real_execution: bool = False,
    task_spec: Dict[str, Any] | None = None,
    agent_profile: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    parsed = parse_user_prompt(user_input=user_input, file_path=file_path)
    task_spec = task_spec or interpret_user_request(user_input=user_input, ollama_config=ollama_config, file_path=file_path)
    if agent_profile:
        task_spec["agent_profile"] = agent_profile
    execution_plan = create_execution_plan(task_spec=task_spec, real_execution=real_execution, ollama_config=ollama_config)
    behavior_policy = choose_behavior_policy(task_spec=task_spec, execution_plan=execution_plan, real_execution=real_execution)
    workflow_steps = create_workflow_plan(task_spec=task_spec, execution_plan=execution_plan)
    memory_key = hashlib.sha256(f"{task_spec['action_types']}:{parsed['cleaned_input']}".encode("utf-8")).hexdigest()[:16]

    return {
        "agent_id": str(uuid.uuid4()),
        "memory_key": memory_key,
        "title": parsed["title"],
        "status": "ready" if behavior_policy["decision"] == "execute" else behavior_policy["decision"],
        "task_type": task_spec["action_types"][0] if task_spec.get("action_types") else "converse",
        "goal": task_spec["user_goal"],
        "trigger_type": task_spec.get("trigger_type", "manual"),
        "trigger_details": task_spec.get("trigger_details", ""),
        "approval_required": task_spec.get("approval_required", False),
        "input_text": task_spec.get("provided_inputs", {}).get("input_text") or parsed["cleaned_input"],
        "file_path": file_path,
        "workflow_steps": workflow_steps,
        "tools_required": execution_plan.get("selected_tools", []),
        "memory_enabled": memory_enabled or task_spec.get("task_complexity") == "multi_step",
        "knowledge_enabled": any(
            tool_name in {"retrieve_relevant_context", "answer_from_context"}
            for tool_name in execution_plan.get("selected_tools", [])
        ),
        "real_execution": real_execution,
        "agent_profile": agent_profile or {},
        "task_spec": task_spec,
        "execution_plan": execution_plan,
        "behavior_policy": behavior_policy,
        "safety_checks": [
            "validate_agent_request",
            "check_missing_fields",
            "restrict_unsafe_tools",
        ],
        "required_data": {
            "required_inputs": task_spec.get("required_inputs", []),
            "missing_inputs": task_spec.get("missing_inputs", []),
            "tool_requirements": execution_plan.get("tool_requirements", []),
            "unsupported_action_types": execution_plan.get("unsupported_action_types", []),
            "blocked_for_execution": execution_plan.get("blocked_for_execution", []),
            "runtime_check_failures": execution_plan.get("runtime_check_failures", []),
            "execution_mode": "real" if real_execution else "dry_run",
        },
        "metadata": {
            "ollama_model": ollama_config["model"],
            "ollama_base_url": ollama_config["base_url"],
            "parsed_details": parsed,
        },
    }
