from __future__ import annotations

from typing import Any, Dict, List

from utils.tool_registry import get_tool_definition, validate_tool_execution_availability
from utils.tool_settings import get_default_email_settings


def build_agent_readiness(agent: Dict[str, Any]) -> Dict[str, Any]:
    tools = agent.get("tools", []) or agent.get("tools_required", [])
    missing_inputs = agent.get("missing_inputs", [])
    available_now: List[str] = []
    still_needed: List[str] = []
    notes: List[str] = []

    for tool_name in tools:
        definition = get_tool_definition(tool_name)
        if not definition:
            continue

        if definition.get("internal_tool"):
            available_now.append(f"{tool_name}: ready inside the app")
            continue

        availability = validate_tool_execution_availability(tool_name, agent_profile=agent)
        if availability.get("available_for_execution"):
            if tool_name == "send_email_action":
                sender_email = (
                    (agent.get("email_settings") or {}).get("sender_email")
                    or get_default_email_settings().get("sender_email", "")
                )
                available_now.append(f"{tool_name}: ready to send from {sender_email}")
            elif tool_name == "browser_apply_linkedin_action":
                available_now.append(f"{tool_name}: browser-assisted workflow is ready")
            elif tool_name == "browser_assisted_workflow_action":
                available_now.append(f"{tool_name}: guided browser workflow is ready")
            else:
                available_now.append(f"{tool_name}: connected")
        else:
            missing = ", ".join(availability.get("missing_config", []))
            still_needed.append(f"{tool_name}: missing setup ({missing})")

    for item in missing_inputs:
        if item == "recipient":
            still_needed.append("A target person or destination is still needed")
        elif item == "message_body":
            still_needed.append("The message text is still needed")
        elif item == "input_text":
            still_needed.append("More task details are still needed")
        else:
            still_needed.append(f"Missing input: {item}")

    if agent.get("documents"):
        available_now.append(f"Knowledge documents attached: {len(agent.get('documents', []))}")
    else:
        notes.append("No knowledge documents attached yet")

    if agent.get("trigger_type") == "manual":
        notes.append("Runs manually right now")
    else:
        available_now.append(f"Trigger set: {agent.get('trigger_type')}")

    if agent.get("approval_required"):
        notes.append("This agent should confirm before risky actions")

    return {
        "available_now": list(dict.fromkeys(available_now)),
        "still_needed": list(dict.fromkeys(still_needed)),
        "notes": list(dict.fromkeys(notes)),
    }
