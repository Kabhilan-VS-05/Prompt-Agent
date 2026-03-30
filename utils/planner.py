from __future__ import annotations

from typing import Any, Dict, List

from utils.ollama_client import generate_json_with_ollama
from utils.tool_registry import (
    build_tool_catalog_for_llm,
    build_tool_requirements,
    get_tool_definition,
    get_tools_for_action_type,
    run_runtime_check,
    validate_tool_execution_availability,
)


INTERNAL_ACTION_TYPES = {"answer", "generate", "analyze", "transform"}
PLAN_SCHEMA_EXAMPLE = """{
  "selected_tools": ["general_llm_response"],
  "tool_plan": [
    {
      "action_type": "answer",
      "tool_name": "general_llm_response",
      "tool_mode": "execute"
    }
  ],
  "notes": ""
}"""


def create_execution_plan(task_spec: Dict[str, Any], real_execution: bool = False, ollama_config: Dict[str, str] | None = None) -> Dict[str, Any]:
    llm_plan = _plan_with_llm(task_spec, ollama_config) if ollama_config else None
    if llm_plan:
        return _finalize_execution_plan(llm_plan, task_spec, real_execution)
    return _fallback_execution_plan(task_spec, real_execution)


def _plan_with_llm(task_spec: Dict[str, Any], ollama_config: Dict[str, str] | None) -> Dict[str, Any] | None:
    if not ollama_config:
        return None

    prompt = f"""
Create a structured tool plan for this AI agent task.
Return valid JSON only.

Available tools:
{build_tool_catalog_for_llm()}

Task spec:
{task_spec}

Schema:
{PLAN_SCHEMA_EXAMPLE}

Rules:
- Choose only tool names that exist in the available tools list.
- Prefer the minimum practical tool set.
- For answer, generate, analyze, and transform tasks, prefer internal LLM tools when possible.
- For LinkedIn job application workflows, prefer browser_apply_linkedin_action.
- For generic booking or browser-guided workflows, prefer browser_assisted_workflow_action.
- Do not invent new tool names.
- tool_plan action_type values must come from the task spec action_types.
- tool_mode should usually be "execute".
""".strip()

    raw = generate_json_with_ollama(prompt, ollama_config)
    if "error" in raw:
        return None

    selected_tools = []
    for tool_name in raw.get("selected_tools", []):
        if get_tool_definition(tool_name) and tool_name not in selected_tools:
            selected_tools.append(tool_name)

    tool_plan = []
    allowed_actions = set(task_spec.get("action_types", []))
    for step in raw.get("tool_plan", []):
        tool_name = step.get("tool_name")
        action_type = step.get("action_type")
        definition = get_tool_definition(tool_name)
        if not definition:
            continue
        if action_type not in allowed_actions:
            continue
        if action_type not in definition.get("supported_action_types", []):
            continue
        tool_plan.append(
            {
                "action_type": action_type,
                "tool_name": tool_name,
                "tool_mode": str(step.get("tool_mode", "execute")).strip() or "execute",
            }
        )
        if tool_name not in selected_tools:
            selected_tools.append(tool_name)

    if not tool_plan and not selected_tools:
        return None

    return {
        "selected_tools": selected_tools,
        "tool_plan": tool_plan,
        "notes": str(raw.get("notes", "")).strip(),
        "planning_source": "llm",
    }


def _finalize_execution_plan(raw_plan: Dict[str, Any], task_spec: Dict[str, Any], real_execution: bool) -> Dict[str, Any]:
    selected_tools: List[str] = []
    unsupported_action_types: List[str] = []
    blocked_for_execution: List[Dict[str, Any]] = []
    runtime_check_failures: List[str] = []
    steps: List[Dict[str, Any]] = []
    agent_profile = task_spec.get("agent_profile")

    for action_type in task_spec.get("action_types", []):
        matching_step = next((step for step in raw_plan.get("tool_plan", []) if step.get("action_type") == action_type), None)
        if not matching_step:
            fallback_tools = _get_candidate_tools(action_type, task_spec.get("specialization_tags", []), task_spec)
            primary_tool = _choose_primary_tool(fallback_tools, action_type, task_spec.get("specialization_tags", []), real_execution, task_spec)
            if not primary_tool:
                unsupported_action_types.append("task_understood_but_not_supported")
                continue
            matching_step = {
                "action_type": action_type,
                "tool_name": primary_tool,
                "tool_mode": "execute",
            }

        tool_name = matching_step["tool_name"]
        if tool_name not in selected_tools:
            selected_tools.append(tool_name)
        definition = get_tool_definition(tool_name)
        availability = validate_tool_execution_availability(tool_name, agent_profile=agent_profile)
        if action_type == "execute_workflow" and definition.get("requires_external_service") and not availability["available_for_execution"]:
            blocked_for_execution.append(availability)
        if action_type == "communicate" and real_execution and definition.get("requires_external_service") and not availability["available_for_execution"]:
            blocked_for_execution.append(availability)

        for check_name in definition.get("required_runtime_checks", []):
            if not run_runtime_check(check_name):
                runtime_check_failures.append(check_name)

        steps.append(
            {
                "action_type": action_type,
                "tool_name": tool_name,
                "tool_mode": matching_step.get("tool_mode", "execute"),
                "requires_external_service": definition.get("requires_external_service", False),
            }
        )

    return {
        "selected_tools": selected_tools,
        "tool_plan": steps,
        "tool_requirements": build_tool_requirements(selected_tools),
        "unsupported_action_types": sorted(set(unsupported_action_types)),
        "blocked_for_execution": blocked_for_execution,
        "runtime_check_failures": sorted(set(runtime_check_failures)),
        "planning_source": raw_plan.get("planning_source", "deterministic"),
        "notes": raw_plan.get("notes", ""),
    }


