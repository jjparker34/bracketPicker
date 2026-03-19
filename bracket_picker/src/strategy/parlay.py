from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
import math

import pandas as pd

from src.utils.probability import implied_probability_from_moneyline


ASSUMED_SPREAD_ODDS = -110
ASSUMED_SPREAD_PROB = implied_probability_from_moneyline(ASSUMED_SPREAD_ODDS)
ASSUMED_TOTAL_ODDS = -110
ASSUMED_TOTAL_PROB = implied_probability_from_moneyline(ASSUMED_TOTAL_ODDS)
SPREAD_PROB_CAP = 0.72
SPREAD_PROB_FLOOR = 0.28
TOTAL_PROB_CAP = 0.70
TOTAL_PROB_FLOOR = 0.30


def american_to_decimal(odds: int) -> float:
    if odds > 0:
        return 1 + (odds / 100)
    return 1 + (100 / abs(odds))


def payout_from_decimal(decimal_odds: float, stake: float) -> float:
    return max(0.0, stake * (decimal_odds - 1))


def return_from_decimal(decimal_odds: float, stake: float) -> float:
    return max(0.0, stake * decimal_odds)


@dataclass(frozen=True)
class ComboResult:
    style: str
    legs: int
    leg_ids: tuple[str, ...]
    score: float
    combined_decimal_odds: float
    combined_american_odds: int
    hit_probability: float
    expected_value: float
    average_edge: float


def build_leg_board(recommendations: pd.DataFrame, odds: pd.DataFrame) -> pd.DataFrame:
    frame = recommendations.merge(odds, on="game_id", suffixes=("", "_odds")).copy()
    boards = [
        _build_moneyline_legs(frame),
        _build_spread_legs(frame),
        _build_total_legs(frame),
    ]
    leg_board = pd.concat(boards, ignore_index=True)
    return leg_board.sort_values(["edge_score", "recommended_prob"], ascending=False)


def decimal_to_american(decimal_odds: float) -> int:
    if decimal_odds <= 2:
        return int(round(-100 / (decimal_odds - 1)))
    return int(round((decimal_odds - 1) * 100))


def parlay_candidate_pool(leg_board: pd.DataFrame, style: str, pool_size: int) -> pd.DataFrame:
    frame = leg_board.copy()
    if style == "safe":
        frame = frame[
            (frame["recommended_prob"] >= 0.58)
            & (frame["leg_price"] >= -3500)
            & (frame["volatility_score"] <= 1.25)
        ]
        frame = frame[~((frame["bet_type"] == "Spread") & (frame["recommended_prob"] > 0.67))]
        frame = frame[~((frame["bet_type"] == "Total") & (frame["recommended_prob"] > 0.65))]
        frame = frame.sort_values(["safety_score", "recommended_prob", "single_ev"], ascending=False)
    elif style == "value":
        frame = frame[(frame["single_ev"] > -0.02)]
        frame = frame[~((frame["bet_type"] == "Spread") & (frame["value_edge"] > 0.15))]
        frame = frame[~((frame["bet_type"] == "Total") & (frame["value_edge"] > 0.14))]
        frame = frame.sort_values(["value_score", "edge_score", "single_ev"], ascending=False)
    elif style == "upside":
        frame = frame[(frame["single_ev"] > -0.05)]
        frame = frame[~((frame["bet_type"] == "Spread") & (frame["recommended_prob"] > 0.69))]
        frame = frame[~((frame["bet_type"] == "Total") & (frame["recommended_prob"] > 0.67))]
        frame = frame.sort_values(["upside_score", "value_score", "edge_score"], ascending=False)
    else:
        frame = frame.sort_values(["edge_score", "recommended_prob"], ascending=False)
    return frame.head(pool_size).copy()


