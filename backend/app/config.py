"""Configuration for the Smart Campus Cafeteria backend."""

import os
from datetime import timezone

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "mysql+pymysql://root@localhost:3306/smart_cafeteria",
)

# IANA time zone for the cafeteria's service hours display and evaluation
TIMEZONE = os.getenv("CAFETERIA_TZ", "UTC")

# Freshness limits (minutes)
ORDER_WAIT_FRESHNESS_MINUTES = 15
PICKUP_WAIT_FRESHNESS_MINUTES = 15
SEATING_CHECK_FRESHNESS_MINUTES = 15
MENU_ITEM_FRESHNESS_MINUTES = 30

# Observation thresholds
MIN_OBSERVATIONS = 5
OBSERVATION_WINDOW_MINUTES = 30