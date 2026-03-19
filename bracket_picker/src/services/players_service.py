from __future__ import annotations

import json
from functools import lru_cache
from urllib.request import Request, urlopen

from src.utils.team_names import normalize_team_name


SCOREBOARD_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates={date}&limit=200"
FIRST_ROUND_DATES = ("20260319", "20260320")
ATHLETE_LIST_URL = "https://sports.core.api.espn.com/v2/sports/basketball/leagues/mens-college-basketball/seasons/2026/teams/{team_id}/athletes?limit=40"


def _fetch_json(url: str) -> dict:
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=30) as response:
        return json.load(response)


@lru_cache(maxsize=1)
def fetch_team_id_lookup() -> dict[str, dict]:
    lookup: dict[str, dict] = {}
    for date in FIRST_ROUND_DATES:
        payload = _fetch_json(SCOREBOARD_URL.format(date=date))
        for event in payload.get("events", []):
            competition = event.get("competitions", [{}])[0]
            for competitor in competition.get("competitors", []):
                team = competitor.get("team", {})
                team_name = team.get("shortDisplayName", "")
                if not team_name:
                    continue
                lookup[normalize_team_name(team_name)] = {
                    "team_id": str(team.get("id", "")),
                    "team_name": team_name,
                    "logo_url": team.get("logo", ""),
                }
    return lookup


def team_info_for_name(team_name: str) -> dict | None:
    return fetch_team_id_lookup().get(normalize_team_name(team_name))


@lru_cache(maxsize=128)
def fetch_players_to_watch(team_id: str) -> list[dict]:
    if not team_id:
        return []

    athlete_list = _fetch_json(ATHLETE_LIST_URL.format(team_id=team_id))
    players: list[dict] = []
    for item in athlete_list.get("items", []):
        athlete = _fetch_json(item["$ref"].replace("http://", "https://"))
        stat_ref = athlete.get("statistics", {}).get("$ref", "").replace("http://", "https://")
        if not stat_ref:
            continue
        stats_payload = _fetch_json(stat_ref)
        stats = _flatten_stat_categories(stats_payload.get("splits", {}).get("categories", []))
        games = max(1.0, float(stats.get("gamesPlayed", 0.0) or 1.0))
        points = float(stats.get("points", 0.0))
        rebounds = float(stats.get("rebounds", 0.0))
        assists = float(stats.get("assists", 0.0))
        ppg = points / games
        rpg = rebounds / games
        apg = assists / games
        watch_score = ppg * 1.0 + rpg * 0.65 + apg * 0.85
        players.append(
            {
                "player_name": athlete.get("displayName", ""),
                "short_name": athlete.get("shortName", ""),
                "position": athlete.get("position", {}).get("abbreviation", ""),
                "jersey": athlete.get("jersey", ""),
                "headshot": athlete.get("headshot", {}).get("href", ""),
                "ppg": round(ppg, 1),
                "rpg": round(rpg, 1),
                "apg": round(apg, 1),
                "watch_score": round(watch_score, 2),
            }
        )

    players.sort(key=lambda row: row["watch_score"], reverse=True)
    return players[:3]


def players_for_team_name(team_name: str) -> list[dict]:
    info = team_info_for_name(team_name)
    if not info:
        return []
    return fetch_players_to_watch(info["team_id"])


def _flatten_stat_categories(categories: list[dict]) -> dict[str, float]:
    stats: dict[str, float] = {}
    for category in categories:
        for stat in category.get("stats", []):
            stats[stat.get("name", "")] = float(stat.get("value", 0.0) or 0.0)
    return stats
