from __future__ import annotations

import pandas as pd


def build_pick_recommendations(predictions_df: pd.DataFrame) -> pd.DataFrame:
    frame = predictions_df.copy()
    frame["recommended_team_id"] = frame.apply(
        lambda row: row["team_a_id"] if row["final_prob"] >= 0.5 else row["team_b_id"],
        axis=1,
    )
    frame["recommended_team"] = frame.apply(
        lambda row: row["team_a_name"] if row["final_prob"] >= 0.5 else row["team_b_name"],
        axis=1,
    )
    frame["recommended_seed"] = frame.apply(
        lambda row: row["team_a_seed"] if row["final_prob"] >= 0.5 else row["team_b_seed"],
        axis=1,
    )
    frame["confidence_tier"] = pd.cut(
        frame["recommended_prob"],
        bins=[0, 0.55, 0.65, 0.8, 1.0],
        labels=["Live dog", "Lean", "Strong", "Lock"],
        include_lowest=True,
    )
    frame["risk_level"] = pd.cut(
        frame["recommended_prob"],
        bins=[0, 0.58, 0.68, 0.8, 1.0],
        labels=["High variance", "Aggressive", "Balanced", "Conservative"],
        include_lowest=True,
    )
    frame["strategy_note"] = frame.apply(_strategy_note, axis=1)
    return frame


def _strategy_note(row: pd.Series) -> str:
    if row["upset_flag"]:
        return f"Pool upset target: {row['upset_team']} has enough win equity to justify the risk."
    if row["pick_grade"] == "A":
        return "Best board play: strong blend of win equity, edge, and usable market disagreement."
    if row["volatility_score"] >= 0.9:
        return "High-volatility game: keep this one out of your core chalk unless you need variance."
    if abs(row["spread_edge"]) >= 2.5:
        return "Spread gap: the model line is meaningfully different from the market number."
    if row["recommended_prob"] >= 0.85:
        return "Chalk anchor: strong favorite and usually not worth getting cute."
    if abs(row["market_edge"]) >= 0.08:
        return "Model disagreement: there is a real gap between the rating model and the market."
    return "Balanced play: close enough to use your pool strategy as the tiebreaker."
