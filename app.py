import argparse
import json

from utils.file_reader import extract_text_from_file
from utils.knowledge_tools import store_document
from utils.memory_store import get_recent_runs
from utils.ollama_client import resolve_ollama_config
from utils.request_handler import handle_request
from utils.response_formatter import format_app_response
from utils.tool_registry import build_tool_requirements, list_tools


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Local AI agent platform using Ollama")
    parser.add_argument("--input", dest="user_input", default=None, help="User request")
    parser.add_argument("--file", dest="file_path", default=None, help="Optional file path")
    parser.add_argument("--model", default=None, help="Ollama model name")
    parser.add_argument("--base-url", dest="base_url", default=None, help="Ollama base URL")
    parser.add_argument("--memory", dest="memory_enabled", action="store_true", help="Enable memory for this run")
    parser.add_argument("--show-runs", action="store_true", help="Show recent agent runs and exit")
    parser.add_argument("--store-doc", dest="store_doc", default=None, help="Store a file into the local knowledge base")
    parser.add_argument("--kb-title", dest="kb_title", default=None, help="Optional title for the stored knowledge document")
    parser.add_argument("--real-execution", action="store_true", help="Require real tool execution instead of draft/simulation")
    parser.add_argument("--list-tools", action="store_true", help="List available tools and exit")
    parser.add_argument("--describe-tool", dest="describe_tool", default=None, help="Show capability details for one tool and exit")
    parser.add_argument("--debug", action="store_true", help="Show full internal JSON instead of concise output")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.show_runs:
        print(json.dumps(get_recent_runs(limit=10), indent=2))
        return

    if args.list_tools:
        print(json.dumps(list_tools(), indent=2))
        return

    if args.describe_tool:
        tool_details = build_tool_requirements([args.describe_tool.strip()])
        if not tool_details:
            print(json.dumps({"status": "error", "reason": "unknown_tool"}, indent=2))
            return
        print(json.dumps(tool_details[0], indent=2))
        return

    if args.store_doc:
        content = extract_text_from_file(args.store_doc)
        title = args.kb_title or args.store_doc
        print(json.dumps(store_document(title=title, content=content), indent=2))
        return

    user_input = args.user_input or input("Enter your request: ").strip()
    ollama_config = resolve_ollama_config(model=args.model, base_url=args.base_url)
    request_result = handle_request(
        user_input=user_input,
        file_path=args.file_path,
        ollama_config=ollama_config,
        memory_enabled=args.memory_enabled,
        real_execution=args.real_execution,
    )
    if request_result["status"] != "executed":
        if args.debug:
            print(json.dumps({"agent_config": request_result["agent_config"], "validation": request_result["validation"]}, indent=2))
        else:
            print(json.dumps(format_app_response(validation=request_result["validation"]), indent=2))
        return

    if args.debug:
        print(json.dumps(request_result["execution_result"], indent=2))
    else:
        print(json.dumps(format_app_response(execution_result=request_result["execution_result"]), indent=2))


if __name__ == "__main__":
    main()
