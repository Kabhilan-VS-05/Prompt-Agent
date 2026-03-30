from __future__ import annotations

import re
from typing import Any, Dict, List


STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "that",
    "this",
    "into",
    "your",
    "their",
    "agent",
    "help",
    "build",
    "create",
    "develop",
    "about",
}


def build_agent_topics(agent: Dict[str, Any]) -> List[str]:
    topics: List[str] = []

    for tag in agent.get("task_spec", {}).get("specialization_tags", []):
        candidate = str(tag).replace("_", " ").strip()
        if candidate and candidate not in topics:
            topics.append(candidate)

    for document in agent.get("documents", []):
        title = str(document.get("title", "")).strip()
        if title and title not in topics:
            topics.append(title)

    for source in [agent.get("goal", ""), agent.get("name", "")]:
        for token in re.findall(r"[a-zA-Z0-9_+]+", source.lower()):
            if len(token) <= 2 or token in STOPWORDS:
                continue
            candidate = token.replace("_", " ").strip()
            if candidate and candidate not in topics:
                topics.append(candidate)

    return topics[:12]
