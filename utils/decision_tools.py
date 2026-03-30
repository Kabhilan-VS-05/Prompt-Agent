from typing import Any, Dict

from utils.ollama_client import generate_json_with_ollama


def recommend_best_option(user_input: str, ollama_config: Dict[str, str]) -> Dict[str, Any]:
    prompt = f"""
You are a decision and recommendation agent.
Return valid JSON only.

Schema:
{{
  "status": "ready or needs_clarification",
  "agent_type": "decision_recommendation",
  "title": "",
  "goal": "",
  "decision_context": "",
  "decision_criteria": ["criterion 1"],
  "options": [
    {{
      "name": "",
      "summary": "",
      "pros": ["pro 1"],
      "cons": ["con 1"],
      "score": 0
    }}
  ],
  "recommended_option": {{
    "name": "",
    "reason": ""
  }},
  "risks": ["risk 1"],
  "next_actions": ["action 1"],
  "tools_required": ["tool 1"],
  "clarifying_questions": ["question 1"]
}}

Rules:
- Use score from 0 to 10.
- Infer reasonable options when possible.
- If the request is incomplete, use "needs_clarification".
- Keep output strictly valid JSON.

User request:
"{user_input}"
""".strip()

    payload = generate_json_with_ollama(prompt, ollama_config)
    if "options" in payload:
        normalized = []
        for option in payload.get("options", []):
            normalized.append(
                {
                    "name": option.get("name", ""),
                    "summary": option.get("summary", ""),
                    "pros": option.get("pros", []),
                    "cons": option.get("cons", []),
                    "score": option.get("score", 0),
                }
            )
        payload["options"] = normalized
    return payload


def rank_items(user_input: str, ollama_config: Dict[str, str]) -> Dict[str, Any]:
    prompt = f"""
Rank the options in the user request and return valid JSON only.

Schema:
{{
  "ranked_items": [
    {{
      "name": "",
      "rank": 1,
      "reason": ""
    }}
  ]
}}

User request:
"{user_input}"
""".strip()
    return generate_json_with_ollama(prompt, ollama_config)
