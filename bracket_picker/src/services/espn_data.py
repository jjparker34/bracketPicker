from __future__ import annotations

import json
from functools import lru_cache
from urllib.request import Request, urlopen

from src.utils.probability import implied_probability_from_moneyline
from src.utils.team_names import normalize_team_name


FIRST_ROUND_DATES = ("20260319", "20260320")
SCOREBOARD_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates={date}&limit=200"


def _american_to_int(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(str(value).replace("+", ""))
    except ValueError:
        return None


def matchup_key(team_a: str, team_b: str) -> tuple[str, str]:
    return tuple(sorted((normalize_team_name(team_a), normalize_team_name(team_b))))


@lru_cache(maxsize=1)
def fetch_first_round_events() -> list[dict]:
    events: list[dict] = []
    for date in FIRST_ROUND_DATES:
        request = Request(SCOREBOARD_URL.format(date=date), headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(request, timeout=30) as response:
            payload = json.load(response)
        for event in payload.get("events", []):
            competition = event["competitions"][0]
            competitors = competition["competitors"]
            home = next(team for team in competitors if team["homeAway"] == "home")
            away = next(team for team in competitors if team["homeAway"] == "away")
            odds = competition.get("odds", [])
            if not odds:
                continue
            line = odds[0]
            events.append(
                {
                    "date": event["date"],
                    "provider": line["provider"].get("displayName") or line["provider"].get("name") or "Sportsbook",
                    "home_name": home["team"]["shortDisplayName"],
                    "away_name": away["team"]["shortDisplayName"],
                    "home_logo": home["team"].get("logo", ""),
                    "away_logo": away["team"].get("logo", ""),
                    "home_spread": float(line["spread"]),
                    "over_under": float(line.get("overUnder") or 0),
                    "home_moneyline": _american_to_int(line.get("moneyline", {}).get("home", {}).get("close", {}).get("odds")),
                    "away_moneyline": _american_to_int(line.get("moneyline", {}).get("away", {}).get("close", {}).get("odds")),
                }
            )
    return events


@lru_cache(maxsize=1)
def fetch_first_round_odds_lookup() -> dict[tuple[str, str], dict]:
    lookup: dict[tuple[str, str], dict] = {}
    for event in fetch_first_round_events():
        key = matchup_key(event["home_name"], event["away_name"])
        home_prob_raw = implied_probability_from_moneyline(event["home_moneyline"] or -110)
        away_prob_raw = implied_probability_from_moneyline(event["away_moneyline"] or -110)
        total = home_prob_raw + away_prob_raw
        lookup[key] = {
            **event,
            "home_implied_prob": round(home_prob_raw / total, 4),
            "away_implied_prob": round(away_prob_raw / total, 4),
        }
    return lookup
