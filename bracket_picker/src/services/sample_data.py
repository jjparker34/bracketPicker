from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.services.espn_data import fetch_first_round_events, fetch_first_round_odds_lookup, matchup_key
from src.schemas.tournament import Game, Team
from src.utils.team_names import normalize_team_name
from src.utils.probability import implied_probability_from_moneyline


REGIONS = ["East", "West", "South", "Midwest"]
KENPOM_2026_PATH = Path(r"C:\Users\jjpar\Downloads\kenpom_homepage_top50_2026.csv")

BRACKET_2026 = {
    "East": [
        (1, "Duke"),
        (16, "Siena"),
        (8, "Ohio State"),
        (9, "TCU"),
        (5, "St. John's"),
        (12, "Northern Iowa"),
        (4, "Kansas"),
        (13, "California Baptist"),
        (6, "Louisville"),
        (11, "South Florida"),
        (3, "Michigan State"),
        (14, "North Dakota State"),
        (7, "UCLA"),
        (10, "UCF"),
        (2, "UConn"),
        (15, "Furman"),
    ],
    "South": [
        (1, "Florida"),
        (16, "Prairie View A&M / Lehigh"),
        (8, "Clemson"),
        (9, "Iowa"),
        (5, "Vanderbilt"),
        (12, "McNeese"),
        (4, "Nebraska"),
        (13, "Troy"),
        (6, "North Carolina"),
        (11, "VCU"),
        (3, "Illinois"),
        (14, "Penn"),
        (7, "Saint Mary's"),
        (10, "Texas A&M"),
        (2, "Houston"),
        (15, "Idaho"),
    ],
    "West": [
        (1, "Arizona"),
        (16, "LIU"),
        (8, "Villanova"),
        (9, "Utah State"),
        (5, "Wisconsin"),
        (12, "High Point"),
        (4, "Arkansas"),
        (13, "Hawaii"),
        (6, "BYU"),
        (11, "Texas"),
        (3, "Gonzaga"),
        (14, "Kennesaw State"),
        (7, "Miami (FL)"),
        (10, "Missouri"),
        (2, "Purdue"),
        (15, "Queens"),
    ],
    "Midwest": [
        (1, "Michigan"),
        (16, "Howard"),
        (8, "Georgia"),
        (9, "Saint Louis"),
        (5, "Texas Tech"),
        (12, "Akron"),
        (4, "Alabama"),
        (13, "Hofstra"),
        (6, "Tennessee"),
        (11, "Miami (OH) / SMU"),
        (3, "Virginia"),
        (14, "Wright State"),
        (7, "Kentucky"),
        (10, "Santa Clara"),
        (2, "Iowa State"),
        (15, "Tennessee State"),
    ],
}

REGION_BONUS = {"East": 2.6, "West": 2.2, "Midwest": 1.8, "South": 1.4}


def generate_sample_teams() -> pd.DataFrame:
    teams: list[Team] = []
    for region, slots in BRACKET_2026.items():
        for slot_index, (seed, team_name) in enumerate(slots, start=1):
            strength = 35 - seed + REGION_BONUS[region] - slot_index * 0.06
            adj_o = 108 + strength * 0.86
            adj_d = 92 + seed * 0.72 - REGION_BONUS[region] * 0.18
            team = Team(
                team_id=f"{region[:2].upper()}{seed:02d}",
                team_name=team_name,
                seed=seed,
                region=region,
                adj_o=round(adj_o, 1),
                adj_d=round(adj_d, 1),
                tempo=round(66 + (17 - seed) * 0.32 + (slot_index % 3) * 0.2, 1),
                sos=round(10.2 - seed * 0.24 + REGION_BONUS[region] * 0.12, 2),
                efg=round(48.5 + strength * 0.26, 1),
                tov=round(20.5 - strength * 0.16, 1),
                orb=round(25.5 + strength * 0.2, 1),
                ftr=round(28.2 + strength * 0.14, 1),
                recent_form=round((17 - seed) * 0.07 + REGION_BONUS[region] * 0.05, 2),
                pick_popularity=round(max(0.02, 0.44 - seed * 0.018 + REGION_BONUS[region] * 0.004), 3),
            )
            teams.append(team)
    teams_df = pd.DataFrame([team.to_dict() for team in teams])
    teams_df = _apply_espn_participant_updates(teams_df)
    return _merge_kenpom_metrics(teams_df)


