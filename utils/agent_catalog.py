import json
from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Dict, List


DATA_DIR = Path("data")
CATALOG_PATH = DATA_DIR / "agent_catalog.json"


def _ensure_catalog() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    if not CATALOG_PATH.exists():
        CATALOG_PATH.write_text("[]", encoding="utf-8")


def load_agents() -> List[Dict[str, Any]]:
    _ensure_catalog()
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def save_agents(agents: List[Dict[str, Any]]) -> None:
    _ensure_catalog()
    CATALOG_PATH.write_text(json.dumps(agents, indent=2), encoding="utf-8")


def get_agent(agent_id: str) -> Dict[str, Any] | None:
    for agent in load_agents():
        if agent.get("id") == agent_id:
            return agent
    return None


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def add_agent(agent: Dict[str, Any]) -> Dict[str, Any]:
    agents = load_agents()
    agent.setdefault("deployment_status", "draft")
    agent.setdefault("documents", [])
    agent.setdefault("created_at", _utc_now())
    agent["updated_at"] = _utc_now()
    agents.append(agent)
    save_agents(agents)
    return agent


def update_agent(agent_id: str, updates: Dict[str, Any]) -> Dict[str, Any] | None:
    agents = load_agents()
    for index, agent in enumerate(agents):
        if agent.get("id") != agent_id:
            continue
        merged = {**agent, **updates}
        merged["updated_at"] = _utc_now()
        agents[index] = merged
        save_agents(agents)
        return merged
    return None


def set_agent_deployment_status(agent_id: str, deployment_status: str) -> Dict[str, Any] | None:
    return update_agent(agent_id, {"deployment_status": deployment_status})


def attach_agent_document(agent_id: str, document: Dict[str, Any]) -> Dict[str, Any] | None:
    agents = load_agents()
    for index, agent in enumerate(agents):
        if agent.get("id") != agent_id:
            continue
        documents = list(agent.get("documents", []))
        documents.append(document)
        agent["documents"] = documents
        agent["updated_at"] = _utc_now()
        agents[index] = agent
        save_agents(agents)
        return agent
    return None


def delete_agent(agent_id: str) -> bool:
    agents = load_agents()
    filtered_agents = [agent for agent in agents if agent.get("id") != agent_id]
    if len(filtered_agents) == len(agents):
        return False
    save_agents(filtered_agents)
    return True
