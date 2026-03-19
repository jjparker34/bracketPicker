from __future__ import annotations

import re


TEAM_NAME_ALIASES = {
    "ca baptist": "california baptist",
    "ohio st": "ohio state",
    "michigan st": "michigan state",
    "iowa st": "iowa state",
    "connecticut": "uconn",
    "long island": "liu",
    "miami fl": "miami (fl)",
    "n dakota st": "north dakota state",
    "hawai i": "hawaii",
    "kennesaw st": "kennesaw state",
    "saint marys": "saint mary's",
    "saint louis": "saint louis",
    "st johns": "st. john's",
    "st john s": "st. john's",
    "texas am": "texas a&m",
    "tennessee st": "tennessee state",
    "north carolina": "north carolina",
    "utah st": "utah state",
    "wright st": "wright state",
}


def normalize_team_name(name: str) -> str:
    cleaned = name.lower().strip()
    cleaned = cleaned.replace("&", "and")
    cleaned = re.sub(r"[().'/,-]", " ", cleaned)
    cleaned = re.sub(r"\band\b", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return TEAM_NAME_ALIASES.get(cleaned, cleaned)