def generate_first_round_games(teams_df: pd.DataFrame) -> pd.DataFrame:
    seed_pairs = [(1, 16), (8, 9), (5, 12), (4, 13), (6, 11), (3, 14), (7, 10), (2, 15)]
    games: list[Game] = []
    for region in REGIONS:
        for index, (seed_a, seed_b) in enumerate(seed_pairs, start=1):
            team_a = teams_df[(teams_df["region"] == region) & (teams_df["seed"] == seed_a)].iloc[0]
            team_b = teams_df[(teams_df["region"] == region) & (teams_df["seed"] == seed_b)].iloc[0]
            games.append(
                Game(
                    game_id=f"R64-{region[:2].upper()}-{index}",
                    round_name="Round of 64",
                    slot=f"{region}-G{index}",
                    region=region,
                    team_a=team_a["team_id"],
                    team_b=team_b["team_id"],
                )
            )
    return pd.DataFrame([game.__dict__ for game in games])


def generate_sample_odds(teams_df: pd.DataFrame, games_df: pd.DataFrame) -> pd.DataFrame:
    teams = teams_df.set_index("team_id")
    live_odds_lookup = fetch_first_round_odds_lookup()
    rows: list[dict] = []
    for game in games_df.to_dict(orient="records"):
        team_a = teams.loc[game["team_a"]]
        team_b = teams.loc[game["team_b"]]
        key = matchup_key(team_a["team_name"], team_b["team_name"])
        live_odds = live_odds_lookup.get(key)
        if live_odds:
            team_a_is_home = normalize_team_name(team_a["team_name"]) == normalize_team_name(live_odds["home_name"])
            spread = live_odds["home_spread"] if team_a_is_home else -live_odds["home_spread"]
            moneyline_team_a = live_odds["home_moneyline"] if team_a_is_home else live_odds["away_moneyline"]
            moneyline_team_b = live_odds["away_moneyline"] if team_a_is_home else live_odds["home_moneyline"]
            implied_prob_team_a = live_odds["home_implied_prob"] if team_a_is_home else live_odds["away_implied_prob"]
            implied_prob_team_b = live_odds["away_implied_prob"] if team_a_is_home else live_odds["home_implied_prob"]
            odds_source = f"ESPN/{live_odds['provider']}"
            event_date = live_odds["date"]
            over_under = live_odds["over_under"]
        else:
            margin = (team_a["adj_em"] - team_b["adj_em"]) * 0.52
            spread = round(margin, 1)
            moneyline_team_a = int(-100 - max(0, margin) * 16)
            moneyline_team_b = int(100 + max(0, margin) * 20)
            implied_prob_team_a = implied_probability_from_moneyline(moneyline_team_a)
            implied_prob_team_b = implied_probability_from_moneyline(moneyline_team_b)
            odds_source = "model_fallback"
            event_date = ""
            over_under = round(136 + (team_a["tempo"] + team_b["tempo"] - 132) * 1.8, 1)
        rows.append(
            {
                "game_id": game["game_id"],
                "spread": round(spread, 1),
                "moneyline_team_a": moneyline_team_a,
                "moneyline_team_b": moneyline_team_b,
                "implied_prob_team_a": round(implied_prob_team_a, 3),
                "implied_prob_team_b": round(implied_prob_team_b, 3),
                "over_under": over_under,
                "odds_source": odds_source,
                "event_date": event_date,
            }
        )
    return pd.DataFrame(rows)


