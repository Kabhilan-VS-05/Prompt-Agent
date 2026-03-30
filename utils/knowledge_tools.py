import json
from pathlib import Path
from typing import Dict, List

from utils.ollama_client import generate_text_with_ollama


DATA_DIR = Path("data")
KB_PATH = DATA_DIR / "knowledge_base.json"


def _ensure_kb() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    if not KB_PATH.exists():
        KB_PATH.write_text(json.dumps({"documents": []}, indent=2), encoding="utf-8")


def knowledge_base_has_documents(agent_id: str | None = None) -> bool:
    _ensure_kb()
    payload = json.loads(KB_PATH.read_text(encoding="utf-8"))
    documents = payload.get("documents", [])
    if agent_id:
        documents = [document for document in documents if document.get("agent_id") in {"", None, agent_id}]
    return bool(documents)


def store_document(title: str, content: str, agent_id: str | None = None) -> Dict[str, str]:
    _ensure_kb()
    payload = json.loads(KB_PATH.read_text(encoding="utf-8"))
    payload["documents"].append({"title": title, "content": content, "agent_id": agent_id or ""})
    KB_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {"status": "stored", "title": title, "agent_id": agent_id or ""}


def retrieve_relevant_context(query: str, limit: int = 3, agent_id: str | None = None) -> Dict[str, List[Dict[str, str]]]:
    _ensure_kb()
    payload = json.loads(KB_PATH.read_text(encoding="utf-8"))
    query_terms = {part.lower() for part in query.split() if part.strip()}
    scored = []

    for document in payload["documents"]:
        if agent_id and document.get("agent_id") not in {"", None, agent_id}:
            continue
        content = document["content"].lower()
        score = sum(1 for term in query_terms if term in content)
        if score:
            scored.append((score, document))

    scored.sort(key=lambda item: item[0], reverse=True)
    return {"matches": [item[1] for item in scored[:limit]]}


def list_documents(agent_id: str | None = None) -> List[Dict[str, str]]:
    _ensure_kb()
    payload = json.loads(KB_PATH.read_text(encoding="utf-8"))
    documents = payload.get("documents", [])
    if agent_id:
        documents = [document for document in documents if document.get("agent_id") in {"", None, agent_id}]
    return documents


def answer_from_context(question: str, context_chunks: List[Dict[str, str]], ollama_config: Dict[str, str]) -> str:
    context = "\n\n".join(
        f"Source: {chunk.get('title', 'Untitled')}\n{chunk.get('content', '')}" for chunk in context_chunks
    )
    prompt = f"""
Answer the question using only the provided context.
If the context partially answers the question, provide the best direct answer first and then mention the limitation briefly.
Do not ignore a usable policy statement just because the wording is not identical.

Question:
{question}

Context:
{context}
""".strip()
    return generate_text_with_ollama(prompt, ollama_config)
