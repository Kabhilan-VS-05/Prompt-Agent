from typing import Any, Dict

from utils.action_tools import send_email_action
from utils.analysis_tools import extract_key_points, summarize_text
from utils.browser_tools import browser_apply_linkedin_action, browser_assisted_workflow_action
from utils.decision_tools import recommend_best_option
from utils.generator_tools import correct_code, explain_code, general_llm_response, generate_code
from utils.knowledge_tools import answer_from_context, retrieve_relevant_context
from utils.memory_store import load_memory, save_memory, save_run_log


def run_tool(tool_name: str, agent_config: Dict[str, Any], ollama_config: Dict[str, str]) -> Dict[str, Any]:
    input_text = agent_config["input_text"]
    agent_scope = agent_config.get("task_spec", {}).get("agent_id")
    agent_profile = agent_config.get("agent_profile", {})

    if tool_name == "send_email_action":
        return send_email_action(agent_config)
    if tool_name == "browser_apply_linkedin_action":
        return browser_apply_linkedin_action(agent_config)
    if tool_name == "browser_assisted_workflow_action":
        return browser_assisted_workflow_action(agent_config)
    if tool_name == "general_llm_response":
        return {"tool": tool_name, "content": general_llm_response(input_text, ollama_config, agent_profile=agent_profile)}
    if tool_name == "generate_code":
        return {"tool": tool_name, "content": generate_code(input_text, ollama_config, agent_profile=agent_profile)}
    if tool_name == "explain_code":
        return {"tool": tool_name, "content": explain_code(input_text, ollama_config, agent_profile=agent_profile)}
    if tool_name == "correct_code":
        return {"tool": tool_name, "content": correct_code(input_text, ollama_config, agent_profile=agent_profile)}
    if tool_name == "summarize_text":
        return {"tool": tool_name, "summary": summarize_text(input_text, ollama_config)}
    if tool_name == "extract_key_points":
        return {"tool": tool_name, "result": extract_key_points(input_text, ollama_config)}
    if tool_name == "recommend_best_option":
        return {"tool": tool_name, "result": recommend_best_option(input_text, ollama_config)}
    if tool_name == "retrieve_relevant_context":
        return {"tool": tool_name, "result": retrieve_relevant_context(input_text, agent_id=agent_scope)}
    if tool_name == "answer_from_context":
        context_result = retrieve_relevant_context(input_text, agent_id=agent_scope)
        return {
            "tool": tool_name,
            "result": answer_from_context(
                question=input_text,
                context_chunks=context_result.get("matches", []),
                ollama_config=ollama_config,
            ),
        }
    return {"tool": tool_name, "error": f"Unknown tool: {tool_name}"}


def execute_agent(agent_config: Dict[str, Any], ollama_config: Dict[str, str]) -> Dict[str, Any]:
    results = []
    memory_context = {}
    memory_key = agent_config.get("memory_key", agent_config["agent_id"])

    if agent_config.get("memory_enabled"):
        memory_context = load_memory(memory_key)

    for step in agent_config.get("execution_plan", {}).get("tool_plan", []):
        results.append(run_tool(step["tool_name"], agent_config, ollama_config))

    response = {
        "agent_id": agent_config["agent_id"],
        "title": agent_config["title"],
        "task_type": agent_config["task_type"],
        "goal": agent_config["goal"],
        "task_spec": agent_config.get("task_spec", {}),
        "behavior_policy": agent_config.get("behavior_policy", {}),
        "execution_plan": agent_config.get("execution_plan", {}),
        "required_data": agent_config.get("required_data", {}),
        "memory_context": memory_context,
        "workflow_steps": agent_config["workflow_steps"],
        "results": results,
    }

    if agent_config.get("memory_enabled"):
        save_memory(
            agent_id=memory_key,
            memory_entry={
                "goal": agent_config["goal"],
                "results": results,
            },
        )

    save_run_log(response)
    return response
