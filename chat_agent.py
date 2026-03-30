import argparse
import json

from utils.conversation_agent import create_session_id, handle_conversation_turn
from utils.file_reader import extract_text_from_file
from utils.knowledge_tools import store_document
from utils.memory_store import list_chat_sessions, load_chat_history
from utils.ollama_client import resolve_ollama_config
from utils.response_formatter import format_chat_response


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Conversational AI agent using Ollama")
    parser.add_argument("--message", default=None, help="Single-turn message for the chat agent")
    parser.add_argument("--session", default=None, help="Session id to reuse")
    parser.add_argument("--file", dest="file_path", default=None, help="Optional file for the turn")
    parser.add_argument("--model", default=None, help="Ollama model name")
    parser.add_argument("--base-url", dest="base_url", default=None, help="Ollama base URL")
    parser.add_argument("--real-execution", action="store_true", help="Enable real execution for tools that support it")
    parser.add_argument("--show-history", action="store_true", help="Show chat history for the session and exit")
    parser.add_argument("--list-sessions", action="store_true", help="List known chat sessions and exit")
    parser.add_argument("--debug", action="store_true", help="Show full internal JSON instead of concise output")
    return parser.parse_args()


def _print_help() -> None:
    print("/help              Show commands")
    print("/exit              Exit chat")
    print("/history           Show current session history")
    print("/sessions          List saved sessions")
    print("/store <file> [title]  Store a document in the knowledge base")
    print("/real on|off       Toggle real tool execution")
    print("/file <path>       Attach a file for the next turn")


def _interactive_loop(session_id: str, ollama_config: dict[str, str], real_execution: bool) -> None:
    current_file = None
    print(f"Session: {session_id}")
    print("Type /help for commands.")

    while True:
        user_input = input("You: ").strip()
        if not user_input:
            continue
        if user_input == "/exit":
            break
        if user_input == "/help":
            _print_help()
            continue
        if user_input == "/history":
            print(json.dumps(load_chat_history(session_id), indent=2))
            continue
        if user_input == "/sessions":
            print(json.dumps(list_chat_sessions(), indent=2))
            continue
        if user_input.startswith("/real "):
            state = user_input.split(maxsplit=1)[1].strip().lower()
            real_execution = state == "on"
            print(f"real_execution={real_execution}")
            continue
        if user_input.startswith("/file "):
            current_file = user_input.split(maxsplit=1)[1].strip()
            print(f"Attached file for next turn: {current_file}")
            continue
        if user_input.startswith("/store "):
            parts = user_input.split(maxsplit=2)
            file_path = parts[1]
            title = parts[2] if len(parts) > 2 else file_path
            content = extract_text_from_file(file_path)
            print(json.dumps(store_document(title=title, content=content), indent=2))
            continue

        result = handle_conversation_turn(
            session_id=session_id,
            user_message=user_input,
            ollama_config=ollama_config,
            file_path=current_file,
            real_execution=real_execution,
        )
        print(f"Agent: {result['reply']}")
        current_file = None


def main() -> None:
    args = parse_args()
    session_id = args.session or create_session_id()
    ollama_config = resolve_ollama_config(model=args.model, base_url=args.base_url)

    if args.list_sessions:
        print(json.dumps(list_chat_sessions(), indent=2))
        return

    if args.show_history:
        print(json.dumps(load_chat_history(session_id), indent=2))
        return

    if args.message:
        result = handle_conversation_turn(
            session_id=session_id,
            user_message=args.message,
            ollama_config=ollama_config,
            file_path=args.file_path,
            real_execution=args.real_execution,
        )
        if args.debug:
            print(json.dumps(result, indent=2))
        else:
            print(json.dumps(format_chat_response(result), indent=2))
        return

    _interactive_loop(session_id=session_id, ollama_config=ollama_config, real_execution=args.real_execution)


if __name__ == "__main__":
    main()
