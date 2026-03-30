import uuid
import re
from typing import Any, Dict, List

from utils.memory_store import clear_conversation_state, load_chat_history, load_conversation_state, save_chat_message, save_conversation_state
from utils.ollama_client import generate_text_with_ollama
from utils.prompt_parser import parse_user_prompt
from utils.request_handler import handle_request
from utils.response_formatter import build_clarification_message
from utils.agent_fields import merge_task_inputs_into_task_spec
from utils.task_interpreter import interpret_user_request


def create_session_id() -> str:
    return str(uuid.uuid4())[:8]


def _history_to_text(history: List[Dict[str, Any]]) -> str:
    if not history:
        return "No prior conversation."
    lines = []
    for item in history[-8:]:
        lines.append(f"{item.get('role', 'user').upper()}: {item.get('content', '')}")
    return "\n".join(lines)


def _tokenize(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-zA-Z0-9_+]+", text.lower()) if len(token) > 2}


def _is_on_agent_topic(user_message: str, agent_context: Dict[str, Any] | None) -> bool:
    if not agent_context:
        return True

    scope_parts = [
        agent_context.get("goal", ""),
        agent_context.get("primary_action", ""),
        " ".join(agent_context.get("tools", [])),
        " ".join(doc.get("title", "") for doc in agent_context.get("documents", [])),
    ]
    scope_tokens = set()
    for part in scope_parts:
        scope_tokens.update(_tokenize(part))

    if not scope_tokens:
        return True

    message_tokens = _tokenize(user_message)
    if not message_tokens:
        return True

    return bool(scope_tokens.intersection(message_tokens))


def plan_conversation_turn(
    session_id: str,
    user_message: str,
    ollama_config: Dict[str, str],
    file_path: str | None = None,
    real_execution: bool = False,
) -> Dict[str, Any]:
    task_spec = interpret_user_request(user_message, ollama_config, file_path=file_path)
    return {
        "mode": "execute_task",
        "task_spec": task_spec,
        "refined_input": user_message.strip(),
        "should_use_memory": True,
        "needs_clarification": bool(task_spec.get("missing_inputs")),
        "clarifying_question": build_clarification_message(task_spec.get("missing_inputs", [])),
        "reason": "generic_task_interpretation",
    }


def _looks_like_new_task(user_message: str) -> bool:
    lowered = user_message.lower().strip()
    starters = [
        "send ",
        "email ",
        "message ",
        "summarize ",
        "analyze ",
        "generate ",
        "create ",
        "book ",
        "fix ",
        "explain ",
        "write ",
    ]
    return any(lowered.startswith(starter) for starter in starters)


def _extract_recipient_candidate(parsed: Dict[str, str], user_message: str) -> str:
    explicit_recipient = parsed.get("recipient", "").strip()
    if explicit_recipient:
        return explicit_recipient

    cleaned = parsed.get("cleaned_input", "").strip()
    if not cleaned:
        return ""

    if cleaned.startswith("@"):
        return cleaned

    word_count = len(cleaned.split())
    if word_count <= 3 and not any(mark in cleaned for mark in [".", "!", "?", ":", ";"]):
        return cleaned
    return ""


def _merge_follow_up_into_task_spec(task_spec: Dict[str, Any], user_message: str, file_path: str | None = None) -> Dict[str, Any]:
    merged_spec = {
        **task_spec,
        "provided_inputs": dict(task_spec.get("provided_inputs", {})),
        "missing_inputs": list(task_spec.get("missing_inputs", [])),
    }
    parsed = parse_user_prompt(user_input=user_message, file_path=file_path)
    missing_inputs = list(merged_spec.get("missing_inputs", []))

    recipient_missing = "recipient" in missing_inputs
    message_missing = "message_body" in missing_inputs
    recipient_candidate = _extract_recipient_candidate(parsed, user_message) if recipient_missing else ""

    if recipient_missing:
        recipient_value = recipient_candidate
        if recipient_value:
            merged_spec["provided_inputs"]["recipient"] = recipient_value

    if message_missing:
        body_value = parsed.get("message_body", "").strip()
        # If recipient is already known, treat plain follow-up text as the message body.
        if not body_value and user_message.strip() and not recipient_missing:
            body_value = parsed.get("cleaned_input", "").strip()
        elif not body_value and user_message.strip() and not recipient_candidate:
            body_value = parsed.get("cleaned_input", "").strip()
        if body_value:
            merged_spec["provided_inputs"]["message_body"] = body_value

    if "subject" in missing_inputs:
        subject_value = parsed.get("subject", "").strip()
        if subject_value:
            merged_spec["provided_inputs"]["subject"] = subject_value

    merged_spec["missing_inputs"] = [
        field_name
        for field_name in merged_spec.get("required_inputs", [])
        if not merged_spec["provided_inputs"].get(field_name)
    ]
    return merged_spec


