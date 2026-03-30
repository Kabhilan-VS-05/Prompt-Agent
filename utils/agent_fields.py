from __future__ import annotations

from typing import Any, Dict, List

from utils.file_reader import extract_text_from_file


INPUT_FIELD_DEFINITIONS: Dict[str, Dict[str, Any]] = {
    "recipient": {
        "label": "Recipient email",
        "type": "email",
        "placeholder": "Enter the recipient email address",
        "required": True,
    },
    "message_body": {
        "label": "Message",
        "type": "textarea",
        "placeholder": "Type the message to send",
        "required": True,
    },
    "subject": {
        "label": "Subject",
        "type": "text",
        "placeholder": "Enter the email subject",
        "required": False,
    },
    "input_text": {
        "label": "Task details",
        "type": "textarea",
        "placeholder": "Describe the exact task or question",
        "required": True,
    },
    "linkedin_email": {
        "label": "LinkedIn email",
        "type": "email",
        "placeholder": "Enter the LinkedIn login email",
        "required": True,
    },
    "linkedin_password": {
        "label": "LinkedIn password",
        "type": "password",
        "placeholder": "Enter the LinkedIn password",
        "required": True,
    },
    "target_keywords": {
        "label": "Job keywords",
        "type": "text",
        "placeholder": "Example: freelance python developer",
        "required": True,
    },
    "location": {
        "label": "Location",
        "type": "text",
        "placeholder": "Optional location filter",
        "required": False,
    },
    "profile_summary": {
        "label": "Application notes",
        "type": "textarea",
        "placeholder": "Add profile notes, cover note, or special instructions",
        "required": False,
    },
    "movie_name": {
        "label": "Movie name",
        "type": "text",
        "placeholder": "Which movie should I book?",
        "required": True,
    },
    "city": {
        "label": "City or area",
        "type": "text",
        "placeholder": "Where should I look for shows?",
        "required": True,
    },
    "show_date": {
        "label": "Show date",
        "type": "date",
        "placeholder": "",
        "required": True,
    },
    "show_time": {
        "label": "Preferred time",
        "type": "text",
        "placeholder": "Morning, evening, or a specific time",
        "required": False,
    },
    "ticket_count": {
        "label": "Number of tickets",
        "type": "number",
        "placeholder": "How many tickets do you need?",
        "required": True,
    },
    "theater": {
        "label": "Preferred theater",
        "type": "text",
        "placeholder": "Optional cinema or mall",
        "required": False,
    },
    "seat_preference": {
        "label": "Seat preference",
        "type": "text",
        "placeholder": "Optional seat or section preference",
        "required": False,
    },
}


def build_runtime_fields(agent: Dict[str, Any]) -> List[Dict[str, Any]]:
    task_spec = agent.get("task_spec", {})
    llm_defined_fields = task_spec.get("field_definitions", [])
    if llm_defined_fields:
        return llm_defined_fields

    required_inputs = task_spec.get("required_inputs", [])
    primary_action = agent.get("primary_action") or agent.get("task_type", "")
    goal = (agent.get("goal") or "").lower()
    tools = agent.get("tools", []) or agent.get("tools_required", [])
    allows_email_fields = "send_email_action" in tools or primary_action == "communicate"

    fields: List[Dict[str, Any]] = []
    for input_name in required_inputs:
        if input_name in {"recipient", "message_body", "subject"} and not allows_email_fields:
            continue
        field = INPUT_FIELD_DEFINITIONS.get(
            input_name,
            {
                "label": input_name.replace("_", " ").title(),
                "type": "text",
                "placeholder": f"Enter {input_name.replace('_', ' ')}",
                "required": True,
            },
        )
        fields.append({"name": input_name, **field})

    wants_file = (
        primary_action == "analyze"
        or any(tool in {"summarize_text", "extract_key_points", "answer_from_context", "retrieve_relevant_context"} for tool in tools)
        or any(keyword in goal for keyword in ["pdf", "document", "resume", "file", "report"])
    )
    if any(tag in task_spec.get("specialization_tags", []) for tag in ["linkedin", "job_application", "browser_automation"]):
        for optional_name in ["location", "profile_summary"]:
            field = INPUT_FIELD_DEFINITIONS[optional_name]
            fields.append({"name": optional_name, **field})
        fields.append(
            {
                "name": "runtime_file",
                "label": "Upload resume",
                "type": "file",
                "placeholder": "",
                "required": False,
                "accept": ".pdf,.doc,.docx",
            }
        )
        return fields

    if wants_file:
        fields.append(
            {
                "name": "runtime_file",
                "label": "Upload file",
                "type": "file",
                "placeholder": "",
                "required": False,
                "accept": ".txt,.pdf,.md,.doc,.docx,.csv",
            }
        )

    return fields


def merge_task_inputs_into_task_spec(task_spec: Dict[str, Any], task_inputs: Dict[str, Any] | None = None, file_path: str | None = None) -> Dict[str, Any]:
    updated = {
        **task_spec,
        "provided_inputs": dict(task_spec.get("provided_inputs", {})),
        "missing_inputs": list(task_spec.get("missing_inputs", [])),
    }
    task_inputs = task_inputs or {}

    for key, value in task_inputs.items():
        if value not in ("", None):
            updated["provided_inputs"][key] = value

    if file_path:
        updated["provided_inputs"]["file_path"] = file_path
        if any(tag in updated.get("specialization_tags", []) for tag in ["linkedin", "job_application", "browser_automation"]):
            updated["provided_inputs"]["resume_file_path"] = file_path
        if updated.get("action_types") and "analyze" in updated.get("action_types", []):
            try:
                file_text = extract_text_from_file(file_path)
                if file_text.strip():
                    updated["provided_inputs"]["input_text"] = file_text
            except Exception:
                pass

    updated["missing_inputs"] = [
        field_name
        for field_name in updated.get("required_inputs", [])
        if not updated["provided_inputs"].get(field_name)
    ]
    return updated
