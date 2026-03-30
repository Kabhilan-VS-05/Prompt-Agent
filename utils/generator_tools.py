from typing import Any, Dict

from utils.ollama_client import generate_text_with_ollama


def _build_agent_scope_prompt(agent_profile: Dict[str, Any] | None = None) -> str:
    if not agent_profile:
        return ""

    goal = agent_profile.get("goal", "")
    primary_action = agent_profile.get("primary_action", "")
    tools = ", ".join(agent_profile.get("tools", []))
    documents = ", ".join(doc.get("title", "") for doc in agent_profile.get("documents", []))

    scope_lines = ["You are chatting as a specific saved custom AI agent."]
    if goal:
        scope_lines.append(f"Agent goal: {goal}")
    if primary_action:
        scope_lines.append(f"Primary action: {primary_action}")
    if tools:
        scope_lines.append(f"Available tools: {tools}")
    if documents:
        scope_lines.append(f"Attached knowledge: {documents}")
    scope_lines.append("Prefer staying within this agent's purpose and data when answering.")
    return "\n".join(scope_lines) + "\n\n"


def general_llm_response(user_input: str, ollama_config: Dict[str, str], agent_profile: Dict[str, Any] | None = None) -> str:
    prompt = f"{_build_agent_scope_prompt(agent_profile)}Answer the user's request clearly, accurately, and directly:\n{user_input}"
    return generate_text_with_ollama(prompt, ollama_config)


def generate_code(user_input: str, ollama_config: Dict[str, str], agent_profile: Dict[str, Any] | None = None) -> str:
    prompt = f"{_build_agent_scope_prompt(agent_profile)}Generate correct and clear code for this request. Include brief explanation only if useful:\n{user_input}"
    return generate_text_with_ollama(prompt, ollama_config)


def explain_code(user_input: str, ollama_config: Dict[str, str], agent_profile: Dict[str, Any] | None = None) -> str:
    prompt = f"{_build_agent_scope_prompt(agent_profile)}Explain this code or programming concept clearly for the user:\n{user_input}"
    return generate_text_with_ollama(prompt, ollama_config)


def correct_code(user_input: str, ollama_config: Dict[str, str], agent_profile: Dict[str, Any] | None = None) -> str:
    prompt = (
        _build_agent_scope_prompt(agent_profile) +
        "You are correcting code for the user.\n"
        "Focus only on the code or coding issue provided.\n"
        "Return the corrected code first, then a very short explanation.\n"
        "Do not replace the task with an unrelated example.\n\n"
        f"User request:\n{user_input}"
    )
    return generate_text_with_ollama(prompt, ollama_config)


def generate_email(user_input: str, ollama_config: Dict[str, str], agent_profile: Dict[str, Any] | None = None) -> str:
    prompt = f"{_build_agent_scope_prompt(agent_profile)}Write a professional email based on this request:\n{user_input}"
    return generate_text_with_ollama(prompt, ollama_config)


def rewrite_text(user_input: str, ollama_config: Dict[str, str], agent_profile: Dict[str, Any] | None = None) -> str:
    prompt = f"{_build_agent_scope_prompt(agent_profile)}Rewrite the following text for clarity and professionalism:\n{user_input}"
    return generate_text_with_ollama(prompt, ollama_config)


def generate_reply(user_input: str, ollama_config: Dict[str, str], agent_profile: Dict[str, Any] | None = None) -> str:
    prompt = f"{_build_agent_scope_prompt(agent_profile)}Generate a helpful reply to this message:\n{user_input}"
    return generate_text_with_ollama(prompt, ollama_config)


def answer_question(user_input: str, ollama_config: Dict[str, str], agent_profile: Dict[str, Any] | None = None) -> str:
    prompt = f"{_build_agent_scope_prompt(agent_profile)}Answer this user question clearly and helpfully:\n{user_input}"
    return generate_text_with_ollama(prompt, ollama_config)


def generate_status_update(user_input: str, ollama_config: Dict[str, str], agent_profile: Dict[str, Any] | None = None) -> str:
    prompt = f"{_build_agent_scope_prompt(agent_profile)}Create a concise status update from this request:\n{user_input}"
    return generate_text_with_ollama(prompt, ollama_config)
