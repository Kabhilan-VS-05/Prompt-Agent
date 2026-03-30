import re
from pathlib import Path
from typing import Dict


def parse_user_prompt(user_input: str, file_path: str | None = None) -> Dict[str, str]:
    cleaned_input = " ".join(user_input.strip().split())
    title = cleaned_input[:60] if cleaned_input else "Untitled Agent"
    extracted = extract_task_details(cleaned_input)
    return {
        "cleaned_input": cleaned_input,
        "title": title,
        "has_file": str(bool(file_path)),
        "file_name": Path(file_path).name if file_path else "",
        "action": extracted.get("action", ""),
        "recipient": extracted.get("recipient", ""),
        "message_body": extracted.get("message_body", ""),
        "subject": extracted.get("subject", ""),
    }


def extract_task_details(user_input: str) -> Dict[str, str]:
    cleaned_input = " ".join(user_input.strip().split())
    lowered = cleaned_input.lower()
    details = {
        "cleaned_input": cleaned_input,
        "action": "",
        "recipient": "",
        "message_body": "",
        "subject": "",
    }

    email_match = re.search(r"([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})", cleaned_input)
    if email_match:
        details["recipient"] = email_match.group(1)

    message_patterns = [
        r"message\s+is\s+['\"](.+?)['\"]",
        r"message\s*:\s*['\"](.+?)['\"]",
        r"say\s+['\"](.+?)['\"]",
        r"send\s+['\"](.+?)['\"]",
    ]
    for pattern in message_patterns:
        message_match = re.search(pattern, cleaned_input, re.IGNORECASE)
        if message_match:
            details["message_body"] = message_match.group(1).strip()
            break

    subject_match = re.search(r"subject\s+is\s+['\"](.+?)['\"]", cleaned_input, re.IGNORECASE)
    if subject_match:
        details["subject"] = subject_match.group(1).strip()

    if details["recipient"] and any(word in lowered for word in ["send", "mail", "email", "message"]):
        details["action"] = "send_email"

    return details
