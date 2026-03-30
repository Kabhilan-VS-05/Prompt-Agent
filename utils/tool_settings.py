import json
from pathlib import Path
from typing import Any, Dict, List


DATA_DIR = Path("data")
SETTINGS_PATH = DATA_DIR / "tool_settings.json"

DEFAULT_TOOL_SETTINGS: Dict[str, Any] = {
    "email": {
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 587,
        "sender_email": "",
        "app_password": "",
    }
}

TOOL_SETTING_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "send_email_action": {
        "setting_key": "email",
        "title": "Email Settings",
        "description": "Emails will be sent from this address. The recipient still comes from the user's message.",
        "fields": [
            {
                "name": "sender_email",
                "label": "Sender email",
                "type": "email",
                "required": True,
                "secret": False,
            },
            {
                "name": "app_password",
                "label": "App password",
                "type": "password",
                "required": True,
                "secret": True,
            },
        ],
    }
}


def _ensure_settings() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    if not SETTINGS_PATH.exists():
        SETTINGS_PATH.write_text(json.dumps(DEFAULT_TOOL_SETTINGS, indent=2), encoding="utf-8")


def load_tool_settings() -> Dict[str, Any]:
    _ensure_settings()
    return json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))


def save_tool_settings(settings: Dict[str, Any]) -> None:
    _ensure_settings()
    SETTINGS_PATH.write_text(json.dumps(settings, indent=2), encoding="utf-8")


def get_default_email_settings() -> Dict[str, Any]:
    settings = load_tool_settings()
    return dict(settings.get("email", {}))


def resolve_email_settings(agent_profile: Dict[str, Any] | None = None) -> Dict[str, Any]:
    email_settings = get_default_email_settings()
    if agent_profile:
        email_settings.update(agent_profile.get("email_settings", {}) or {})
    if email_settings.get("app_password"):
        email_settings["app_password"] = str(email_settings["app_password"]).replace(" ", "")
    return email_settings


def build_tool_settings_requirements(tool_names: List[str], agent_profile: Dict[str, Any] | None = None) -> List[Dict[str, Any]]:
    requirements: List[Dict[str, Any]] = []
    for tool_name in tool_names:
        schema = TOOL_SETTING_SCHEMAS.get(tool_name)
        if not schema:
            continue

        setting_key = schema["setting_key"]
        if setting_key == "email":
            values = resolve_email_settings(agent_profile)
            values_for_ui = {
                "sender_email": values.get("sender_email", ""),
                "app_password": "",
            }
        else:
            values_for_ui = {}

        requirements.append(
            {
                "tool_name": tool_name,
                "setting_key": setting_key,
                "title": schema["title"],
                "description": schema["description"],
                "fields": schema["fields"],
                "values": values_for_ui,
            }
        )
    return requirements
