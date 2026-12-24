"""Configuration for the Smart Campus Cafeteria backend."""

import json
import os

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "mysql+pymysql://root@localhost:3306/smart_cafeteria",
)

# IANA time zone used for service hours and the current service date.
TIMEZONE = os.getenv("CAFETERIA_TZ", "UTC")

# Freshness limits in minutes.
ORDER_WAIT_FRESHNESS_MINUTES = 15
PICKUP_WAIT_FRESHNESS_MINUTES = 15
SEATING_CHECK_FRESHNESS_MINUTES = 15
MENU_ITEM_FRESHNESS_MINUTES = 30

# Observation rules.
MIN_OBSERVATIONS = 5
OBSERVATION_WINDOW_MINUTES = 30
# Technical review limits for implausible durations.
MAX_ORDER_WAIT_MINUTES = 120
MAX_PICKUP_WAIT_MINUTES = 180

# Local session authentication. Replace with OIDC when the campus provider is chosen.
SESSION_COOKIE_NAME = os.getenv("SESSION_COOKIE_NAME", "smartcafe_session")
SESSION_TTL_HOURS = int(os.getenv("SESSION_TTL_HOURS", "12"))
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "0") == "1"

DEMO_MODE = os.getenv("DEMO_MODE", "0") == "1"


def _load_customization_policy():
    """Confirmed customization options for the student chatbot.

    JSON object mapping item name (lowercase) or "*" to an object of option
    phrase -> "supported" | "unsupported" | "not_confirmed". Any option not
    listed is treated as not confirmed, so the chatbot never invents options.
    """
    raw = os.getenv("CHATBOT_CUSTOMIZATION_POLICY", "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


CHATBOT_CUSTOMIZATION_POLICY = _load_customization_policy()


_LLM_CONFIG_KEYS = ("apiBase", "apiKey", "model")


def _read_continue_config():
    """Read LLM connection settings from continue-config.yaml when present.

    The file sits in the repository root. The container gets the values through
    environment variables from Start-Podman.ps1; this fallback supports local
    test runs from the repository root.
    """
    candidates = []
    override = os.getenv("CHATBOT_LLM_CONFIG", "").strip()
    if override:
        candidates.append(override)
    candidates.append(os.path.join(os.getcwd(), "continue-config.yaml"))
    candidates.append(
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "continue-config.yaml"))
    )
    for path in candidates:
        if not os.path.isfile(path):
            continue
        found = {}
        try:
            with open(path, "r", encoding="utf-8") as handle:
                for line in handle:
                    stripped = line.strip()
                    for key in _LLM_CONFIG_KEYS:
                        if stripped.startswith(key + ":"):
                            value = stripped.split(":", 1)[1].strip().strip("'\"")
                            if value and key not in found:
                                found[key] = value
        except OSError:
            return {}
        if found:
            return found
    return {}


def _load_llm_config():
    file_config = _read_continue_config()
    base_url = os.getenv("CHATBOT_LLM_BASE_URL", "").strip() or file_config.get("apiBase", "")
    api_key = os.getenv("CHATBOT_LLM_API_KEY", "").strip() or file_config.get("apiKey", "")
    model = os.getenv("CHATBOT_LLM_MODEL", "").strip() or file_config.get("model", "")
    return base_url.rstrip("/"), api_key, model


# OpenAI-compatible chat completions endpoint for the student chatbot.
# Defaults come from continue-config.yaml; environment variables override them.
CHATBOT_LLM_BASE_URL, CHATBOT_LLM_API_KEY, CHATBOT_LLM_MODEL = _load_llm_config()
CHATBOT_LLM_TIMEOUT_SECONDS = float(os.getenv("CHATBOT_LLM_TIMEOUT_SECONDS", "10"))
