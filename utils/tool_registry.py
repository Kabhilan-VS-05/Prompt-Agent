from __future__ import annotations

import os
from typing import Any, Dict, List

from utils.knowledge_tools import knowledge_base_has_documents
from utils.tool_settings import resolve_email_settings


TOOL_REGISTRY: Dict[str, Dict[str, Any]] = {
    "general_llm_response": {
        "description": "General-purpose internal LLM reasoning and answering",
        "supported_action_types": ["answer", "analyze"],
        "required_inputs": ["input_text"],
        "required_config": ["OLLAMA_MODEL", "OLLAMA_URL"],
        "can_execute": True,
        "can_generate_only": False,
        "supports_simulation": False,
        "requires_external_service": False,
        "internal_tool": True,
        "safety_level": "low",
    },
    "generate_code": {
        "description": "Generate code using the internal Ollama model",
        "supported_action_types": ["generate"],
        "required_inputs": ["input_text"],
        "required_config": ["OLLAMA_MODEL", "OLLAMA_URL"],
        "can_execute": True,
        "can_generate_only": False,
        "supports_simulation": False,
        "requires_external_service": False,
        "internal_tool": True,
        "specialization_tags": ["coding"],
        "safety_level": "low",
    },
    "explain_code": {
        "description": "Explain code or programming concepts using the internal Ollama model",
        "supported_action_types": ["answer", "analyze"],
        "required_inputs": ["input_text"],
        "required_config": ["OLLAMA_MODEL", "OLLAMA_URL"],
        "can_execute": True,
        "can_generate_only": False,
        "supports_simulation": False,
        "requires_external_service": False,
        "internal_tool": True,
        "specialization_tags": ["coding"],
        "safety_level": "low",
    },
    "correct_code": {
        "description": "Correct, fix, or refactor code using the internal Ollama model",
        "supported_action_types": ["transform"],
        "required_inputs": ["input_text"],
        "required_config": ["OLLAMA_MODEL", "OLLAMA_URL"],
        "can_execute": True,
        "can_generate_only": False,
        "supports_simulation": False,
        "requires_external_service": False,
        "internal_tool": True,
        "specialization_tags": ["coding"],
        "safety_level": "low",
    },
    "summarize_text": {
        "description": "Summarize provided text or file contents",
        "supported_action_types": ["analyze"],
        "required_inputs": ["input_text"],
        "required_config": ["OLLAMA_MODEL", "OLLAMA_URL"],
        "can_execute": True,
        "can_generate_only": False,
        "supports_simulation": False,
        "requires_external_service": False,
        "internal_tool": True,
        "safety_level": "low",
    },
    "extract_key_points": {
        "description": "Extract key points from provided text",
        "supported_action_types": ["analyze"],
        "required_inputs": ["input_text"],
        "required_config": ["OLLAMA_MODEL", "OLLAMA_URL"],
        "can_execute": True,
        "can_generate_only": False,
        "supports_simulation": False,
        "requires_external_service": False,
        "internal_tool": True,
        "safety_level": "low",
    },
    "recommend_best_option": {
        "description": "Recommend or rank options based on the prompt",
        "supported_action_types": ["analyze", "answer"],
        "required_inputs": ["input_text"],
        "required_config": ["OLLAMA_MODEL", "OLLAMA_URL"],
        "can_execute": True,
        "can_generate_only": False,
        "supports_simulation": False,
        "requires_external_service": False,
        "internal_tool": True,
        "safety_level": "medium",
    },
    "retrieve_relevant_context": {
        "description": "Retrieve relevant content from the local knowledge base",
        "supported_action_types": ["analyze", "answer"],
        "required_inputs": ["input_text"],
        "required_runtime_checks": ["knowledge_base_has_documents"],
        "can_execute": True,
        "can_generate_only": False,
        "supports_simulation": False,
        "requires_external_service": False,
        "internal_tool": True,
        "safety_level": "low",
    },
    "answer_from_context": {
        "description": "Answer a question using retrieved knowledge context",
        "supported_action_types": ["answer", "analyze"],
        "required_inputs": ["input_text"],
        "required_config": ["OLLAMA_MODEL", "OLLAMA_URL"],
        "required_runtime_checks": ["knowledge_base_has_documents"],
        "can_execute": True,
        "can_generate_only": False,
        "supports_simulation": False,
        "requires_external_service": False,
        "internal_tool": True,
        "safety_level": "low",
    },
    "send_email_action": {
        "description": "Send a message to an email address using SMTP",
        "supported_action_types": ["communicate"],
        "required_inputs": ["recipient", "message_body"],
        "input_constraints": {"recipient": "email"},
        "can_execute": True,
        "can_generate_only": False,
        "supports_simulation": True,
        "requires_external_service": True,
        "external_service": "smtp",
        "required_config_for_execution": ["SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "SMTP_SENDER"],
        "internal_tool": False,
        "safety_level": "high",
    },
    "browser_apply_linkedin_action": {
        "description": "Open LinkedIn job search in the browser and prepare a controlled application flow",
        "supported_action_types": ["execute_workflow"],
        "required_inputs": ["linkedin_email", "linkedin_password", "target_keywords"],
        "can_execute": True,
        "can_generate_only": False,
        "supports_simulation": True,
        "requires_external_service": False,
        "internal_tool": False,
        "specialization_tags": ["linkedin", "job_application", "browser_automation"],
        "safety_level": "high",
    },
    "browser_assisted_workflow_action": {
        "description": "Open a browser-assisted workflow for booking or other guided external tasks",
        "supported_action_types": ["execute_workflow"],
        "required_inputs": ["input_text"],
        "can_execute": True,
        "can_generate_only": False,
        "supports_simulation": True,
        "requires_external_service": False,
        "internal_tool": False,
        "specialization_tags": ["booking", "ticketing", "browser_automation"],
        "safety_level": "high",
    },
}


def list_tools() -> List[str]:
    return list(TOOL_REGISTRY)


def get_tool_definition(tool_name: str) -> Dict[str, Any]:
    return TOOL_REGISTRY.get(tool_name, {})


def get_tools_for_action_type(action_type: str) -> List[str]:
    return [
        tool_name
        for tool_name, definition in TOOL_REGISTRY.items()
        if action_type in definition.get("supported_action_types", [])
    ]


def build_tool_requirements(tool_names: List[str]) -> List[Dict[str, Any]]:
    requirements = []
    for tool_name in tool_names:
        definition = get_tool_definition(tool_name)
        requirements.append(
            {
                "tool_name": tool_name,
                "description": definition.get("description", ""),
                "supported_action_types": definition.get("supported_action_types", []),
                "required_inputs": definition.get("required_inputs", []),
                "required_config": definition.get("required_config", []),
                "required_config_for_execution": definition.get("required_config_for_execution", []),
                "required_runtime_checks": definition.get("required_runtime_checks", []),
                "can_execute": definition.get("can_execute", False),
                "can_generate_only": definition.get("can_generate_only", False),
                "supports_simulation": definition.get("supports_simulation", False),
                "requires_external_service": definition.get("requires_external_service", False),
                "external_service": definition.get("external_service", ""),
                "internal_tool": definition.get("internal_tool", False),
                "specialization_tags": definition.get("specialization_tags", []),
                "safety_level": definition.get("safety_level", "low"),
            }
        )
    return requirements


def build_tool_catalog_for_llm() -> List[Dict[str, Any]]:
    catalog = []
    for tool_name, definition in TOOL_REGISTRY.items():
        catalog.append(
            {
                "tool_name": tool_name,
                "description": definition.get("description", ""),
                "supported_action_types": definition.get("supported_action_types", []),
                "required_inputs": definition.get("required_inputs", []),
                "supports_simulation": definition.get("supports_simulation", False),
                "requires_external_service": definition.get("requires_external_service", False),
                "internal_tool": definition.get("internal_tool", False),
                "specialization_tags": definition.get("specialization_tags", []),
                "safety_level": definition.get("safety_level", "low"),
            }
        )
    return catalog


def validate_tool_execution_availability(tool_name: str, agent_profile: Dict[str, Any] | None = None) -> Dict[str, Any]:
    definition = get_tool_definition(tool_name)
    if tool_name == "send_email_action":
        email_settings = resolve_email_settings(agent_profile)
        missing_config = []
        required_mapping = {
            "SMTP_HOST": email_settings.get("smtp_host"),
            "SMTP_PORT": email_settings.get("smtp_port"),
            "SMTP_USER": email_settings.get("sender_email"),
            "SMTP_PASSWORD": email_settings.get("app_password"),
            "SMTP_SENDER": email_settings.get("sender_email"),
        }
        for config_name in definition.get("required_config_for_execution", []):
            if not required_mapping.get(config_name):
                missing_config.append(config_name)
        return {
            "tool_name": tool_name,
            "available_for_execution": not missing_config,
            "missing_config": missing_config,
            "external_service": definition.get("external_service", ""),
        }

    missing_config = []
    for config_name in definition.get("required_config_for_execution", []):
        if not os.getenv(config_name):
            missing_config.append(config_name)
    return {
        "tool_name": tool_name,
        "available_for_execution": not missing_config,
        "missing_config": missing_config,
        "external_service": definition.get("external_service", ""),
    }


def run_runtime_check(check_name: str) -> bool:
    if check_name == "knowledge_base_has_documents":
        return knowledge_base_has_documents()
    return True