def _load_pending_or_new_plan(
    session_id: str,
    user_message: str,
    ollama_config: Dict[str, str],
    file_path: str | None = None,
    real_execution: bool = False,
) -> Dict[str, Any]:
    pending_state = load_conversation_state(session_id)
    if pending_state and not _looks_like_new_task(user_message):
        updated_task_spec = _merge_follow_up_into_task_spec(pending_state.get("task_spec", {}), user_message, file_path=file_path)
        return {
            "mode": "execute_task",
            "task_spec": updated_task_spec,
            "refined_input": pending_state.get("original_user_input", user_message.strip()),
            "should_use_memory": True,
            "needs_clarification": bool(updated_task_spec.get("missing_inputs")),
            "clarifying_question": build_clarification_message(updated_task_spec.get("missing_inputs", [])),
            "reason": "continue_pending_task",
        }
    return plan_conversation_turn(session_id, user_message, ollama_config, file_path=file_path, real_execution=real_execution)


def generate_chat_response(session_id: str, user_message: str, ollama_config: Dict[str, str]) -> str:
    history = load_chat_history(session_id)
    prompt = f"""
You are a helpful conversational AI agent running locally with Ollama.
Respond naturally and concisely.
If the user is discussing the project, stay practical and technical.

Conversation history:
{_history_to_text(history)}

User:
{user_message}
""".strip()
    return generate_text_with_ollama(prompt, ollama_config)


def summarize_execution_for_chat(
    session_id: str,
    user_message: str,
    result_payload: Dict[str, Any],
    ollama_config: Dict[str, str],
) -> str:
    deterministic_reply = _build_deterministic_execution_reply(result_payload)
    if deterministic_reply:
        return deterministic_reply

    history = load_chat_history(session_id)
    import json
    prompt = f"""
You are a local AI agent assistant.
Summarize the task execution or policy result for the user in a conversational way.
Be precise. Mention missing inputs, unsupported actions, external-service limitations, or simulation clearly.

Conversation history:
{_history_to_text(history)}

User request:
{user_message}

Result JSON:
{json.dumps(result_payload, indent=2)}
""".strip()
    return generate_text_with_ollama(prompt, ollama_config)


def _build_deterministic_execution_reply(result_payload: Dict[str, Any]) -> str:
    results = result_payload.get("results", [])
    if not results:
        return ""

    first = results[0]
    tool_name = first.get("tool", "")
    status = first.get("status", "")

    if tool_name == "send_email_action":
        if status == "sent":
            return f"Done. I sent the email from {first.get('from', 'the configured sender')} to {first.get('to', 'the recipient')}."
        if status == "dry_run":
            return f"I prepared the email to {first.get('to', 'the recipient')}. Real sending is not configured yet."
        if status == "error":
            return first.get("error", "I could not complete the email task.")

    if tool_name in {"general_llm_response", "generate_code", "explain_code", "correct_code"}:
        return first.get("content", "")

    if tool_name == "summarize_text":
        return first.get("summary", "")

    if tool_name == "extract_key_points":
        result = first.get("result", {})
        if isinstance(result, dict) and result.get("key_points"):
            return "Key points:\n- " + "\n- ".join(result["key_points"])
        return str(result)

    if tool_name == "answer_from_context":
        return first.get("result", "")

    if tool_name in {"browser_assisted_workflow_action", "browser_apply_linkedin_action"}:
        note = first.get("note", "")
        target_site = first.get("target_site", "the browser workflow")
        if status == "dry_run":
            return f"I prepared a guided browser workflow for {target_site}. {note}".strip()
        if status == "browser_opened":
            return f"I opened the browser for {target_site}. {note}".strip()
        if status == "browser_setup_required":
            return note or "Browser automation needs Playwright to be installed first."
        if status == "error":
            return first.get("error", "I could not start the browser workflow.")

    if "result" in first and isinstance(first["result"], str):
        return first["result"]
    if "message" in first and isinstance(first["message"], str):
        return first["message"]
    return ""


def build_agent_scoped_reply(
    session_id: str,
    user_message: str,
    agent_context: Dict[str, Any] | None,
    ollama_config: Dict[str, str],
    off_topic: bool,
) -> str:
    history = load_chat_history(session_id)
    goal = (agent_context or {}).get("goal", "")
    primary_action = (agent_context or {}).get("primary_action", "")
    documents = ", ".join(doc.get("title", "") for doc in (agent_context or {}).get("documents", []))
    prompt = f"""
You are replying as a saved custom AI agent.
Stay grounded in this agent's purpose first.
If the user is slightly outside the agent's main purpose, answer briefly and naturally anyway.

Agent goal: {goal}
Primary action: {primary_action}
Attached knowledge: {documents}
Off-topic warning needed: {"yes" if off_topic else "no"}

Conversation history:
{_history_to_text(history)}

User:
{user_message}
""".strip()
    base_reply = generate_text_with_ollama(prompt, ollama_config)
    if off_topic:
        return f"This is a little outside this agent's main job, but here's the answer: {base_reply}".strip()
    return base_reply


