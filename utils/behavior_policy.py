from __future__ import annotations

from typing import Any, Dict, List


INTERNAL_ACTION_TYPES = {"answer", "generate", "analyze", "transform"}


def choose_behavior_policy(task_spec: Dict[str, Any], execution_plan: Dict[str, Any], real_execution: bool = False) -> Dict[str, Any]:
    missing_inputs = task_spec.get("missing_inputs", [])
    unsupported_action_types = execution_plan.get("unsupported_action_types", [])
    blocked_for_execution = execution_plan.get("blocked_for_execution", [])
    runtime_failures = execution_plan.get("runtime_check_failures", [])
    action_types = task_spec.get("action_types", [])
    selected_tools = execution_plan.get("selected_tools", [])

    if missing_inputs:
        return {
            "decision": "ask_clarification",
            "reason": "missing_inputs",
            "message": f"I need more information before I can continue. Missing inputs: {', '.join(missing_inputs)}.",
        }

    if runtime_failures:
        return {
            "decision": "unsupported",
            "reason": "runtime_requirements_unavailable",
            "message": f"Execution is not available because these runtime requirements are missing: {', '.join(runtime_failures)}.",
        }

    if any(action in INTERNAL_ACTION_TYPES for action in action_types):
        if selected_tools:
            return {
                "decision": "execute",
                "reason": "internal_llm_capability_available",
                "message": "Internal LLM capability is available.",
            }

    if blocked_for_execution:
        services = ", ".join(item.get("external_service", "external_service") for item in blocked_for_execution)
        missing_config = sorted({config for item in blocked_for_execution for config in item.get("missing_config", [])})
        return {
            "decision": "fallback_suggestion",
            "reason": "external_service_not_connected",
            "message": f"True execution is not available because the required external service is not connected: {services}. Missing configuration: {', '.join(missing_config)}.",
            "suggestion": "I can still simulate the action, draft the content, or explain what configuration is needed.",
        }

    if unsupported_action_types:
        return {
            "decision": "unsupported",
            "reason": "task_understood_but_not_supported",
            "message": "I understood the task, but the current toolset does not support executing it yet.",
            "suggestion": "You can add a new external integration or ask for an internal LLM-based alternative.",
        }

    if not selected_tools:
        return {
            "decision": "unsupported",
            "reason": "task_understood_but_not_supported",
            "message": "I understood the task, but there is no available capability to execute it.",
        }

    return {
        "decision": "execute",
        "reason": "tool_plan_available",
        "message": "Execution plan is available.",
    }
