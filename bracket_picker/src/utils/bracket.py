from __future__ import annotations

from typing import Iterable

import pandas as pd

from src.models.matchup_model import MatchupModel


ROUND_SEQUENCE = ["Round of 64", "Round of 32", "Sweet 16", "Elite 8", "Final Four", "Championship"]
ROUND_CODES = {
    "Round of 64": "R64",
    "Round of 32": "R32",
    "Sweet 16": "S16",
    "Elite 8": "E8",
    "Final Four": "F4",
    "Championship": "CH",
}


def build_round_from_predictions(predictions_df: pd.DataFrame, team_lookup: pd.DataFrame, picks: dict[str, str] | None = None) -> pd.DataFrame:
    picks = picks or {}
    rows = []
    for game in predictions_df.to_dict(orient="records"):
        selected_team = picks.get(game["game_id"])
        rows.append(
            {
                "game_id": game["game_id"],
                "round_name": game["round_name"],
                "region": game["region"],
                "team_a_id": game["team_a_id"],
                "team_b_id": game["team_b_id"],
                "team_a_name": game["team_a_name"],
                "team_b_name": game["team_b_name"],
                "team_a_seed": game["team_a_seed"],
                "team_b_seed": game["team_b_seed"],
                "final_prob": game["final_prob"],
                "recommended_prob": game.get("recommended_prob", game["final_prob"] if game["final_prob"] >= 0.5 else 1 - game["final_prob"]),
                "recommended_team_id": game["team_a_id"] if game["final_prob"] >= 0.5 else game["team_b_id"],
                "recommended_team": game.get("recommended_team", game["team_a_name"] if game["final_prob"] >= 0.5 else game["team_b_name"]),
                "confidence_tier": game.get("confidence_tier", _confidence_tier(game["final_prob"] if game["final_prob"] >= 0.5 else 1 - game["final_prob"])),
                "risk_level": game.get("risk_level", _risk_level(game["final_prob"] if game["final_prob"] >= 0.5 else 1 - game["final_prob"])),
                "strategy_note": game.get("strategy_note", ""),
                "model_spread": game.get("model_spread", game.get("expected_margin", 0.0) * -1),
                "blended_spread": game.get("blended_spread", game.get("model_spread", game.get("expected_margin", 0.0) * -1)),
                "vegas_spread": game.get("vegas_spread", 0.0),
                "spread_edge": game.get("spread_edge", 0.0),
                "over_under": game.get("over_under", 0.0),
                "projected_total": game.get("projected_total", 0.0),
                "projected_team_a_score": game.get("projected_team_a_score", 0.0),
                "projected_team_b_score": game.get("projected_team_b_score", 0.0),
                "leverage_score": game.get("leverage_score", 0.0),
                "market_edge": game.get("market_edge", 0.0),
                "certainty_score": game.get("certainty_score", 0.0),
                "volatility_score": game.get("volatility_score", 0.0),
                "disagreement_score": game.get("disagreement_score", 0.0),
                "edge_score": game.get("edge_score", 0.0),
                "pick_grade": game.get("pick_grade", "Model"),
                "data_quality": game.get("data_quality", "Strong"),
                "odds_source": game.get("odds_source", "model_fallback"),
                "upset_flag": game.get("upset_flag", False),
                "upset_team": game.get("upset_team", ""),
                "selected_team_id": selected_team,
            }
        )
    return pd.DataFrame(rows)


