from __future__ import annotations

from dataclasses import asdict, dataclass
import math

import pandas as pd

from src.config import LOGISTIC_SCALE, ModelWeights
from src.utils.odds import has_live_market_source
from src.utils.probability import clamp_probability, logistic_probability


@dataclass(frozen=True)
class MatchupPrediction:
    game_id: str
    round_name: str
    region: str
    team_a_id: str
    team_b_id: str
    team_a_name: str
    team_b_name: str
    team_a_seed: int
    team_b_seed: int
    expected_margin: float
    model_spread: float
    blended_spread: float
    vegas_spread: float
    spread_edge: float
    over_under: float
    projected_total: float
    projected_team_a_score: float
    projected_team_b_score: float
    odds_source: str
    model_prob: float
    vegas_prob: float
    context_prob: float
    final_prob: float
    recommended_prob: float
    certainty_score: float
    leverage_score: float
    market_edge: float
    disagreement_score: float
    volatility_score: float
    edge_score: float
    pick_grade: str
    data_quality: str
    upset_flag: bool
    upset_team: str

    def to_dict(self) -> dict:
        return asdict(self)


class MatchupModel:
    def __init__(self, weights: ModelWeights | None = None):
        self.weights = weights or ModelWeights()

    def predict_games(self, teams_df: pd.DataFrame, games_df: pd.DataFrame, odds_df: pd.DataFrame) -> pd.DataFrame:
        teams = teams_df.set_index("team_id")
        odds = odds_df.set_index("game_id")
        predictions: list[dict] = []

        for game in games_df.to_dict(orient="records"):
            team_a = teams.loc[game["team_a"]]
            team_b = teams.loc[game["team_b"]]
            vegas_row = odds.loc[game["game_id"]]
            result = self.score_teams(
                team_a=team_a,
                team_b=team_b,
                vegas_spread=float(vegas_row["spread"]),
                vegas_prob=float(vegas_row["implied_prob_team_a"]),
                over_under=float(vegas_row.get("over_under", 0.0)),
                odds_source=str(vegas_row.get("odds_source", "")),
            )
            expected_margin = result["expected_margin"]
            model_prob = result["model_prob"]
            vegas_prob = result["vegas_prob"]
            context_prob = result["context_prob"]
            final_prob = result["final_prob"]

            recommended_prob = final_prob if final_prob >= 0.5 else 1 - final_prob
            recommended_popularity = float(team_a["pick_popularity"]) if final_prob >= 0.5 else float(team_b["pick_popularity"])
            leverage_score = recommended_prob - recommended_popularity
            data_quality = self._data_quality(team_a, team_b, str(vegas_row.get("odds_source", "")))
            certainty_score = max(0.0, (recommended_prob - 0.5) * 2)
            underdog = team_a if team_a["seed"] > team_b["seed"] else team_b
            underdog_prob = final_prob if underdog["team_name"] == team_a["team_name"] else 1 - final_prob
            underdog_popularity = float(underdog["pick_popularity"])
            upset_flag = bool(
                underdog_prob >= 0.35
                and abs(team_a["adj_em"] - team_b["adj_em"]) <= 10
                and (underdog_prob - underdog_popularity) > 0
            )
            upset_team = underdog["team_name"] if upset_flag else ""
            fair_edge = final_prob - vegas_prob
            raw_market_gap = model_prob - vegas_prob
            disagreement_score = abs(raw_market_gap) + min(abs(result["spread_edge"]) / 10, 1.5)
            volatility_score = self._volatility_score(team_a, team_b, float(vegas_row.get("over_under", 0.0)), recommended_prob)
            edge_score = self._edge_score(
                recommended_prob=recommended_prob,
                certainty_score=certainty_score,
                leverage_score=leverage_score,
                spread_edge=result["spread_edge"],
                disagreement_score=disagreement_score,
                volatility_score=volatility_score,
                live_odds=has_live_market_source(str(vegas_row.get("odds_source", ""))),
                upset_flag=upset_flag,
            )
            pick_grade = self._pick_grade(edge_score, certainty_score, upset_flag)

            predictions.append(
                MatchupPrediction(
                    game_id=game["game_id"],
                    round_name=game["round_name"],
                    region=game["region"],
                    team_a_id=game["team_a"],
                    team_b_id=game["team_b"],
                    team_a_name=team_a["team_name"],
                    team_b_name=team_b["team_name"],
                    team_a_seed=int(team_a["seed"]),
                    team_b_seed=int(team_b["seed"]),
                    expected_margin=round(expected_margin, 2),
                    model_spread=round(result["model_spread"], 2),
                    blended_spread=round(result["blended_spread"], 2),
                    vegas_spread=round(result["vegas_spread"], 2),
                    spread_edge=round(result["spread_edge"], 2),
                    over_under=round(float(vegas_row.get("over_under", 0.0)), 1),
                    projected_total=round(result["projected_total"], 1),
                    projected_team_a_score=round(result["projected_team_a_score"], 1),
                    projected_team_b_score=round(result["projected_team_b_score"], 1),
                    odds_source=str(vegas_row.get("odds_source", "")),
                    model_prob=round(model_prob, 3),
                    vegas_prob=round(vegas_prob, 3),
                    context_prob=round(context_prob, 3),
                    final_prob=round(final_prob, 3),
                    recommended_prob=round(recommended_prob, 3),
                    certainty_score=round(certainty_score, 3),
                    leverage_score=round(leverage_score, 3),
                    market_edge=round(fair_edge, 3),
                    disagreement_score=round(disagreement_score, 3),
                    volatility_score=round(volatility_score, 3),
                    edge_score=round(edge_score, 1),
                    pick_grade=pick_grade,
                    data_quality=data_quality,
                    upset_flag=upset_flag,
                    upset_team=upset_team,
                ).to_dict()
            )

        return pd.DataFrame(predictions)

    def score_teams(
        self,
        team_a: pd.Series | dict,
        team_b: pd.Series | dict,
        vegas_spread: float | None = None,
        vegas_prob: float | None = None,
        over_under: float | None = None,
        odds_source: str = "",
    ) -> dict[str, float]:
        team_a = pd.Series(team_a)
        team_b = pd.Series(team_b)
        vegas_spread_value = float(vegas_spread or 0.0)
        base_margin = self._base_margin(team_a, team_b)
        expected_margin = base_margin
        model_prob = logistic_probability(base_margin, LOGISTIC_SCALE)
        context_prob = self._context_probability(team_a, team_b)
        live_market = vegas_prob is not None and has_live_market_source(odds_source)
        reliable_kenpom = team_a.get("data_source", "seed_fallback") != "seed_fallback" and team_b.get("data_source", "seed_fallback") != "seed_fallback"

        if vegas_prob is None:
            final_prob = clamp_probability(
                (self.weights.model / (self.weights.model + self.weights.context)) * model_prob
                + (self.weights.context / (self.weights.model + self.weights.context)) * context_prob
            )
            vegas_prob = model_prob
        else:
            if live_market and reliable_kenpom:
                market_weight, model_weight, context_weight = 0.55, 0.35, 0.10
            elif live_market:
                market_weight, model_weight, context_weight = 0.68, 0.22, 0.10
            else:
                market_weight, model_weight, context_weight = self.weights.vegas, self.weights.model, self.weights.context
            final_prob = clamp_probability(
                model_weight * model_prob
                + market_weight * float(vegas_prob)
                + context_weight * context_prob
            )

        projected_total = self._project_total(team_a, team_b, over_under=over_under, odds_source=odds_source)
        projected_team_a_score, projected_team_b_score = self._project_score_pair(-self._margin_from_probability(final_prob), projected_total)

        return {
            "expected_margin": expected_margin,
            "model_spread": -base_margin,
            "blended_spread": -self._margin_from_probability(final_prob),
            "vegas_spread": vegas_spread_value,
            "spread_edge": vegas_spread_value - (-base_margin),
            "projected_total": projected_total,
            "projected_team_a_score": projected_team_a_score,
            "projected_team_b_score": projected_team_b_score,
            "model_prob": model_prob,
            "vegas_prob": float(vegas_prob),
            "context_prob": context_prob,
            "final_prob": final_prob,
        }

    @staticmethod
    def _base_margin(team_a: pd.Series, team_b: pd.Series) -> float:
        raw_margin = (team_a["adj_em"] - team_b["adj_em"]) * 0.72
        tempo_adjustment = (team_a["tempo"] - team_b["tempo"]) * 0.03
        sos_adjustment = (team_a["sos"] - team_b["sos"]) * 0.20
        recency_adjustment = (team_a["recent_form"] - team_b["recent_form"]) * 1.25
        efficiency_matchup = ((team_a["adj_o"] - team_b["adj_d"]) - (team_b["adj_o"] - team_a["adj_d"])) * 0.18
        seed_gap = float(team_b["seed"]) - float(team_a["seed"])
        either_fallback = team_a.get("data_source", "seed_fallback") == "seed_fallback" or team_b.get("data_source", "seed_fallback") == "seed_fallback"
        seed_prior = seed_gap * (0.82 if either_fallback else 0.36)
        return raw_margin + tempo_adjustment + sos_adjustment + recency_adjustment + efficiency_matchup + seed_prior

    @staticmethod
    def _context_probability(team_a: pd.Series, team_b: pd.Series) -> float:
        score = (
            (team_a["tempo"] - team_b["tempo"]) * 0.003
            + (team_a["sos"] - team_b["sos"]) * 0.03
            + (team_a["efg"] - team_b["efg"]) * 0.01
            - (team_a["tov"] - team_b["tov"]) * 0.01
            + (team_a["orb"] - team_b["orb"]) * 0.008
            + (team_a["ftr"] - team_b["ftr"]) * 0.004
        )
        return clamp_probability(0.5 + score)

    @staticmethod
    def _edge_score(
        recommended_prob: float,
        certainty_score: float,
        leverage_score: float,
        spread_edge: float,
        disagreement_score: float,
        volatility_score: float,
        live_odds: bool,
        upset_flag: bool,
    ) -> float:
        score = (
            recommended_prob * 26
            + certainty_score * 26
            + max(0.0, leverage_score) * 18
            + min(abs(spread_edge), 12) * 1.35
            + min(disagreement_score, 1.5) * 6
            + (6 if live_odds else 0)
            + (5 if upset_flag else 0)
            - volatility_score * 7
        )
        return score

    @staticmethod
    def _pick_grade(edge_score: float, certainty_score: float, upset_flag: bool) -> str:
        if edge_score >= 48 and (certainty_score >= 0.28 or upset_flag):
            return "A"
        if edge_score >= 40 and certainty_score >= 0.16:
            return "B"
        if edge_score >= 32:
            return "C"
        return "D"

    @staticmethod
    def _data_quality(team_a: pd.Series, team_b: pd.Series, odds_source: str) -> str:
        reliable_kenpom = team_a.get("data_source", "seed_fallback") != "seed_fallback" and team_b.get("data_source", "seed_fallback") != "seed_fallback"
        live_odds = has_live_market_source(odds_source)
        if reliable_kenpom and live_odds:
            return "Strong"
        if reliable_kenpom or live_odds:
            return "Medium"
        return "Thin"

    @staticmethod
    def _volatility_score(team_a: pd.Series, team_b: pd.Series, over_under: float, recommended_prob: float) -> float:
        tempo_factor = abs(float(team_a.get("tempo", 0.0)) - float(team_b.get("tempo", 0.0))) / 12
        total_factor = max(0.0, (over_under - 145) / 20) if over_under else 0.15
        coinflip_factor = max(0.0, 0.62 - recommended_prob) * 2.2
        return tempo_factor + total_factor + coinflip_factor

    @staticmethod
    def _margin_from_probability(probability: float) -> float:
        probability = clamp_probability(probability)
        return LOGISTIC_SCALE * math.log(probability / (1 - probability))

    @staticmethod
    def _project_total(team_a: pd.Series, team_b: pd.Series, over_under: float | None = None, odds_source: str = "") -> float:
        avg_tempo = (float(team_a.get("tempo", 70.0)) + float(team_b.get("tempo", 70.0))) / 2
        team_a_ppp = (float(team_a.get("adj_o", 110.0)) + float(team_b.get("adj_d", 100.0))) / 200
        team_b_ppp = (float(team_b.get("adj_o", 110.0)) + float(team_a.get("adj_d", 100.0))) / 200
        recent_boost = (float(team_a.get("recent_form", 0.0)) + float(team_b.get("recent_form", 0.0))) * 1.1
        projected_total = avg_tempo * (team_a_ppp + team_b_ppp) + recent_boost
        market_total = float(over_under or 0.0)
        if market_total > 0 and has_live_market_source(odds_source):
            # Blend toward the market total to keep the score model from getting too aggressive on O/U edges.
            projected_total = projected_total * 0.58 + market_total * 0.42
        return max(118.0, min(172.0, projected_total))

    @staticmethod
    def _project_score_pair(spread: float, projected_total: float) -> tuple[float, float]:
        team_a_score = (projected_total / 2) - (spread / 2)
        team_b_score = projected_total - team_a_score
        return team_a_score, team_b_score
