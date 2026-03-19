from __future__ import annotations

import json
from datetime import date, timedelta
from functools import lru_cache
from urllib.request import Request, urlopen

import pandas as pd

from src.utils.team_names import normalize_team_name


SCOREBOARD_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates={date}&limit=200"


def matchup_key(team_a: str, team_b: str) -> tuple[str, str]:
    return tuple(sorted((normalize_team_name(team_a), normalize_team_name(team_b))))


def resolve_completed_team_name(team_name: str, results: pd.DataFrame) -> str:
    if "/" not in str(team_name):
        return team_name
    options = [normalize_team_name(part.strip()) for part in str(team_name).split("/") if part.strip()]
    for row in results.to_dict(orient="records"):
        participants = {
            normalize_team_name(str(row["team_a_name"])),
            normalize_team_name(str(row["team_b_name"])),
        }
        if participants.issubset(set(options)):
            return str(row["winner_name"])
    return team_name


def apply_completed_team_name_updates(teams_df: pd.DataFrame, results: pd.DataFrame) -> pd.DataFrame:
    if results.empty or teams_df.empty or "team_name" not in teams_df.columns:
        return teams_df
    teams = teams_df.copy()
    teams["team_name"] = teams["team_name"].map(lambda name: resolve_completed_team_name(str(name), results))
    return teams


def completed_matchup_winner(team_a_name: str, team_b_name: str, results: pd.DataFrame) -> str | None:
    if results.empty:
        return None
    key = matchup_key(team_a_name, team_b_name)
    matched = results[results["matchup_key"] == key]
    if matched.empty:
        return None
    return str(matched.iloc[-1]["winner_name"])


def _date_range(start_date: date, end_date: date) -> list[str]:
    days = (end_date - start_date).days
    return [(start_date + timedelta(days=offset)).strftime("%Y%m%d") for offset in range(days + 1)]


def _winner_from_competition(competition: dict) -> dict | None:
    competitors = competition.get("competitors", [])
    if not competitors:
        return None
    winner = next((team for team in competitors if team.get("winner")), None)
    if winner is None:
        return None
    return winner


@lru_cache(maxsize=32)
def fetch_completed_results(start_yyyymmdd: str, end_yyyymmdd: str) -> pd.DataFrame:
    start_date = date.fromisoformat(f"{start_yyyymmdd[:4]}-{start_yyyymmdd[4:6]}-{start_yyyymmdd[6:8]}")
    end_date = date.fromisoformat(f"{end_yyyymmdd[:4]}-{end_yyyymmdd[4:6]}-{end_yyyymmdd[6:8]}")
    rows: list[dict] = []

    for day in _date_range(start_date, end_date):
        request = Request(SCOREBOARD_URL.format(date=day), headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(request, timeout=30) as response:
            payload = json.load(response)

        for event in payload.get("events", []):
            competition = event.get("competitions", [{}])[0]
            status_name = competition.get("status", {}).get("type", {}).get("name", "")
            if status_name != "STATUS_FINAL":
                continue

            competitors = competition.get("competitors", [])
            if len(competitors) != 2:
                continue
            winner = _winner_from_competition(competition)
            if winner is None:
                continue

            team_a = competitors[0]
            team_b = competitors[1]
            rows.append(
                {
                    "event_id": event.get("id", ""),
                    "event_date": event.get("date", ""),
                    "matchup_key": matchup_key(team_a["team"]["shortDisplayName"], team_b["team"]["shortDisplayName"]),
                    "team_a_name": team_a["team"]["shortDisplayName"],
                    "team_b_name": team_b["team"]["shortDisplayName"],
                    "team_a_score": int(team_a.get("score", 0)),
                    "team_b_score": int(team_b.get("score", 0)),
                    "winner_name": winner["team"]["shortDisplayName"],
                    "winner_normalized": normalize_team_name(winner["team"]["shortDisplayName"]),
                    "status": "final",
                    "note": competition.get("status", {}).get("type", {}).get("description", "Final"),
                }
            )

    if not rows:
        return pd.DataFrame(
            columns=[
                "event_id",
                "event_date",
                "matchup_key",
                "team_a_name",
                "team_b_name",
                "team_a_score",
                "team_b_score",
                "winner_name",
                "winner_normalized",
                "status",
                "note",
            ]
        )
    return pd.DataFrame(rows)


def compare_model_to_results(recommendations: pd.DataFrame, start_yyyymmdd: str, end_yyyymmdd: str) -> pd.DataFrame:
    results = fetch_completed_results(start_yyyymmdd, end_yyyymmdd)
    if results.empty:
        frame = recommendations.copy()
        frame["result_status"] = "pending"
        frame["actual_winner"] = ""
        frame["actual_score"] = ""
        frame["pick_correct"] = None
        return frame

    lookup = results.drop_duplicates(subset="matchup_key", keep="last").set_index("matchup_key")
    losing_teams = {
        normalize_team_name(str(row["team_a_name"])) if normalize_team_name(str(row["winner_name"])) != normalize_team_name(str(row["team_a_name"]))
        else normalize_team_name(str(row["team_b_name"]))
        for row in results.to_dict(orient="records")
    }
    rows: list[dict] = []
    for row in recommendations.to_dict(orient="records"):
        key = matchup_key(row["team_a_name"], row["team_b_name"])
        compared = dict(row)
        recommended_team = compared.get("recommended_team")
        if not recommended_team:
            compared["recommended_team"] = compared["team_a_name"] if compared["recommended_team_id"] == compared["team_a_id"] else compared["team_b_name"]
        if key not in lookup.index:
            team_a_eliminated = normalize_team_name(str(row["team_a_name"])) in losing_teams
            team_b_eliminated = normalize_team_name(str(row["team_b_name"])) in losing_teams
            if team_a_eliminated or team_b_eliminated:
                compared["result_status"] = "dead"
                compared["actual_winner"] = ""
                compared["actual_score"] = ""
                compared["pick_correct"] = False
                compared["result_note"] = "Projected matchup can no longer happen because at least one team has already been eliminated."
            else:
                compared["result_status"] = "pending"
                compared["actual_winner"] = ""
                compared["actual_score"] = ""
                compared["pick_correct"] = None
        else:
            actual = lookup.loc[key]
            actual_winner = str(actual["winner_name"])
            actual_winner_normalized = str(actual["winner_normalized"])
            recommended_normalized = normalize_team_name(str(row["recommended_team"]))
            compared["result_status"] = "final"
            compared["actual_winner"] = actual_winner
            compared["actual_score"] = f"{actual['team_a_name']} {actual['team_a_score']} - {actual['team_b_score']} {actual['team_b_name']}"
            compared["pick_correct"] = recommended_normalized == actual_winner_normalized
            compared["result_note"] = str(actual["note"])
        rows.append(compared)
    return pd.DataFrame(rows)
