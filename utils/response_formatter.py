from __future__ import annotations

from typing import Any, Dict


FIELD_LABELS = {
    "recipient": "who to send it to",
    "message_body": "what the message should say",
    "input_text": "the main request details",
    "subject": "the subject line",
    "movie_name": "the movie name",
    "city": "the city or area",
    "show_date": "the show date",
    "show_time": "the preferred show time",
    "ticket_count": "how many tickets are needed",
    "theater": "the preferred theater",
    "seat_preference": "the seat preference",
}


def humanize_missing_input(field_name: str) -> str:
    return FIELD_LABELS.get(field_name, field_name.replace("_", " "))


def build_clarification_message(missing_inputs: list[str]) -> str:
    if not missing_inputs:
        return "I need a bit more information before I can continue."

    first_missing = missing_inputs[0]
    if first_missing == "recipient":
        return "Who should I send it to? Please share the person's email, phone number, or Slack name."
    if first_missing == "message_body":
        return "What should the message say?"
    if first_missing == "subject":
        return "What should the subject line be?"
    if first_missing == "input_text":
        return "Please share a little more detail about what you want me to do."
    if first_missing == "movie_name":
        return "Which movie should I book?"
    if first_missing == "city":
        return "Which city or area should I check for shows?"
    if first_missing == "show_date":
        return "Which date should I look for the show?"
    if first_missing == "ticket_count":
        return "How many tickets do you need?"
    return f"I need one more detail before I can continue: {humanize_missing_input(first_missing)}."


def format_app_response(validation: Dict[str, Any] | None = None, execution_result: Dict[str, Any] | None = None) -> Dict[str, Any]:
    if validation and validation.get("status") != "ok":
        return _format_validation_response(validation)
    if execution_result is not None:
        return _format_execution_response(execution_result)
    return {"status": "error", "message": "No response available."}


def format_chat_response(result: Dict[str, Any]) -> Dict[str, Any]:
    mode = result.get("mode")
    if mode == "chat":
        return {
            "status": "chat",
            "session_id": result.get("session_id"),
            "reply": result.get("reply", ""),
        }
    if mode == "clarification":
        return {
            "status": "clarification_needed",
            "session_id": result.get("session_id"),
            "message": result.get("reply", ""),
        }
    if mode == "policy_or_validation_block":
        return {
            "status": _map_policy_status(result.get("validation", {}).get("policy_decision")),
            "session_id": result.get("session_id"),
            "message": result.get("reply", ""),
        }
    if mode == "task_result":
        payload = _format_execution_response(result.get("execution_result", {}))
        payload["session_id"] = result.get("session_id")
        payload["reply"] = result.get("reply", "")
        return payload
    return {
        "status": "chat",
        "session_id": result.get("session_id"),
        "reply": result.get("reply", ""),
    }


def _format_validation_response(validation: Dict[str, Any]) -> Dict[str, Any]:
    policy_decision = validation.get("policy_decision")
    if policy_decision:
        required_data = validation.get("required_data", {})
        missing_inputs = required_data.get("missing_inputs", [])
        payload = {
            "status": _map_policy_status(policy_decision),
            "message": build_clarification_message(missing_inputs) if policy_decision == "ask_clarification" else validation.get("message", ""),
        }
        if validation.get("suggestion"):
            payload["suggestion"] = validation["suggestion"]
        if required_data.get("missing_inputs"):
            payload["missing_inputs"] = [humanize_missing_input(item) for item in required_data["missing_inputs"]]
        if required_data.get("blocked_for_execution"):
            payload["blocked_for_execution"] = required_data["blocked_for_execution"]
        if required_data.get("unsupported_action_types"):
            payload["unsupported_action_types"] = required_data["unsupported_action_types"]
        return payload

    payload = {
        "status": "error",
        "message": validation.get("message") or validation.get("reason", "Validation failed."),
    }
    if validation.get("missing_task_inputs"):
        payload["missing_inputs"] = [humanize_missing_input(item) for item in validation["missing_task_inputs"]]
    if validation.get("missing_tool_configs"):
        payload["missing_tool_configs"] = validation["missing_tool_configs"]
    if validation.get("missing_runtime_requirements"):
        payload["missing_runtime_requirements"] = validation["missing_runtime_requirements"]
    return payload


def _format_execution_response(execution_result: Dict[str, Any]) -> Dict[str, Any]:
    payload = {
        "status": "executed",
        "task_type": execution_result.get("task_type"),
        "goal": execution_result.get("goal"),
        "result": _extract_primary_result(execution_result),
    }
    results = execution_result.get("results", [])
    if results and results[0].get("status") in {"dry_run", "sent"}:
        payload["status"] = "simulated" if results[0].get("status") == "dry_run" else "executed"
        payload["action"] = {
            "tool": results[0].get("tool"),
            "state": results[0].get("status"),
            "from": results[0].get("from", ""),
            "target": results[0].get("to", ""),
            "note": results[0].get("note", ""),
        }
    return payload


def _extract_primary_result(execution_result: Dict[str, Any]) -> Any:
    results = execution_result.get("results", [])
    if not results:
        return ""
    first = results[0]
    if "summary" in first:
        return first["summary"]
    if "content" in first:
        return first["content"]
    if "result" in first:
        return first["result"]
    if "message" in first:
        return first["message"]
    return first


def _map_policy_status(policy_decision: str | None) -> str:
    mapping = {
        "ask_clarification": "clarification_needed",
        "fallback_suggestion": "execution_unavailable",
        "unsupported": "unsupported",
    }
    return mapping.get(policy_decision or "", "error")