def search_best_parlays(
    leg_board: pd.DataFrame,
    style: str,
    min_legs: int,
    max_legs: int,
    pool_size: int,
    top_k: int = 10,
    required_team_id: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    candidates = parlay_candidate_pool(leg_board, style=style, pool_size=pool_size)
    if required_team_id:
        anchor_board = leg_board[leg_board["related_team_ids"].map(lambda ids: required_team_id in ids)].copy()
        if anchor_board.empty:
            return candidates, pd.DataFrame()
        anchor_candidates = _sort_for_style(anchor_board, style).head(min(6, len(anchor_board)))
        candidates = (
            pd.concat([anchor_candidates, candidates], ignore_index=True)
            .drop_duplicates(subset="leg_id", keep="first")
            .head(max(pool_size, len(anchor_candidates)))
            .copy()
        )
    candidate_rows = list(candidates.to_dict(orient="records"))
    results: list[ComboResult] = []
    style_leg_cap = {"safe": min(max_legs, 4), "value": min(max_legs, 5), "upside": max_legs}
    capped_max_legs = style_leg_cap.get(style, max_legs)

    for leg_count in range(min_legs, capped_max_legs + 1):
        for combo in combinations(candidate_rows, leg_count):
            if required_team_id and not any(required_team_id in leg["related_team_ids"] for leg in combo):
                continue
            result = _score_combo(combo, style)
            if result is not None:
                results.append(result)

    if not results:
        return candidates, pd.DataFrame()

    results_df = pd.DataFrame([result.__dict__ for result in results]).sort_values("score", ascending=False).head(top_k)
    return candidates, results_df


def expand_combo_details(results_df: pd.DataFrame, leg_board: pd.DataFrame) -> list[tuple[dict, pd.DataFrame]]:
    if results_df.empty:
        return []
    lookup = leg_board.set_index("leg_id")
    expanded: list[tuple[dict, pd.DataFrame]] = []
    for combo in results_df.to_dict(orient="records"):
        legs_df = lookup.loc[list(combo["leg_ids"])].reset_index()
        expanded.append((combo, legs_df))
    return expanded


def _build_moneyline_legs(frame: pd.DataFrame) -> pd.DataFrame:
    moneyline = frame.copy()
    moneyline["bet_type"] = "Moneyline"
    moneyline["leg_id"] = moneyline["game_id"] + "::moneyline"
    moneyline["recommended_side"] = moneyline.apply(
        lambda row: "team_a" if row["recommended_team_id"] == row["team_a_id"] else "team_b",
        axis=1,
    )
    moneyline["bet_team_id"] = moneyline["recommended_team_id"]
    moneyline["bet_team"] = moneyline["recommended_team"]
    moneyline["related_team_ids"] = moneyline.apply(lambda row: (row["recommended_team_id"],), axis=1)
    moneyline["leg_price"] = moneyline.apply(
        lambda row: int(row["moneyline_team_a"]) if row["recommended_side"] == "team_a" else int(row["moneyline_team_b"]),
        axis=1,
    )
    moneyline["market_prob_for_pick"] = moneyline.apply(
        lambda row: float(row["implied_prob_team_a"]) if row["recommended_side"] == "team_a" else float(row["implied_prob_team_b"]),
        axis=1,
    )
    moneyline["leg_line"] = ""
    moneyline["bet_label"] = moneyline["bet_team"] + " moneyline"
    return _finalize_leg_board(moneyline)


def _sort_for_style(frame: pd.DataFrame, style: str) -> pd.DataFrame:
    if style == "safe":
        return frame.sort_values(["safety_score", "recommended_prob", "single_ev"], ascending=False)
    if style == "value":
        return frame.sort_values(["value_score", "edge_score", "single_ev"], ascending=False)
    if style == "upside":
        return frame.sort_values(["upside_score", "value_score", "edge_score"], ascending=False)
    return frame.sort_values(["edge_score", "recommended_prob"], ascending=False)


def _build_spread_legs(frame: pd.DataFrame) -> pd.DataFrame:
    spread = frame.copy()
    spread["bet_type"] = "Spread"
    spread["leg_id"] = spread["game_id"] + "::spread"
    spread["recommended_side"] = spread["spread_edge"].apply(lambda edge: "team_a" if edge >= 0 else "team_b")
    spread["bet_team_id"] = spread.apply(
        lambda row: row["team_a_id"] if row["recommended_side"] == "team_a" else row["team_b_id"],
        axis=1,
    )
    spread["bet_team"] = spread.apply(
        lambda row: row["team_a_name"] if row["recommended_side"] == "team_a" else row["team_b_name"],
        axis=1,
    )
    spread["related_team_ids"] = spread.apply(lambda row: (row["bet_team_id"],), axis=1)
    spread["leg_price"] = ASSUMED_SPREAD_ODDS
    spread["market_prob_for_pick"] = ASSUMED_SPREAD_PROB
    spread["recommended_prob"] = spread.apply(_spread_cover_probability, axis=1)
    spread["recommended_prob"] = spread["recommended_prob"].clip(lower=SPREAD_PROB_FLOOR, upper=SPREAD_PROB_CAP)
    spread["recommended_team_id"] = spread["bet_team_id"]
    spread["recommended_team"] = spread["bet_team"]
    spread["leg_line"] = spread.apply(_spread_line_label, axis=1)
    spread["bet_label"] = spread["bet_team"] + " " + spread["leg_line"]
    spread["strategy_note"] = spread.apply(_spread_strategy_note, axis=1)
    spread["confidence_tier"] = spread["recommended_prob"].map(_confidence_tier)
    spread["pick_grade"] = spread.apply(_spread_pick_grade, axis=1)
    return _finalize_leg_board(spread)


def _build_total_legs(frame: pd.DataFrame) -> pd.DataFrame:
    totals = frame.copy()
    totals["bet_type"] = "Total"
    totals["leg_id"] = totals["game_id"] + "::total"
    totals["recommended_side"] = totals.apply(
        lambda row: "over" if float(row.get("projected_total", 0.0)) >= float(row.get("over_under", 0.0)) else "under",
        axis=1,
    )
    totals["bet_team_id"] = ""
    totals["bet_team"] = totals.apply(lambda row: "Over" if row["recommended_side"] == "over" else "Under", axis=1)
    totals["related_team_ids"] = totals.apply(lambda row: (row["team_a_id"], row["team_b_id"]), axis=1)
    totals["leg_price"] = ASSUMED_TOTAL_ODDS
    totals["market_prob_for_pick"] = ASSUMED_TOTAL_PROB
    totals["recommended_prob"] = totals.apply(_total_probability, axis=1)
    totals["recommended_prob"] = totals["recommended_prob"].clip(lower=TOTAL_PROB_FLOOR, upper=TOTAL_PROB_CAP)
    totals["leg_line"] = totals["over_under"].map(lambda total: f"{float(total):.1f}")
    totals["bet_label"] = totals.apply(
        lambda row: f"{row['bet_team']} {row['leg_line']}",
        axis=1,
    )
    totals["strategy_note"] = totals.apply(_total_strategy_note, axis=1)
    totals["confidence_tier"] = totals["recommended_prob"].map(_confidence_tier)
    totals["pick_grade"] = totals.apply(_total_pick_grade, axis=1)
    return _finalize_leg_board(totals)


def _finalize_leg_board(frame: pd.DataFrame) -> pd.DataFrame:
    frame["decimal_odds"] = frame["leg_price"].astype(int).map(american_to_decimal)
    frame["value_edge"] = frame["recommended_prob"] - frame["market_prob_for_pick"]
    frame["single_ev"] = frame["recommended_prob"] * frame["decimal_odds"] - 1
    frame["safety_score"] = (
        frame["recommended_prob"] * 55
        + frame["certainty_score"] * 18
        - frame["volatility_score"] * 9
        + frame["value_edge"].clip(lower=0) * 25
    )
    frame["value_score"] = (
        frame["single_ev"] * 70
        + frame["value_edge"] * 35
        + frame["edge_score"] * 0.35
        - frame["volatility_score"] * 5
    )
    frame["upside_score"] = (
        frame["single_ev"] * 55
        + abs(frame["spread_edge"]) * 1.5
        + frame["leverage_score"].clip(lower=0) * 22
        + frame["upset_flag"].astype(int) * 10
    )
    return frame


def _score_combo(combo: tuple[dict, ...], style: str) -> ComboResult | None:
    if len({leg["game_id"] for leg in combo}) != len(combo):
        return None

    spread_legs = sum(1 for leg in combo if leg["bet_type"] == "Spread")
    total_legs = sum(1 for leg in combo if leg["bet_type"] == "Total")
    moneyline_legs = len(combo) - spread_legs - total_legs

    combined_decimal = 1.0
    hit_probability = 1.0
    value_edges = []
    scores = []

    for leg in combo:
        combined_decimal *= float(leg["decimal_odds"])
        hit_probability *= float(leg["recommended_prob"])
        value_edges.append(float(leg["value_edge"]))
        if style == "safe":
            scores.append(float(leg["safety_score"]))
        elif style == "value":
            scores.append(float(leg["value_score"]))
        else:
            scores.append(float(leg["upside_score"]))

    expected_value = hit_probability * combined_decimal - 1
    average_edge = sum(value_edges) / len(value_edges)
    average_score = sum(scores) / len(scores)
    legs = len(combo)

    if style == "safe":
        if hit_probability < 0.20 or expected_value < -0.22 or combined_decimal > 4.5:
            return None
        if spread_legs > 1 or total_legs > 1:
            return None
        combo_score = (
            average_score
            + hit_probability * 105
            + expected_value * 12
            - max(0, legs - 3) * 9
            - spread_legs * 6
            - total_legs * 5
        )
    elif style == "value":
        if expected_value <= 0 or average_edge <= 0.01 or hit_probability < 0.07:
            return None
        if spread_legs > 2 or total_legs > 2:
            return None
        combo_score = (
            average_score
            + expected_value * 135
            + average_edge * 70
            + hit_probability * 30
            - max(0, legs - 4) * 6
            - max(0, spread_legs - 1) * 12
            - max(0, total_legs - 1) * 10
            + moneyline_legs * 2
        )
    else:
        if expected_value <= -0.05 or hit_probability < 0.035:
            return None
        if spread_legs > 2 or total_legs > 2:
            return None
        combo_score = (
            average_score
            + (combined_decimal - 1) * 5
            + expected_value * 95
            + hit_probability * 10
            - max(0, legs - 5) * 2
            - max(0, spread_legs - 1) * 10
            - max(0, total_legs - 1) * 8
        )

    return ComboResult(
        style=style,
        legs=legs,
        leg_ids=tuple(leg["leg_id"] for leg in combo),
        score=round(combo_score, 3),
        combined_decimal_odds=round(combined_decimal, 3),
        combined_american_odds=decimal_to_american(combined_decimal),
        hit_probability=round(hit_probability, 4),
        expected_value=round(expected_value, 4),
        average_edge=round(average_edge, 4),
    )


def _spread_cover_probability(row: pd.Series) -> float:
    mean_margin = -float(row["blended_spread"])
    cover_threshold = -float(row["vegas_spread"])
    stdev = 15.5 + float(row["volatility_score"]) * 4.2
    z_score = (cover_threshold - mean_margin) / stdev
    team_a_cover = 1 - _normal_cdf(z_score)
    raw_probability = team_a_cover if row["recommended_side"] == "team_a" else 1 - team_a_cover
    edge_strength = min(abs(float(row["spread_edge"])) / 8, 1.0)
    shrink_weight = 0.35 + edge_strength * 0.30
    return float((raw_probability * shrink_weight) + (0.5 * (1 - shrink_weight)))


def _total_probability(row: pd.Series) -> float:
    projected_total = float(row.get("projected_total", 0.0))
    market_total = float(row.get("over_under", 0.0))
    total_diff = projected_total - market_total
    stdev = 14.0 + float(row["volatility_score"]) * 3.5
    z_score = total_diff / stdev
    over_probability = _normal_cdf(z_score)
    raw_probability = over_probability if row["recommended_side"] == "over" else 1 - over_probability
    edge_strength = min(abs(total_diff) / 12, 1.0)
    shrink_weight = 0.32 + edge_strength * 0.28
    return float((raw_probability * shrink_weight) + (0.5 * (1 - shrink_weight)))


def _spread_line_label(row: pd.Series) -> str:
    line = float(row["vegas_spread"])
    side_line = line if row["recommended_side"] == "team_a" else -line
    return f"{side_line:+.1f}"


def _spread_strategy_note(row: pd.Series) -> str:
    edge = abs(float(row["spread_edge"]))
    if edge >= 5:
        return "Big model spread gap: the fair line is well away from the market spread, but ATS confidence is still shrunk toward neutral."
    if edge >= 3:
        return "Solid ATS edge: the model makes this spread meaningfully different from the market."
    return "Lighter spread edge: playable, but not one of the board's strongest ATS looks."


def _spread_pick_grade(row: pd.Series) -> str:
    edge = abs(float(row["spread_edge"]))
    probability = float(row["recommended_prob"])
    if edge >= 5 and probability >= 0.58:
        return "A"
    if edge >= 3 and probability >= 0.55:
        return "B"
    if edge >= 1.5:
        return "C"
    return "D"


def _total_strategy_note(row: pd.Series) -> str:
    total_diff = abs(float(row.get("projected_total", 0.0)) - float(row.get("over_under", 0.0)))
    if total_diff >= 9:
        return "Strong total gap: the projected score is well away from the market total."
    if total_diff >= 5:
        return "Usable total edge: the model total gives this over/under a real lean."
    return "Smaller total edge: playable, but more sensitive to pace and shooting variance."


def _total_pick_grade(row: pd.Series) -> str:
    total_diff = abs(float(row.get("projected_total", 0.0)) - float(row.get("over_under", 0.0)))
    probability = float(row["recommended_prob"])
    if total_diff >= 9 and probability >= 0.57:
        return "A"
    if total_diff >= 6 and probability >= 0.54:
        return "B"
    if total_diff >= 3:
        return "C"
    return "D"


def _confidence_tier(probability: float) -> str:
    if probability >= 0.8:
        return "Lock"
    if probability >= 0.65:
        return "Strong"
    if probability >= 0.55:
        return "Lean"
    return "Live dog"


def _normal_cdf(value: float) -> float:
    return 0.5 * (1 + math.erf(value / math.sqrt(2)))
