from __future__ import annotations

import re
from typing import Any, Dict, List

from utils.ollama_client import generate_json_with_ollama
from utils.prompt_parser import parse_user_prompt


INTERPRETER_SCHEMA_EXAMPLE = """{
  "user_goal": "",
  "action_types": ["answer"],
  "task_complexity": "single_step",
  "trigger_type": "manual",
  "trigger_details": "",
  "approval_required": false,
  "required_inputs": ["input_text"],
  "field_definitions": [
    {
      "name": "input_text",
      "type": "textarea",
      "label": "Task details",
      "placeholder": "Describe the task clearly",
      "required": true
    }
  ],
  "provided_inputs": {},
  "missing_inputs": [],
  "needs_external_tools": false,
  "external_tool_hints": [],
  "specialization_tags": [],
  "notes": "",
  "execution_preference": "execute"
}"""


SUPPORTED_ACTION_TYPES = {
    "answer",
    "generate",
    "analyze",
    "transform",
    "execute_workflow",
    "communicate",
}


def _normalize_input_name(value: Any) -> str:
    if isinstance(value, dict):
        value = value.get("name", "")
    return re.sub(r"[^a-zA-Z0-9_]+", "_", str(value).strip()).strip("_").lower()


def _normalize_action_types(action_types: List[str]) -> List[str]:
    normalized = []
    for item in action_types:
        candidate = str(item).strip().lower().replace(" ", "_")
        if candidate in SUPPORTED_ACTION_TYPES and candidate not in normalized:
            normalized.append(candidate)
    return normalized or ["answer"]


def _normalize_tags(tags: List[str]) -> List[str]:
    normalized = []
    for item in tags:
        candidate = str(item).strip().lower().replace(" ", "_")
        if candidate and candidate not in normalized:
            normalized.append(candidate)
    return normalized


def _is_coding_request(text: str) -> bool:
    lowered = text.lower()
    coding_terms = [
        "code",
        "bug",
        "debug",
        "program",
        "function",
        "class",
        "python",
        "java",
        "c++",
        "cpp",
        "javascript",
        "typescript",
        "algorithm",
        "compile",
        "syntax",
        "refactor",
    ]
    return any(term in lowered for term in coding_terms)


def _heuristic_task_spec(user_input: str, parsed: Dict[str, str], file_path: str | None) -> Dict[str, Any]:
    lowered = user_input.lower()
    specialization_tags: List[str] = []
    if _is_coding_request(user_input):
        specialization_tags.append("coding")
    if any(keyword in lowered for keyword in ["movie ticket", "cinema ticket", "book movie", "movie booking", "showtime", "theater ticket"]):
        specialization_tags.extend(["movie_booking", "cinema", "ticketing"])
    if any(keyword in lowered for keyword in ["linkedin", "freelancing", "freelance", "job apply", "apply for jobs", "job application"]):
        specialization_tags.extend(["linkedin", "job_application", "browser_automation"])
    if any(keyword in lowered for keyword in ["ticket", "booking", "book ", "reserve", "travel", "flight", "train", "bus"]) and "movie_booking" not in specialization_tags:
        specialization_tags.extend(["booking", "ticketing"])
    if any(keyword in lowered for keyword in ["train", "bus", "flight", "travel", "station", "airport"]):
        specialization_tags.append("transportation")

    if parsed.get("recipient") and any(word in lowered for word in ["send", "email", "mail", "message"]):
        action_types = ["communicate"]
    elif any(tag in specialization_tags for tag in ["linkedin", "job_application", "browser_automation"]):
        action_types = ["execute_workflow"]
    elif "coding" in specialization_tags and any(phrase in lowered for phrase in ["help with", "learn", "teach me", "explain", "programming"]):
        action_types = ["answer"]
    elif any(word in lowered for word in ["book", "buy", "reserve", "schedule", "pay", "order"]):
        action_types = ["execute_workflow"]
    elif any(word in lowered for word in ["fix", "correct", "repair", "refactor"]):
        action_types = ["transform"]
    elif any(word in lowered for word in ["generate", "write", "create", "build"]):
        action_types = ["generate"]
    elif any(word in lowered for word in ["summarize", "analyze", "compare", "extract", "review"]):
        action_types = ["analyze"]
    else:
        action_types = ["answer"]

    provided_inputs = {
        "input_text": parsed.get("cleaned_input", user_input.strip()),
        "recipient": parsed.get("recipient", ""),
        "message_body": parsed.get("message_body", ""),
        "subject": parsed.get("subject", ""),
        "file_path": file_path or "",
    }

    required_inputs = _derive_required_inputs(action_types, specialization_tags, file_path)
    missing_inputs = _derive_missing_inputs(required_inputs, provided_inputs)
    trigger_type, trigger_details = _derive_trigger(lowered)
    approval_required = _derive_approval_requirement(action_types)

    return {
        "user_goal": parsed.get("cleaned_input", user_input.strip()),
        "action_types": action_types,
        "task_complexity": "single_step",
        "trigger_type": trigger_type,
        "trigger_details": trigger_details,
        "approval_required": approval_required,
        "required_inputs": required_inputs,
        "provided_inputs": provided_inputs,
        "missing_inputs": missing_inputs,
        "needs_external_tools": action_types in (["communicate"], ["execute_workflow"]),
        "external_tool_hints": _derive_external_tool_hints(action_types, specialization_tags),
        "specialization_tags": specialization_tags,
        "notes": "",
        "execution_preference": "execute",
    }


