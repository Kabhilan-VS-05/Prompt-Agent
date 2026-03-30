import argparse
import json

from utils.decision_tools import recommend_best_option
from utils.ollama_client import resolve_ollama_config


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Local decision agent using Ollama")
    parser.add_argument("--input", dest="user_input", default=None, help="Decision request")
    parser.add_argument("--model", default=None, help="Ollama model name")
    parser.add_argument("--base-url", dest="base_url", default=None, help="Ollama base URL")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    user_input = args.user_input or input("Enter a decision task: ").strip()
    ollama_config = resolve_ollama_config(model=args.model, base_url=args.base_url)
    result = recommend_best_option(user_input, ollama_config)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