def _merge_kenpom_metrics(teams_df: pd.DataFrame) -> pd.DataFrame:
    if not KENPOM_2026_PATH.exists():
        return teams_df

    kenpom = pd.read_csv(KENPOM_2026_PATH)
    kenpom = kenpom.rename(
        columns={
            "team": "kenpom_team",
            "adj_t": "tempo",
            "sos_adj_em": "sos",
        }
    )
    kenpom["normalized_team_name"] = kenpom["kenpom_team"].map(normalize_team_name)

    teams = teams_df.copy()
    teams["normalized_team_name"] = teams["team_name"].map(normalize_team_name)
    merged = teams.merge(
        kenpom[
            [
                "normalized_team_name",
                "kenpom_team",
                "adj_em",
                "adj_o",
                "adj_d",
                "tempo",
                "sos",
                "wins",
                "losses",
                "conference",
            ]
        ],
        on="normalized_team_name",
        how="left",
        suffixes=("", "_kenpom"),
    )

    matched = merged["kenpom_team"].notna()
    for column in ["adj_em", "adj_o", "adj_d", "tempo", "sos"]:
        merged[column] = merged[f"{column}_kenpom"].where(matched, merged[column]).round(2)

    merged["recent_form"] = merged["recent_form"].where(~matched, (merged["wins"] - merged["losses"]) / (merged["wins"] + merged["losses"])).round(2)
    merged["data_source"] = merged["kenpom_team"].where(matched, "seed_fallback")
    if "logo_url" not in merged.columns:
        merged["logo_url"] = ""
    merged.drop(
        columns=[
            "normalized_team_name",
            "kenpom_team",
            "adj_em_kenpom",
            "adj_o_kenpom",
            "adj_d_kenpom",
            "tempo_kenpom",
            "sos_kenpom",
            "wins",
            "losses",
            "conference",
        ],
        inplace=True,
    )
    return merged


def _apply_espn_participant_updates(teams_df: pd.DataFrame) -> pd.DataFrame:
    teams = teams_df.copy()
    teams["logo_url"] = ""
    try:
        events = fetch_first_round_events()
    except Exception:
        return teams

    seed_pairs = [(1, 16), (8, 9), (5, 12), (4, 13), (6, 11), (3, 14), (7, 10), (2, 15)]
    for region in REGIONS:
        for seed_a, seed_b in seed_pairs:
            team_a = teams[(teams["region"] == region) & (teams["seed"] == seed_a)].iloc[0]
            team_b = teams[(teams["region"] == region) & (teams["seed"] == seed_b)].iloc[0]
            current_names = {normalize_team_name(team_a["team_name"]), normalize_team_name(team_b["team_name"])}
            for event in events:
                event_names = {normalize_team_name(event["home_name"]), normalize_team_name(event["away_name"])}
                overlap = current_names.intersection(event_names)
                if len(overlap) != 1:
                    continue
                unknown_name = next(iter(event_names - overlap), None)
                if not unknown_name:
                    continue
                if "/" in team_a["team_name"] and normalize_team_name(team_b["team_name"]) in overlap:
                    teams.loc[team_a.name, "team_name"] = event["home_name"] if normalize_team_name(event["home_name"]) == unknown_name else event["away_name"]
                if "/" in team_b["team_name"] and normalize_team_name(team_a["team_name"]) in overlap:
                    teams.loc[team_b.name, "team_name"] = event["home_name"] if normalize_team_name(event["home_name"]) == unknown_name else event["away_name"]

    logo_map: dict[str, str] = {}
    for event in events:
        logo_map[normalize_team_name(event["home_name"])] = event.get("home_logo", "")
        logo_map[normalize_team_name(event["away_name"])] = event.get("away_logo", "")
    teams["logo_url"] = teams["team_name"].map(lambda name: logo_map.get(normalize_team_name(name), ""))
    return teams