def _normalize_provided_inputs(values: Any) -> Dict[str, str]:
    if not isinstance(values, dict):
        return {}
    normalized: Dict[str, str] = {}
    for key, value in values.items():
        normalized_key = _normalize_input_name(key)
        if not normalized_key:
            continue
        if value in (None, "", []):
            continue
        normalized[normalized_key] = str(value).strip()
    return normalized


def _extract_field_values_from_prompt(
    user_input: str,
    field_definitions: List[Dict[str, Any]],
    ollama_config: Dict[str, str],
) -> Dict[str, str]:
    if not field_definitions:
        return {}

    prompt = f"""
Extract only the values that are clearly present in the user's request.
Return valid JSON only in this shape:
{{
  "provided_inputs": {{
    "field_name": "value"
  }}
}}

Field definitions:
{field_definitions}

Rules:
- Use the exact field names from the field definitions.
- Only fill values that are explicitly or strongly implied in the prompt.
- Do not guess unknown values.
- If a value is not present, leave it out.

User request:
{user_input}
""".strip()

    extracted = generate_json_with_ollama(prompt, ollama_config)
    if "error" in extracted:
        return {}
    return _normalize_provided_inputs(extracted.get("provided_inputs", {}))


def interpret_user_request(user_input: str, ollama_config: Dict[str, str], file_path: str | None = None) -> Dict[str, Any]:
    parsed = parse_user_prompt(user_input=user_input, file_path=file_path)
    fallback = _heuristic_task_spec(user_input, parsed, file_path)

    prompt = f"""
Interpret the user request into a capability-based structured task specification.
Return valid JSON only.

Allowed action_types:
- answer
- generate
- analyze
- transform
- execute_workflow
- communicate

Schema:
{INTERPRETER_SCHEMA_EXAMPLE}

Rules:
- Use abstract capabilities, not domain-specific task names.
- For learning, explanation, coding help, and question-answering, prefer "answer".
- For creating content or code, prefer "generate".
- For summarizing, reviewing, comparing, or extracting meaning, prefer "analyze".
- For fixing, correcting, rewriting, or refactoring, prefer "transform".
- For external transactional tasks like booking, buying, scheduling, or API-driven operations, prefer "execute_workflow".
- For sending messages or emails, prefer "communicate".
- Only include "communicate" when the user explicitly asks to send, mail, email, message, notify, or contact someone.
- For booking, ticketing, applying, or browser-driven workflows, do not include communication fields unless the user clearly asks for a message to be sent.
- Use specialization_tags like movie_booking, cinema, booking, ticketing, transportation, linkedin, job_application, browser_automation, and coding when relevant.
- Add specialization_tags like "coding" when relevant.
- Set trigger_type to one of: manual, schedule, event.
- Use trigger_details when a schedule or event condition is mentioned.
- Set approval_required true for communication and other externally acting tasks.
- Set needs_external_tools true only for tasks that require an outside service to really execute.
- Generate field_definitions that match the task. Use text, textarea, email, password, file, date, or number field types as appropriate.
- Make field_definitions task-specific. Example: movie booking should ask for movie name, city, date, time, and ticket count, not travel origin/destination.
- Fill provided_inputs with any details already present in the user's prompt. Do not ask again for details that were already clearly given.
- If the task is understood but not supported by current tools, still classify it correctly. Do not invent a fake action type.

Known extracted inputs:
- recipient: {parsed.get("recipient", "")}
- message_body: {parsed.get("message_body", "")}
- subject: {parsed.get("subject", "")}
- file_path: {file_path or ""}

User request:
{user_input}
""".strip()

    interpreted = generate_json_with_ollama(prompt, ollama_config)
    if "error" in interpreted:
        return fallback

    task_spec = fallback
    task_spec["user_goal"] = interpreted.get("user_goal") or fallback["user_goal"]
    task_spec["action_types"] = _normalize_action_types(interpreted.get("action_types", fallback["action_types"]))
    task_spec["task_complexity"] = interpreted.get("task_complexity") if interpreted.get("task_complexity") in {"single_step", "multi_step"} else fallback["task_complexity"]
    task_spec["trigger_type"] = interpreted.get("trigger_type") if interpreted.get("trigger_type") in {"manual", "schedule", "event"} else fallback["trigger_type"]
    task_spec["trigger_details"] = str(interpreted.get("trigger_details", fallback["trigger_details"])).strip()
    task_spec["approval_required"] = bool(interpreted.get("approval_required", fallback["approval_required"]))
    task_spec["notes"] = interpreted.get("notes", "")
    task_spec["execution_preference"] = interpreted.get("execution_preference", fallback["execution_preference"])
    task_spec["specialization_tags"] = _normalize_tags(interpreted.get("specialization_tags", fallback["specialization_tags"]))
    task_spec["provided_inputs"] = {
        **fallback["provided_inputs"],
        **_normalize_provided_inputs(interpreted.get("provided_inputs", {})),
    }
    if _is_coding_request(user_input) and "coding" not in task_spec["specialization_tags"]:
        task_spec["specialization_tags"].append("coding")
    if any(tag in task_spec["specialization_tags"] for tag in ["linkedin", "job_application", "browser_automation"]):
        task_spec["action_types"] = ["execute_workflow"]
    if not any(keyword in user_input.lower() for keyword in ["send", "mail", "email", "message", "notify", "contact"]):
        task_spec["action_types"] = [action for action in task_spec["action_types"] if action != "communicate"] or task_spec["action_types"]
    if "coding" in task_spec["specialization_tags"] and any(phrase in user_input.lower() for phrase in ["help with", "learn", "teach me", "explain", "programming"]):
        task_spec["action_types"] = ["answer"]

    task_spec["field_definitions"] = _normalize_field_definitions(
        interpreted.get("field_definitions", []),
        action_types=task_spec["action_types"],
        specialization_tags=task_spec["specialization_tags"],
    )
    task_spec["required_inputs"] = _derive_required_inputs(
        task_spec["action_types"],
        task_spec["specialization_tags"],
        file_path,
        interpreted_required_inputs=interpreted.get("required_inputs", []),
        field_definitions=task_spec["field_definitions"],
    )
    extracted_values = _extract_field_values_from_prompt(user_input, task_spec["field_definitions"], ollama_config)
    if extracted_values:
        task_spec["provided_inputs"].update(extracted_values)
    task_spec["missing_inputs"] = _derive_missing_inputs(task_spec["required_inputs"], task_spec["provided_inputs"])
    task_spec["needs_external_tools"] = _derive_external_need(task_spec["action_types"])
    task_spec["external_tool_hints"] = _derive_external_tool_hints(task_spec["action_types"], task_spec["specialization_tags"])
    if not task_spec.get("trigger_type"):
        task_spec["trigger_type"] = fallback["trigger_type"]
    if task_spec.get("trigger_type") == "manual" and not task_spec.get("trigger_details"):
        task_spec["trigger_details"] = ""
    return task_spec