def _fallback_execution_plan(task_spec: Dict[str, Any], real_execution: bool = False) -> Dict[str, Any]:
    action_types = task_spec.get("action_types", [])
    specialization_tags = task_spec.get("specialization_tags", [])
    agent_profile = task_spec.get("agent_profile")
    selected_tools: List[str] = []
    unsupported_action_types: List[str] = []
    blocked_for_execution: List[Dict[str, Any]] = []
    runtime_check_failures: List[str] = []
    steps: List[Dict[str, Any]] = []

    for action_type in action_types:
        tool_names = _get_candidate_tools(action_type, specialization_tags, task_spec)
        if not tool_names:
            unsupported_action_types.append("task_understood_but_not_supported")
            continue

        primary_tool = _choose_primary_tool(tool_names, action_type, specialization_tags, real_execution, task_spec)
        if not primary_tool:
            unsupported_action_types.append("task_understood_but_not_supported")
            continue

        for tool_name in tool_names:
            if tool_name not in selected_tools:
                selected_tools.append(tool_name)

        definition = get_tool_definition(primary_tool)
        availability = validate_tool_execution_availability(primary_tool, agent_profile=agent_profile)
        if action_type == "execute_workflow" and definition.get("requires_external_service") and not availability["available_for_execution"]:
            blocked_for_execution.append(availability)
        if action_type == "communicate" and real_execution and definition.get("requires_external_service") and not availability["available_for_execution"]:
            blocked_for_execution.append(availability)

        for tool_name in tool_names:
            tool_definition = get_tool_definition(tool_name)
            for check_name in tool_definition.get("required_runtime_checks", []):
                if not run_runtime_check(check_name):
                    runtime_check_failures.append(check_name)

        steps.append(
            {
                "action_type": action_type,
                "tool_name": primary_tool,
                "tool_mode": "execute",
                "requires_external_service": definition.get("requires_external_service", False),
            }
        )

    return {
        "selected_tools": selected_tools,
        "tool_plan": steps,
        "tool_requirements": build_tool_requirements(selected_tools),
        "unsupported_action_types": sorted(set(unsupported_action_types)),
        "blocked_for_execution": blocked_for_execution,
        "runtime_check_failures": sorted(set(runtime_check_failures)),
        "planning_source": "fallback",
        "notes": "",
    }


def _get_candidate_tools(action_type: str, specialization_tags: List[str], task_spec: Dict[str, Any] | None = None) -> List[str]:
    task_spec = task_spec or {}
    base_tools = get_tools_for_action_type(action_type)
    if action_type == "execute_workflow" and any(tag in specialization_tags for tag in ["linkedin", "job_application"]):
        return ["browser_apply_linkedin_action"]
    if action_type == "execute_workflow":
        return ["browser_assisted_workflow_action"]
    if task_spec.get("knowledge_enabled") and action_type in {"answer", "analyze"} and "coding" not in specialization_tags:
        prioritized = []
        for tool_name in ["retrieve_relevant_context", "answer_from_context", *base_tools]:
            if tool_name in base_tools or tool_name in {"retrieve_relevant_context", "answer_from_context"}:
                if tool_name not in prioritized:
                    prioritized.append(tool_name)
        return prioritized
    if "coding" in specialization_tags and action_type in INTERNAL_ACTION_TYPES:
        if action_type == "answer":
            return ["general_llm_response", "generate_code", "correct_code"]
        coding_tools = []
        for tool_name in base_tools:
            definition = get_tool_definition(tool_name)
            if "coding" in definition.get("specialization_tags", []):
                coding_tools.append(tool_name)
        return coding_tools or base_tools
    return base_tools


def _choose_primary_tool(
    tool_names: List[str],
    action_type: str,
    specialization_tags: List[str],
    real_execution: bool,
    task_spec: Dict[str, Any] | None = None,
) -> str | None:
    task_spec = task_spec or {}
    if (
        task_spec.get("knowledge_enabled")
        and "answer_from_context" in tool_names
        and "coding" not in specialization_tags
        and action_type in {"answer", "analyze"}
    ):
        return "answer_from_context"
    preferred_by_action = {
        "answer": "general_llm_response" if "coding" not in specialization_tags else "general_llm_response",
        "generate": "generate_code" if "coding" in specialization_tags else "general_llm_response",
        "analyze": "summarize_text" if "coding" not in specialization_tags else "explain_code",
        "transform": "correct_code" if "coding" in specialization_tags else "general_llm_response",
        "communicate": "send_email_action",
        "execute_workflow": "browser_apply_linkedin_action" if any(tag in specialization_tags for tag in ["linkedin", "job_application"]) else "browser_assisted_workflow_action",
    }
    preferred = preferred_by_action.get(action_type)
    if preferred and preferred in tool_names:
        return preferred
    return tool_names[0] if tool_names else None
