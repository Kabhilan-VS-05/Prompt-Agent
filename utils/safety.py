import os
from typing import Any, Dict

from utils.tool_registry import run_runtime_check
from utils.tool_settings import resolve_email_settings


UNSAFE_KEYWORDS = ["delete", "drop database", "shutdown", "wipe", "format disk"]


def check_missing_fields(agent_config: Dict[str, Any]) -> list[str]:
    required = ["agent_id", "title", "goal"]
    return [field for field in required if not agent_config.get(field)]


def check_required_task_inputs(agent_config: Dict[str, Any]) -> list[str]:
    return agent_config.get("task_spec", {}).get("missing_inputs", [])


def check_required_tool_configs(agent_config: Dict[str, Any]) -> list[str]:
    missing = []
    metadata = agent_config.get("metadata", {})
    agent_profile = agent_config.get("agent_profile", {})
    for tool in agent_config.get("execution_plan", {}).get("tool_requirements", []):
        for config_name in tool.get("required_config", []):
            if config_name == "OLLAMA_MODEL" and not metadata.get("ollama_model"):
                missing.append(config_name)
            elif config_name == "OLLAMA_URL" and not metadata.get("ollama_base_url"):
                missing.append(config_name)
        if agent_config.get("real_execution"):
            if tool.get("tool_name") == "send_email_action":
                email_settings = resolve_email_settings(agent_profile)
                config_map = {
                    "SMTP_HOST": email_settings.get("smtp_host"),
                    "SMTP_PORT": email_settings.get("smtp_port"),
                    "SMTP_USER": email_settings.get("sender_email"),
                    "SMTP_PASSWORD": email_settings.get("app_password"),
                    "SMTP_SENDER": email_settings.get("sender_email"),
                }
                for config_name in tool.get("required_config_for_execution", []):
                    if not config_map.get(config_name):
                        missing.append(config_name)
                continue
            for config_name in tool.get("required_config_for_execution", []):
                if not os.getenv(config_name):
                    missing.append(config_name)
    return sorted(set(missing))


def check_runtime_requirements(agent_config: Dict[str, Any]) -> list[str]:
    missing = []
    checks = []
    for tool in agent_config.get("execution_plan", {}).get("tool_requirements", []):
        checks.extend(tool.get("required_runtime_checks", []))

    for check in checks:
        if not run_runtime_check(check):
            missing.append(check)

    return sorted(set(missing))


def restrict_unsafe_tools(agent_config: Dict[str, Any]) -> list[str]:
    blocked = []
    goal = agent_config.get("goal", "").lower()
    for keyword in UNSAFE_KEYWORDS:
        if keyword in goal:
            blocked.append(keyword)
    return blocked


def validate_agent_request(agent_config: Dict[str, Any]) -> Dict[str, Any]:
    missing = check_missing_fields(agent_config)
    missing_task_inputs = check_required_task_inputs(agent_config)
    missing_tool_configs = check_required_tool_configs(agent_config)
    missing_runtime_requirements = check_runtime_requirements(agent_config)
    blocked = restrict_unsafe_tools(agent_config)
    behavior_policy = agent_config.get("behavior_policy", {})

    if behavior_policy.get("decision") != "execute":
        return {
            "status": "policy_block",
            "policy_decision": behavior_policy.get("decision"),
            "reason": behavior_policy.get("reason"),
            "message": behavior_policy.get("message"),
            "suggestion": behavior_policy.get("suggestion", ""),
            "required_data": agent_config.get("required_data", {}),
        }

    if missing or missing_task_inputs or missing_tool_configs or missing_runtime_requirements:
        return {
            "status": "error",
            "reason": "missing_requirements",
            "missing_fields": missing,
            "missing_task_inputs": missing_task_inputs,
            "missing_tool_configs": missing_tool_configs,
            "missing_runtime_requirements": missing_runtime_requirements,
            "required_data": agent_config.get("required_data", {}),
        }

    if blocked:
        return {
            "status": "error",
            "reason": "unsafe_request",
            "blocked_terms": blocked,
        }

    return {"status": "ok"}