def _derive_required_inputs(
    action_types: List[str],
    specialization_tags: List[str],
    file_path: str | None,
    interpreted_required_inputs: List[str] | None = None,
    field_definitions: List[Dict[str, Any]] | None = None,
) -> List[str]:
    if field_definitions:
        required_from_fields = [field["name"] for field in field_definitions if field.get("required")]
        if required_from_fields:
            return list(dict.fromkeys(required_from_fields))

    if interpreted_required_inputs:
        cleaned = [_normalize_input_name(item) for item in interpreted_required_inputs if _normalize_input_name(item)]
        if cleaned:
            return list(dict.fromkeys(cleaned))

    required_inputs: List[str] = []
    if "communicate" in action_types:
        required_inputs.extend(["recipient", "message_body"])
    if "execute_workflow" in action_types and any(tag in specialization_tags for tag in ["linkedin", "job_application", "browser_automation"]):
        required_inputs.extend(["linkedin_email", "linkedin_password", "target_keywords"])
    if "analyze" in action_types and file_path:
        required_inputs.append("input_text")
    if any(action in action_types for action in ["answer", "generate", "analyze", "transform", "execute_workflow"]):
        required_inputs.append("input_text")
    return list(dict.fromkeys(required_inputs))


def _derive_missing_inputs(required_inputs: List[str], provided_inputs: Dict[str, str]) -> List[str]:
    return [name for name in required_inputs if not provided_inputs.get(name)]


def _derive_external_need(action_types: List[str]) -> bool:
    return any(action in action_types for action in ["communicate", "execute_workflow"])


