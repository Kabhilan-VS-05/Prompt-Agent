# Local AI Agent Platform (Ollama)

A small local agent platform that runs with Ollama and supports MVP task categories:

- generation
- analysis
- decision
- interaction
- workflow
- knowledge
- memory
- safety

It now also includes a conversational AI agent that can:

- chat naturally using Ollama
- keep separate chat-thread memory for each conversation
- decide whether a message should be answered directly or executed as a task
- use the existing task tools inside the conversation
- store and query local knowledge base documents

## Local model store

This project can keep the Ollama model inside the project folder for portability.

Project-local scripts:

```bash
powershell -ExecutionPolicy Bypass -File .\copy_model_store_local.ps1
powershell -ExecutionPolicy Bypass -File .\start_ollama_local.ps1
```

That uses:

```text
.\ollama_models
```

Common default model used across the active project:

```text
llama3.2:latest
```

Optional higher-quality model for slower, deeper answers:

```text
qwen2.5
```

So if you copy/share the full project folder, you can also copy/share the local model store.

## What is implemented

- Shared agent config builder
- LLM-first task interpreter and structured tool planner
- Task classification
- Local Ollama client
- Conversational agent orchestration layer
- Session-based chat memory
- Execution engine with tool routing
- Generation tools
- Analysis tools
- Decision tool
- Requirements registry for task/tool prerequisites
- Dynamic task fields generated from structured LLM output
- Simple knowledge base
- Local JSON memory store
- Safety validation
- CLI entry point

## Project structure

```text
app.py
chat_agent.py
web_app.py
decision_agent.py
requirements.txt
sample_note.txt
utils/
  conversation_agent.py
  ollama_client.py
  prompt_parser.py
  task_classifier.py
  agent_builder.py
  executor.py
  file_reader.py
  generator_tools.py
  analysis_tools.py
  decision_tools.py
  agent_catalog.py
  request_handler.py
  knowledge_tools.py
  memory_store.py
  safety.py
  workflow.py
data/
templates/
static/
```

## Requirements

- Python 3.10+
- Ollama running locally
- Ollama model available locally, default: `llama3.2:latest`
- Python package: `requests`
- Optional for PDF support: `pypdf`

Install dependencies:

```bash
pip install -r requirements.txt
```

## Run the platform

### Task executor

Generation:

```bash
python app.py --input "Draft a professional follow-up email to a candidate after their interview"
```

Show full internal planning/debug JSON:

```bash
python app.py --debug --input "Draft a professional follow-up email to a candidate after their interview"
```

Analysis:

```bash
python app.py --input "Summarize this hiring process note" --file sample_note.txt
```

Decision:

```bash
python app.py --input "Decide whether HR should send interview reminders by email or Slack"
```

Send email action:

```bash
python app.py --input "Send a message to kabhilanvs.23msc@kongu.edu which the message is 'Hey man how are you'"
```

Require real execution instead of dry-run:

```bash
python app.py --real-execution --input "Send a message to kabhilanvs.23msc@kongu.edu which the message is 'Hey man how are you'"
```

To enable real SMTP sending, set:

```bash
set SMTP_HOST=smtp.gmail.com
set SMTP_PORT=587
set SMTP_USER=your_email@example.com
set SMTP_PASSWORD=your_app_password
set SMTP_SENDER=your_email@example.com
```

Memory-enabled run:

```bash
python app.py --memory --input "Write a concise status update for this week recruiting progress"
```

Show recent runs:

```bash
python app.py --show-runs
```

Show required data for a task type before execution:

```bash
python app.py --describe-task action
python app.py --describe-task knowledge
python app.py --real-execution --describe-task action
```

Store a document in the local knowledge base:

```bash
python app.py --store-doc sample_note.txt --kb-title "Hiring Notes"
```

Ask a knowledge-based question after storing documents:

```bash
python app.py --input "Using the hiring notes, what does the HR team want to improve?"
```

Decision-only compatibility script:

```bash
python decision_agent.py --input "Recommend the best way to notify internal hiring panel members"
```

### Conversational agent

Interactive chat:

```bash
python chat_agent.py
```

### Web UI

Start the combined builder/chat frontend:

```bash
python web_app.py
```

Then open:

```text
http://127.0.0.1:5000
```

Each agent now supports separate chat threads:

- click `New Chat` to start a fresh conversation
- each chat keeps its own memory and unfinished-task state
- switching chats does not mix old context into the new conversation

This UI is based on the imported `AI Agent Builder` project, but its backend now uses the current shared planner, policy engine, and chat flow.

Note:

- The old [AI Agent Builder](d:/Users/Desktop/The%20Project/Prompt%20agent/AI%20Agent%20Builder) folder is kept as reference/source material.
- The active combined web application is [web_app.py](d:/Users/Desktop/The%20Project/Prompt%20agent/web_app.py) with [templates/index.html](d:/Users/Desktop/The%20Project/Prompt%20agent/templates/index.html) and [static/style.css](d:/Users/Desktop/The%20Project/Prompt%20agent/static/style.css).

Single-turn chat:

```bash
python chat_agent.py --message "Hi, what can you do?"
```

Single-turn chat with full internals:

```bash
python chat_agent.py --debug --message "Hi, what can you do?"
```

Single-turn task execution through chat:

```bash
python chat_agent.py --message "Summarize this hiring note" --file sample_note.txt
python chat_agent.py --message "Send a message to kabhilanvs.23msc@kongu.edu which the message is 'Hey man how are you'"
```

Reuse a session:

```bash
python chat_agent.py --session demo123 --message "Remember that I am building an HR agent"
python chat_agent.py --session demo123 --message "Now suggest the next module to build"
```

Inspect chat sessions:

```bash
python chat_agent.py --list-sessions
python chat_agent.py --session demo123 --show-history
```

Interactive chat commands:

```text
/help
/history
/sessions
/store <file> [title]
/real on
/real off
/file <path>
/exit
```

## Notes

- The platform uses one shared execution path through `app.py`.
- `chat_agent.py` adds a conversational front-end over the same execution engine.
- By default, `app.py` and `chat_agent.py` show concise user-facing output. Use `--debug` to inspect full task specs, plans, and policy decisions.
- Every task now carries a `required_data` block that lists required inputs, configs, and runtime checks before execution.
- Memory and run logs are stored in `data/`.
- Chat sessions are stored in `data/chat_sessions.json`.
- Knowledge retrieval uses a simple local keyword-matching store for MVP.
- Unsafe destructive requests are blocked by the safety validator.
