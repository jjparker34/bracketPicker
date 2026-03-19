from __future__ import annotations

from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from src.models.matchup_model import MatchupModel


ROUND_ORDER = ["Round of 64", "Round of 32", "Sweet 16", "Elite 8", "Final Four", "Championship"]


class TournamentSimulator:
    def __init__(self, teams_df: pd.DataFrame, games_df: pd.DataFrame, odds_df: pd.DataFrame):
        self.teams_df = teams_df.copy()
        self.games_df = games_df.copy()
        self.odds_df = odds_df.copy()
        self.team_lookup = teams_df.set_index("team_id").to_dict(orient="index")
        self.first_round_games = games_df.sort_values(["region", "slot"]).to_dict(orient="records")
        self.first_round_odds = odds_df.set_index("game_id").to_dict(orient="index")
        self.model = MatchupModel()

    def simulate(self, runs: int, seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
        rng = np.random.default_rng(seed)
        advancement_counts: dict[str, Counter] = defaultdict(Counter)
        champion_counts: Counter = Counter()
        round_upset_counts: Counter = Counter()

        for _ in range(runs):
            regional_champs: list[str] = []
            for region in sorted(self.teams_df["region"].unique()):
                region_games = [game for game in self.first_round_games if game["region"] == region]
                round64_winners = self._play_games(region_games, "Round of 64", rng, advancement_counts, round_upset_counts)
                round32_winners = self._play_team_list(round64_winners, "Round of 32", rng, advancement_counts, round_upset_counts)
                sweet16_winners = self._play_team_list(round32_winners, "Sweet 16", rng, advancement_counts, round_upset_counts)
                elite8_winners = self._play_team_list(sweet16_winners, "Elite 8", rng, advancement_counts, round_upset_counts)
                regional_champs.extend(elite8_winners)

            final_four_winners = self._play_team_list(regional_champs, "Final Four", rng, advancement_counts, round_upset_counts)
            champion = self._play_team_list(final_four_winners, "Championship", rng, advancement_counts, round_upset_counts)[0]
            champion_counts[champion] += 1

        advancement_rows = []
        for team_id, team in self.team_lookup.items():
            counts = advancement_counts[team_id]
            row = {
                "team_id": team_id,
                "team_name": team["team_name"],
                "seed": team["seed"],
                "region": team["region"],
            }
            for round_name in ROUND_ORDER:
                row[round_name] = round(counts[round_name] / runs, 3)
            row["Champion"] = round(champion_counts[team_id] / runs, 3)
            advancement_rows.append(row)

        upset_rows = self._build_upset_summary(round_upset_counts, runs)
        advancement_df = pd.DataFrame(advancement_rows).sort_values(["Champion", "Final Four", "Elite 8"], ascending=False)
        return advancement_df, upset_rows

    def _play_games(
        self,
        games: list[dict],
        round_name: str,
        rng: np.random.Generator,
        advancement_counts: dict[str, Counter],
        round_upset_counts: Counter,
    ) -> list[str]:
        winners: list[str] = []
        for game in games:
            team_a_id = game["team_a"]
            team_b_id = game["team_b"]
            odds_row = self.first_round_odds.get(game["game_id"], {})
            result = self.model.score_teams(
                self.team_lookup[team_a_id],
                self.team_lookup[team_b_id],
                vegas_spread=odds_row.get("spread"),
                vegas_prob=odds_row.get("implied_prob_team_a"),
                odds_source=odds_row.get("odds_source", ""),
            )
            winner = team_a_id if rng.random() < result["final_prob"] else team_b_id
            self._record_winner(team_a_id, team_b_id, winner, round_name, advancement_counts, round_upset_counts)
            winners.append(winner)
        return winners

    def _play_team_list(
        self,
        teams: list[str],
        round_name: str,
        rng: np.random.Generator,
        advancement_counts: dict[str, Counter],
        round_upset_counts: Counter,
    ) -> list[str]:
        winners: list[str] = []
        for index in range(0, len(teams), 2):
            team_a_id = teams[index]
            team_b_id = teams[index + 1]
            result = self.model.score_teams(self.team_lookup[team_a_id], self.team_lookup[team_b_id])
            winner = team_a_id if rng.random() < result["final_prob"] else team_b_id
            self._record_winner(team_a_id, team_b_id, winner, round_name, advancement_counts, round_upset_counts)
            winners.append(winner)
        return winners

    def _record_winner(
        self,
        team_a_id: str,
        team_b_id: str,
        winner_id: str,
        round_name: str,
        advancement_counts: dict[str, Counter],
        round_upset_counts: Counter,
    ) -> None:
        advancement_counts[winner_id][self._next_round_name(round_name)] += 1
        loser_id = team_b_id if winner_id == team_a_id else team_a_id
        winner = self.team_lookup[winner_id]
        loser = self.team_lookup[loser_id]
        if winner["seed"] > loser["seed"]:
            round_upset_counts[round_name] += 1

    @staticmethod
    def _next_round_name(current_round: str) -> str:
        round_index = ROUND_ORDER.index(current_round)
        if round_index + 1 >= len(ROUND_ORDER):
            return "Champion"
        return ROUND_ORDER[round_index + 1]

    @staticmethod
    def _build_upset_summary(round_upset_counts: Counter, runs: int) -> pd.DataFrame:
        opportunities = {
            "Round of 64": 32,
            "Round of 32": 16,
            "Sweet 16": 8,
            "Elite 8": 4,
            "Final Four": 2,
            "Championship": 1,
        }
        rows = []
        for round_name in ROUND_ORDER:
            rows.append(
                {
                    "round_name": round_name,
                    "upset_rate": round(round_upset_counts[round_name] / (runs * opportunities[round_name]), 3),
                }
            )
        return pd.DataFrame(rows)
