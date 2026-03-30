import os
import smtplib
from email.message import EmailMessage
from typing import Any, Dict

from utils.tool_settings import resolve_email_settings


def send_email_action(agent_config: Dict[str, Any]) -> Dict[str, Any]:
    parsed = agent_config.get("metadata", {}).get("parsed_details", {})
    provided_inputs = agent_config.get("task_spec", {}).get("provided_inputs", {})
    recipient = provided_inputs.get("recipient") or parsed.get("recipient", "")
    message_body = provided_inputs.get("message_body") or parsed.get("message_body", "")
    subject = provided_inputs.get("subject") or parsed.get("subject") or "Message from Local AI Agent"

    if not recipient or not message_body:
        return {
            "tool": "send_email_action",
            "status": "error",
            "error": "Missing recipient or message body",
        }

    agent_profile = agent_config.get("agent_profile", {})
    email_settings = resolve_email_settings(agent_profile)
    smtp_host = email_settings.get("smtp_host") or os.getenv("SMTP_HOST")
    smtp_port = int(email_settings.get("smtp_port") or os.getenv("SMTP_PORT", "587"))
    smtp_user = email_settings.get("sender_email") or os.getenv("SMTP_USER")
    smtp_password = email_settings.get("app_password") or os.getenv("SMTP_PASSWORD")
    smtp_sender = email_settings.get("sender_email") or os.getenv("SMTP_SENDER") or smtp_user

    if not all([smtp_host, smtp_user, smtp_password, smtp_sender]):
        return {
            "tool": "send_email_action",
            "status": "dry_run",
            "provider": "smtp",
            "to": recipient,
            "from": smtp_sender or "",
            "subject": subject,
            "body": message_body,
            "note": "SMTP is not configured. Set SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, and SMTP_SENDER to send for real.",
        }

    message = EmailMessage()
    message["From"] = smtp_sender
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(message_body)

    with smtplib.SMTP(smtp_host, smtp_port, timeout=30) as server:
        server.starttls()
        server.login(smtp_user, smtp_password)
        server.send_message(message)

    return {
        "tool": "send_email_action",
        "status": "sent",
        "provider": "smtp",
        "to": recipient,
        "from": smtp_sender,
        "subject": subject,
        "body": message_body,
    }