def advance_round(round_df: pd.DataFrame, teams_df: pd.DataFrame, round_name: str) -> pd.DataFrame:
    if round_df.empty:
        return pd.DataFrame()
    teams = teams_df.set_index("team_id")
    model = MatchupModel()
    winners = round_df["selected_team_id"].dropna().tolist()
    if len(winners) < len(round_df):
        return pd.DataFrame()

    next_round = next_round_name(round_name)
    rows = []
    for index in range(0, len(winners), 2):
        team_a_id = winners[index]
        team_b_id = winners[index + 1]
        team_a = teams.loc[team_a_id]
        team_b = teams.loc[team_b_id]
        result = model.score_teams(team_a, team_b)
        recommended_prob = result["final_prob"] if result["final_prob"] >= 0.5 else 1 - result["final_prob"]
        recommended_team_id = team_a_id if result["final_prob"] >= 0.5 else team_b_id
        recommended_team_name = team_a["team_name"] if recommended_team_id == team_a_id else team_b["team_name"]
        recommended_seed = int(team_a["seed"]) if recommended_team_id == team_a_id else int(team_b["seed"])
        opponent_seed = int(team_b["seed"]) if recommended_team_id == team_a_id else int(team_a["seed"])
        upset_flag = recommended_seed > opponent_seed
        certainty_score = max(0.0, (recommended_prob - 0.5) * 2)
        volatility_score = model._volatility_score(team_a, team_b, 0.0, recommended_prob)
        edge_score = model._edge_score(
            recommended_prob=recommended_prob,
            certainty_score=certainty_score,
            leverage_score=0.0,
            spread_edge=0.0,
            disagreement_score=0.0,
            volatility_score=volatility_score,
            live_odds=False,
            upset_flag=upset_flag,
        )
        pick_grade = model._pick_grade(edge_score, certainty_score, upset_flag)
        rows.append(
            {
                "game_id": f"{ROUND_CODES[next_round]}-{index // 2 + 1}",
                "round_name": next_round,
                "region": _derive_region(next_round, team_a["region"], team_b["region"]),
                "team_a_id": team_a_id,
                "team_b_id": team_b_id,
                "team_a_name": team_a["team_name"],
                "team_b_name": team_b["team_name"],
                "team_a_seed": int(team_a["seed"]),
                "team_b_seed": int(team_b["seed"]),
                "final_prob": round(result["final_prob"], 3),
                "recommended_prob": round(recommended_prob, 3),
                "recommended_team_id": recommended_team_id,
                "recommended_team": recommended_team_name,
                "confidence_tier": _confidence_tier(recommended_prob),
                "risk_level": _risk_level(recommended_prob),
                "strategy_note": "Later rounds use blended team strength without fresh market lines.",
                "model_spread": round(result["model_spread"], 1),
                "blended_spread": round(result["blended_spread"], 1),
                "vegas_spread": 0.0,
                "spread_edge": 0.0,
                "over_under": 0.0,
                "projected_total": round(result["projected_total"], 1),
                "projected_team_a_score": round(result["projected_team_a_score"], 1),
                "projected_team_b_score": round(result["projected_team_b_score"], 1),
                "leverage_score": 0.0,
                "market_edge": 0.0,
                "certainty_score": round(certainty_score, 3),
                "volatility_score": round(volatility_score, 3),
                "disagreement_score": 0.0,
                "edge_score": round(edge_score, 1),
                "pick_grade": pick_grade,
                "data_quality": model._data_quality(team_a, team_b, "projected_model_round"),
                "odds_source": "projected_model_round",
                "upset_flag": upset_flag,
                "upset_team": recommended_team_name if upset_flag else "",
                "selected_team_id": None,
            }
        )
    return pd.DataFrame(rows)


def flatten_picks(rounds: Iterable[pd.DataFrame]) -> list[dict]:
    rows: list[dict] = []
    for round_df in rounds:
        if round_df.empty:
            continue
        subset = round_df.dropna(subset=["selected_team_id"])
        rows.extend(subset.to_dict(orient="records"))
    return rows


def build_full_model_bracket(predictions_df: pd.DataFrame, teams_df: pd.DataFrame) -> pd.DataFrame:
    rounds: list[pd.DataFrame] = []

    current = build_round_from_predictions(predictions_df, teams_df, {})
    if current.empty:
        return current
    current["selected_team_id"] = current["recommended_team_id"]
    rounds.append(current.copy())

    current_round = current["round_name"].iloc[0]
    while current_round != "Championship":
        next_round = advance_round(current, teams_df, current_round)
        if next_round.empty:
            break
        next_round["selected_team_id"] = next_round["recommended_team_id"]
        rounds.append(next_round.copy())
        current = next_round
        current_round = current["round_name"].iloc[0]

    return pd.concat(rounds, ignore_index=True) if rounds else pd.DataFrame()


def next_round_name(round_name: str) -> str:
    index = ROUND_SEQUENCE.index(round_name)
    return ROUND_SEQUENCE[index + 1]


def _derive_region(round_name: str, region_a: str, region_b: str) -> str:
    if round_name in {"Final Four", "Championship"}:
        return "National"
    return region_a if region_a == region_b else f"{region_a}/{region_b}"


def _confidence_tier(probability: float) -> str:
    if probability >= 0.8:
        return "Lock"
    if probability >= 0.65:
        return "Strong"
    if probability >= 0.55:
        return "Lean"
    return "Live dog"


def _risk_level(probability: float) -> str:
    if probability >= 0.8:
        return "Conservative"
    if probability >= 0.68:
        return "Balanced"
    if probability >= 0.58:
        return "Aggressive"
    return "High variance"
