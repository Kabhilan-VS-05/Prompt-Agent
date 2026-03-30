import json
from pathlib import Path
from typing import Any, Dict, List
from datetime import datetime, timezone
import uuid


DATA_DIR = Path("data")
MEMORY_PATH = DATA_DIR / "memory_store.json"
RUNS_PATH = DATA_DIR / "run_logs.json"
CHAT_PATH = DATA_DIR / "chat_sessions.json"
STATE_PATH = DATA_DIR / "conversation_state.json"
THREADS_PATH = DATA_DIR / "chat_threads.json"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ensure_storage() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    if not MEMORY_PATH.exists():
        MEMORY_PATH.write_text("{}", encoding="utf-8")
    if not RUNS_PATH.exists():
        RUNS_PATH.write_text("[]", encoding="utf-8")
    if not CHAT_PATH.exists():
        CHAT_PATH.write_text("{}", encoding="utf-8")
    if not STATE_PATH.exists():
        STATE_PATH.write_text("{}", encoding="utf-8")
    if not THREADS_PATH.exists():
        THREADS_PATH.write_text("[]", encoding="utf-8")


def save_memory(agent_id: str, memory_entry: Dict[str, Any]) -> None:
    _ensure_storage()
    payload = json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
    payload.setdefault(agent_id, [])
    payload[agent_id].append(memory_entry)
    MEMORY_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_memory(agent_id: str) -> Dict[str, Any]:
    _ensure_storage()
    payload = json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
    return {"history": payload.get(agent_id, [])[-5:]}


def save_run_log(run_entry: Dict[str, Any]) -> None:
    _ensure_storage()
    payload = json.loads(RUNS_PATH.read_text(encoding="utf-8"))
    payload.append(run_entry)
    RUNS_PATH.write_text(json.dumps(payload[-50:], indent=2), encoding="utf-8")


def get_recent_runs(limit: int = 10) -> List[Dict[str, Any]]:
    _ensure_storage()
    payload = json.loads(RUNS_PATH.read_text(encoding="utf-8"))
    return payload[-limit:]


def save_chat_message(session_id: str, role: str, content: str, metadata: Dict[str, Any] | None = None) -> None:
    _ensure_storage()
    payload = json.loads(CHAT_PATH.read_text(encoding="utf-8"))
    payload.setdefault(session_id, [])
    payload[session_id].append(
        {
            "role": role,
            "content": content,
            "metadata": metadata or {},
        }
    )
    CHAT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    touch_chat_thread(session_id=session_id, last_message=content)


def load_chat_history(session_id: str, limit: int = 12) -> List[Dict[str, Any]]:
    _ensure_storage()
    payload = json.loads(CHAT_PATH.read_text(encoding="utf-8"))
    return payload.get(session_id, [])[-limit:]


def list_chat_sessions() -> Dict[str, int]:
    _ensure_storage()
    payload = json.loads(CHAT_PATH.read_text(encoding="utf-8"))
    return {session_id: len(messages) for session_id, messages in payload.items()}


def load_conversation_state(session_id: str) -> Dict[str, Any]:
    _ensure_storage()
    payload = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    return payload.get(session_id, {})


def save_conversation_state(session_id: str, state: Dict[str, Any]) -> None:
    _ensure_storage()
    payload = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    payload[session_id] = state
    STATE_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def clear_conversation_state(session_id: str) -> None:
    _ensure_storage()
    payload = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    if session_id in payload:
        del payload[session_id]
        STATE_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_chat_threads() -> List[Dict[str, Any]]:
    _ensure_storage()
    return json.loads(THREADS_PATH.read_text(encoding="utf-8"))


def save_chat_threads(threads: List[Dict[str, Any]]) -> None:
    _ensure_storage()
    THREADS_PATH.write_text(json.dumps(threads, indent=2), encoding="utf-8")


def create_chat_thread(agent_id: str | None = None, title: str | None = None) -> Dict[str, Any]:
    threads = load_chat_threads()
    session_id = str(uuid.uuid4())[:8]
    thread = {
        "session_id": session_id,
        "agent_id": agent_id or "",
        "title": title or "New chat",
        "created_at": _utc_now(),
        "updated_at": _utc_now(),
        "last_message": "",
        "message_count": 0,
    }
    threads.append(thread)
    save_chat_threads(threads)
    return thread


def get_chat_thread(session_id: str) -> Dict[str, Any] | None:
    for thread in load_chat_threads():
        if thread.get("session_id") == session_id:
            return thread
    return None


def touch_chat_thread(session_id: str, last_message: str | None = None) -> Dict[str, Any] | None:
    threads = load_chat_threads()
    sessions = json.loads(CHAT_PATH.read_text(encoding="utf-8")) if CHAT_PATH.exists() else {}
    message_count = len(sessions.get(session_id, []))
    for index, thread in enumerate(threads):
        if thread.get("session_id") != session_id:
            continue
        updated = dict(thread)
        updated["updated_at"] = _utc_now()
        updated["message_count"] = message_count
        if last_message is not None:
            updated["last_message"] = last_message[:160]
            if updated.get("title") == "New chat" and last_message.strip():
                updated["title"] = last_message.strip()[:60]
        threads[index] = updated
        save_chat_threads(threads)
        return updated
    return None


def list_chat_threads(agent_id: str | None = None) -> List[Dict[str, Any]]:
    threads = load_chat_threads()
    if agent_id is not None:
        threads = [thread for thread in threads if thread.get("agent_id", "") == (agent_id or "")]
    threads.sort(key=lambda item: item.get("updated_at", ""), reverse=True)
    return threads