def handle_conversation_turn(
    session_id: str,
    user_message: str,
    ollama_config: Dict[str, str],
    file_path: str | None = None,
    real_execution: bool = False,
    agent_context: Dict[str, Any] | None = None,
    task_inputs: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    save_chat_message(session_id, "user", user_message, {"file_path": file_path or ""})
    if user_message.strip().lower() in {"cancel", "cancel task", "start over", "reset"}:
        clear_conversation_state(session_id)
        reply = "Okay. I cleared the unfinished task. Tell me what you want to do next."
        save_chat_message(session_id, "assistant", reply, {"mode": "reset"})
        return {"session_id": session_id, "mode": "chat", "reply": reply}

    plan = _load_pending_or_new_plan(session_id, user_message, ollama_config, file_path=file_path, real_execution=real_execution)
    off_topic = False
    if agent_context:
        plan["task_spec"]["agent_id"] = agent_context.get("id", "")
        plan["task_spec"]["knowledge_enabled"] = bool(agent_context.get("documents"))
        off_topic = not _is_on_agent_topic(user_message, agent_context)
    if task_inputs or file_path:
        plan["task_spec"] = merge_task_inputs_into_task_spec(plan.get("task_spec", {}), task_inputs=task_inputs, file_path=file_path)
        plan["needs_clarification"] = bool(plan["task_spec"].get("missing_inputs"))
        plan["clarifying_question"] = build_clarification_message(plan["task_spec"].get("missing_inputs", []))

    if plan.get("needs_clarification"):
        save_conversation_state(
            session_id,
            {
                "task_spec": plan.get("task_spec", {}),
                "original_user_input": plan.get("refined_input", user_message.strip()),
            },
        )
        reply = plan.get("clarifying_question") or "I need more details before I can continue."
        save_chat_message(session_id, "assistant", reply, {"mode": "clarification", "plan": plan})
        return {"session_id": session_id, "mode": "clarification", "plan": plan, "reply": reply}

    clear_conversation_state(session_id)

    if agent_context and plan.get("task_spec", {}).get("action_types") == ["answer"] and not plan.get("task_spec", {}).get("knowledge_enabled"):
        reply = build_agent_scoped_reply(
            session_id=session_id,
            user_message=user_message,
            agent_context=agent_context,
            ollama_config=ollama_config,
            off_topic=off_topic,
        )
        save_chat_message(session_id, "assistant", reply, {"mode": "chat", "plan": plan, "off_topic": off_topic})
        return {"session_id": session_id, "mode": "chat", "plan": plan, "reply": reply}

    request_result = handle_request(
        user_input=plan.get("refined_input", user_message),
        file_path=file_path,
        ollama_config=ollama_config,
        memory_enabled=bool(plan.get("should_use_memory", True)),
        real_execution=real_execution,
        task_spec=plan.get("task_spec"),
        agent_profile=agent_context,
    )
    if request_result["status"] != "executed":
        validation = request_result["validation"]
        if validation.get("policy_decision") == "ask_clarification":
            save_conversation_state(
                session_id,
                {
                    "task_spec": request_result["agent_config"].get("task_spec", plan.get("task_spec", {})),
                    "original_user_input": plan.get("refined_input", user_message.strip()),
                },
            )
            reply = build_clarification_message(validation.get("required_data", {}).get("missing_inputs", []))
        else:
            reply = validation.get("message") or summarize_execution_for_chat(session_id, user_message, validation, ollama_config)
        if validation.get("suggestion"):
            reply = f"{reply} {validation['suggestion']}".strip()
        save_chat_message(session_id, "assistant", reply, {"mode": "policy_or_validation_block", "plan": plan, "validation": validation})
        return {
            "session_id": session_id,
            "mode": "policy_or_validation_block",
            "plan": plan,
            "agent_config": request_result["agent_config"],
            "validation": validation,
            "reply": reply,
        }

    execution_result = request_result["execution_result"]
    reply = summarize_execution_for_chat(session_id, user_message, execution_result, ollama_config)
    if off_topic:
        reply = f"This is a little outside this agent's main job, but here's the result: {reply}"
    save_chat_message(session_id, "assistant", reply, {"mode": "task_result", "plan": plan, "task_spec": request_result["agent_config"].get("task_spec", {})})
    return {
        "session_id": session_id,
        "mode": "task_result",
        "plan": plan,
        "agent_config": request_result["agent_config"],
        "execution_result": execution_result,
        "reply": reply,
    }
