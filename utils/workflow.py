from typing import Any, Dict, List


def create_workflow_plan(task_spec: Dict[str, Any], execution_plan: Dict[str, Any]) -> List[str]:
    steps = [
        f"trigger:{task_spec.get('trigger_type', 'manual')}",
        "interpret_request",
        "plan_tools",
        "apply_behavior_policy",
    ]
    if task_spec.get("approval_required"):
        steps.append("approval_gate")
    for tool_step in execution_plan.get("tool_plan", []):
        steps.append(f"{tool_step['action_type']} -> {tool_step['tool_name']}")
    return steps or ["interpret_request"]


def execute_workflow() -> Dict[str, str]:
    return {"status": "ok"}