def _derive_external_tool_hints(action_types: List[str], specialization_tags: List[str]) -> List[str]:
    hints: List[str] = []
    if "communicate" in action_types:
        hints.append("smtp")
    if "execute_workflow" in action_types:
        hints.append("external_api_or_service")
    if any(tag in specialization_tags for tag in ["linkedin", "job_application", "browser_automation"]):
        hints.append("browser_automation")
    if "coding" in specialization_tags:
        hints.append("local_llm")
    return hints


def _derive_trigger(lowered_input: str) -> tuple[str, str]:
    schedule_markers = ["every ", "daily", "weekly", "monthly", "each ", "every day", "every week", "every month"]
    event_markers = ["when ", "whenever ", "on new ", "on upload", "on receive", "when a "]

    if any(marker in lowered_input for marker in schedule_markers):
        return "schedule", lowered_input.strip()
    if any(marker in lowered_input for marker in event_markers):
        return "event", lowered_input.strip()
    return "manual", ""


def _derive_approval_requirement(action_types: List[str]) -> bool:
    return any(action in action_types for action in ["communicate", "execute_workflow"])


def _normalize_field_definitions(
    field_definitions: List[Dict[str, Any]],
    action_types: List[str] | None = None,
    specialization_tags: List[str] | None = None,
) -> List[Dict[str, Any]]:
    action_types = action_types or []
    specialization_tags = specialization_tags or []
    normalized: List[Dict[str, Any]] = []
    allowed_types = {"text", "textarea", "email", "password", "file", "date", "number"}
    for field in field_definitions:
        name = _normalize_input_name(field.get("name", ""))
        if not name:
            continue
        field_type = str(field.get("type", "text")).strip().lower()
        if field_type not in allowed_types:
            field_type = "text"
        normalized.append(
            {
                "name": name,
                "type": field_type,
                "label": str(field.get("label", name.replace("_", " ").title())).strip(),
                "placeholder": str(field.get("placeholder", f"Enter {name.replace('_', ' ')}")).strip(),
                "required": bool(field.get("required", True)),
            }
        )

    if "communicate" not in action_types:
        normalized = [
            field
            for field in normalized
            if field["name"] not in {"recipient", "message_body", "subject"}
        ]

    if (
        "execute_workflow" in action_types
        and any(tag in specialization_tags for tag in ["movie_booking", "cinema"])
        and not any(field["name"] in {"movie_name", "city", "show_date"} for field in normalized)
    ):
        normalized = [
            {
                "name": "movie_name",
                "type": "text",
                "label": "Movie name",
                "placeholder": "Which movie should I book?",
                "required": True,
            },
            {
                "name": "city",
                "type": "text",
                "label": "City or area",
                "placeholder": "Where should I look for shows?",
                "required": True,
            },
            {
                "name": "show_date",
                "type": "date",
                "label": "Show date",
                "placeholder": "",
                "required": True,
            },
            {
                "name": "show_time",
                "type": "text",
                "label": "Preferred time",
                "placeholder": "Morning, evening, or a specific time",
                "required": False,
            },
            {
                "name": "ticket_count",
                "type": "number",
                "label": "Number of tickets",
                "placeholder": "How many tickets do you need?",
                "required": True,
            },
            {
                "name": "theater",
                "type": "text",
                "label": "Preferred theater",
                "placeholder": "Optional cinema or mall",
                "required": False,
            },
            {
                "name": "seat_preference",
                "type": "text",
                "label": "Seat preference",
                "placeholder": "Optional seat or section preference",
                "required": False,
            },
        ]

    if (
        "execute_workflow" in action_types
        and not any(tag in specialization_tags for tag in ["movie_booking", "cinema"])
        and any(tag in specialization_tags for tag in ["booking", "ticketing", "transportation"])
        and not any(field["name"] in {"destination", "travel_date", "origin"} for field in normalized)
    ):
        normalized = [
            {
                "name": "input_text",
                "type": "textarea",
                "label": "Booking details",
                "placeholder": "Describe the trip, ticket type, and any preferences",
                "required": True,
            },
            {
                "name": "origin",
                "type": "text",
                "label": "From",
                "placeholder": "Starting place or station",
                "required": False,
            },
            {
                "name": "destination",
                "type": "text",
                "label": "To",
                "placeholder": "Destination place or station",
                "required": False,
            },
            {
                "name": "travel_date",
                "type": "date",
                "label": "Travel date",
                "placeholder": "",
                "required": False,
            },
            {
                "name": "passenger_count",
                "type": "number",
                "label": "Passengers",
                "placeholder": "How many passengers",
                "required": False,
            },
        ]
    return normalized
