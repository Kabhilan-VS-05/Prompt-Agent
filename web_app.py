import argparse
import json
import uuid
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from werkzeug.utils import secure_filename

from utils.agent_builder import build_agent_config
from utils.agent_catalog import add_agent, attach_agent_document, delete_agent, get_agent, load_agents, set_agent_deployment_status, update_agent
from utils.agent_fields import build_runtime_fields
from utils.agent_summary import build_agent_readiness
from utils.agent_topics import build_agent_topics
from utils.conversation_agent import handle_conversation_turn
from utils.file_reader import extract_text_from_file
from utils.knowledge_tools import list_documents, store_document
from utils.memory_store import create_chat_thread, get_chat_thread, list_chat_threads, load_chat_history
from utils.ollama_client import resolve_ollama_config
from utils.response_formatter import format_chat_response
from utils.tool_settings import build_tool_settings_requirements


app = Flask(__name__, template_folder="templates", static_folder="static")
UPLOAD_DIR = Path("data") / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def _make_agent_preview(user_input: str, ollama_config: dict[str, str]) -> dict:
    agent_config = build_agent_config(
        user_input=user_input,
        ollama_config=ollama_config,
        memory_enabled=False,
        real_execution=False,
    )
    task_spec = agent_config.get("task_spec", {})
    execution_plan = agent_config.get("execution_plan", {})

    primary_action = task_spec.get("action_types", ["converse"])[0]
    preview = {
        "id": str(uuid.uuid4())[:8],
        "name": agent_config.get("title", "Untitled Agent"),
        "goal": agent_config.get("goal", ""),
        "primary_action": primary_action,
        "task_complexity": task_spec.get("task_complexity", "single_step"),
        "trigger_type": agent_config.get("trigger_type", "manual"),
        "trigger_details": agent_config.get("trigger_details", ""),
        "approval_required": agent_config.get("approval_required", False),
        "required_inputs": task_spec.get("required_inputs", []),
        "missing_inputs": task_spec.get("missing_inputs", []),
        "tools": execution_plan.get("selected_tools", []),
        "workflow_steps": agent_config.get("workflow_steps", []),
        "runtime_fields": [],
        "deployment_status": "draft",
        "documents": [],
        "email_settings": {},
        "tool_settings": [],
        "behavior": "supported" if agent_config.get("behavior_policy", {}).get("decision") == "execute" else agent_config.get("behavior_policy", {}).get("decision"),
        "readiness": {},
        "task_spec": task_spec,
    }
    preview["runtime_fields"] = build_runtime_fields(preview)
    preview["tool_settings"] = build_tool_settings_requirements(preview["tools"], agent_profile=preview)
    preview["readiness"] = build_agent_readiness(preview)
    preview["topics"] = build_agent_topics(preview)
    return preview


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/create-agent", methods=["POST"])
def create_agent():
    data = request.json or {}
    user_input = data.get("input", "").strip()
    if not user_input:
        return jsonify({"error": "No input provided"}), 400

    ollama_config = resolve_ollama_config()
    preview = _make_agent_preview(user_input, ollama_config)
    add_agent(preview)
    return jsonify({"agent": preview, "all_agents": load_agents()})


@app.route("/agents", methods=["GET"])
def get_agents():
    return jsonify(load_agents())


@app.route("/chat-threads", methods=["GET"])
def get_chat_threads():
    agent_id = request.args.get("agent_id", "").strip()
    return jsonify(list_chat_threads(agent_id=agent_id))


@app.route("/chat-threads", methods=["POST"])
def create_thread():
    data = request.json or {}
    agent_id = data.get("agent_id", "").strip()
    if not agent_id:
        return jsonify({"error": "Missing agent_id"}), 400
    title = data.get("title", "").strip() or None
    thread = create_chat_thread(agent_id=agent_id, title=title)
    return jsonify({"thread": thread, "threads": list_chat_threads(agent_id=agent_id)})


@app.route("/chat-history", methods=["GET"])
def get_chat_history():
    session_id = request.args.get("session_id", "").strip()
    if not session_id:
        return jsonify({"error": "Missing session_id"}), 400
    thread = get_chat_thread(session_id)
    if not thread:
        return jsonify({"error": "Chat thread not found"}), 404
    return jsonify({"thread": thread, "messages": load_chat_history(session_id, limit=50)})


@app.route("/deploy-agent", methods=["POST"])
def deploy_agent():
    data = request.json or {}
    agent_id = data.get("agent_id", "").strip()
    if not agent_id:
        return jsonify({"error": "Missing agent_id"}), 400

    agent = set_agent_deployment_status(agent_id, "deployed")
    if not agent:
        return jsonify({"error": "Agent not found"}), 404
    return jsonify({"agent": agent, "all_agents": load_agents()})


@app.route("/delete-agent", methods=["POST"])
def remove_agent():
    data = request.json or {}
    agent_id = data.get("agent_id", "").strip()
    if not agent_id:
        return jsonify({"error": "Missing agent_id"}), 400

    deleted = delete_agent(agent_id)
    if not deleted:
        return jsonify({"error": "Agent not found"}), 404
    return jsonify({"status": "deleted", "all_agents": load_agents()})


