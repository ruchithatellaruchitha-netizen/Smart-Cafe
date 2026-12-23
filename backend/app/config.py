"""Configuration for the Smart Campus Cafeteria backend."""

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