@app.route("/agent-tool-settings", methods=["POST"])
def save_agent_tool_settings():
    data = request.json or {}
    agent_id = data.get("agent_id", "").strip()
    setting_key = data.get("setting_key", "").strip()
    values = data.get("values") or {}

    if not agent_id:
        return jsonify({"error": "Missing agent_id"}), 400
    if not setting_key:
        return jsonify({"error": "Missing setting_key"}), 400

    agent = get_agent(agent_id)
    if not agent:
        return jsonify({"error": "Agent not found"}), 404

    updates = {}
    if setting_key == "email":
        sender_email = str(values.get("sender_email", "")).strip()
        app_password = str(values.get("app_password", "")).strip()
        if not sender_email:
            return jsonify({"error": "Missing sender_email"}), 400
        if not app_password:
            return jsonify({"error": "Missing app_password"}), 400
        updates["email_settings"] = {
            "sender_email": sender_email,
            "app_password": app_password,
        }
    else:
        return jsonify({"error": "Unsupported setting key"}), 400

    updated_agent = update_agent(agent_id, updates)
    if updated_agent:
        updated_agent["tool_settings"] = build_tool_settings_requirements(updated_agent.get("tools", []), agent_profile=updated_agent)
        updated_agent["readiness"] = build_agent_readiness(updated_agent)
        update_agent(agent_id, {"tool_settings": updated_agent["tool_settings"], "readiness": updated_agent["readiness"]})
        updated_agent = get_agent(agent_id)
    return jsonify({"status": "saved", "agent": updated_agent, "all_agents": load_agents()})


@app.route("/agent-documents", methods=["POST"])
def add_agent_document():
    data = request.json or {}
    agent_id = data.get("agent_id", "").strip()
    title = data.get("title", "").strip()
    content = data.get("content", "").strip()
    file_path = data.get("file_path", "").strip()

    if not agent_id:
        return jsonify({"error": "Missing agent_id"}), 400
    if not title:
        return jsonify({"error": "Missing title"}), 400
    if not content and not file_path:
        return jsonify({"error": "Missing content or file_path"}), 400

    agent = get_agent(agent_id)
    if not agent:
        return jsonify({"error": "Agent not found"}), 404

    if file_path and not content:
        content = extract_text_from_file(file_path)

    kb_result = store_document(title=title, content=content, agent_id=agent_id)
    updated_agent = attach_agent_document(
        agent_id,
        {
            "title": title,
            "source": file_path or "manual",
        },
    )
    if updated_agent:
        updated_agent["topics"] = build_agent_topics(updated_agent)
        update_agent(agent_id, {"topics": updated_agent["topics"]})
        updated_agent = get_agent(agent_id)
    return jsonify(
        {
            "status": "stored",
            "knowledge_result": kb_result,
            "agent": updated_agent,
            "documents": list_documents(agent_id=agent_id),
        }
    )


@app.route("/chat", methods=["POST"])
def chat():
    if request.content_type and "multipart/form-data" in request.content_type:
        agent = json.loads(request.form.get("agent", "{}"))
        message = request.form.get("message", "").strip()
        real_execution = str(request.form.get("real_execution", "false")).lower() == "true"
        task_inputs = json.loads(request.form.get("task_inputs", "{}"))
        session_id = request.form.get("session_id", "").strip()
        runtime_file = request.files.get("runtime_file")
    else:
        data = request.json or {}
        agent = data.get("agent") or {}
        message = data.get("message", "").strip()
        real_execution = bool(data.get("real_execution", False))
        task_inputs = data.get("task_inputs") or {}
        session_id = str(data.get("session_id", "")).strip()
        runtime_file = None

    if not agent:
        return jsonify({"error": "Missing agent"}), 400

    file_path = None
    if runtime_file and runtime_file.filename:
        safe_name = secure_filename(runtime_file.filename)
        file_path = str(UPLOAD_DIR / f"{uuid.uuid4().hex}_{safe_name}")
        runtime_file.save(file_path)

    if not message and not task_inputs and not file_path:
        return jsonify({"error": "Missing message or task inputs"}), 400
    if not message:
        message = agent.get("goal", "Run this agent task")

    if session_id and not get_chat_thread(session_id):
        session_id = ""

    if not session_id:
        thread = create_chat_thread(agent_id=agent.get("id", ""))
        session_id = thread["session_id"]

    ollama_config = resolve_ollama_config()
    result = handle_conversation_turn(
        session_id=session_id,
        user_message=message,
        ollama_config=ollama_config,
        file_path=file_path,
        real_execution=real_execution,
        agent_context=agent,
        task_inputs=task_inputs,
    )
    formatted = format_chat_response(result)
    formatted["thread"] = get_chat_thread(session_id)
    return jsonify(formatted)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Combined AI Agent Builder web app")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--debug", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    app.run(host=args.host, port=args.port, debug=args.debug)
