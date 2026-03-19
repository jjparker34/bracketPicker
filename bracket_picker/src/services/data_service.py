from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from src.adapters.csv_adapter import CSVAdapter
from src.services.sample_data import generate_first_round_games, generate_sample_odds, generate_sample_teams


REQUIRED_TEAM_COLUMNS = {
    "team_id",
    "team_name",
    "seed",
    "region",
    "adj_o",
    "adj_d",
    "tempo",
    "sos",
    "efg",
    "tov",
    "orb",
    "ftr",
    "recent_form",
    "pick_popularity",
}
REQUIRED_GAME_COLUMNS = {"game_id", "round_name", "slot", "region", "team_a", "team_b"}
REQUIRED_ODDS_COLUMNS = {
    "game_id",
    "spread",
    "moneyline_team_a",
    "moneyline_team_b",
    "implied_prob_team_a",
    "implied_prob_team_b",
}


@dataclass
class DataBundle:
    teams: pd.DataFrame
    games: pd.DataFrame
    odds: pd.DataFrame


class DataService:
    def load_sample_bundle(self) -> DataBundle:
        teams = generate_sample_teams()
        games = generate_first_round_games(teams)
        odds = generate_sample_odds(teams, games)
        return DataBundle(teams=teams, games=games, odds=odds)

    def load_uploaded_bundle(self, teams_file=None, games_file=None, odds_file=None) -> DataBundle:
        sample = self.load_sample_bundle()
        teams = self._use_or_default(teams_file, sample.teams, REQUIRED_TEAM_COLUMNS)
        games = self._use_or_default(games_file, sample.games, REQUIRED_GAME_COLUMNS)
        odds = self._use_or_default(odds_file, sample.odds, REQUIRED_ODDS_COLUMNS)
        return DataBundle(teams=teams, games=games, odds=odds)

    @staticmethod
    def validate_frame(frame: pd.DataFrame, required_columns: set[str]) -> list[str]:
        missing = sorted(required_columns.difference(frame.columns))
        return missing

    def _use_or_default(self, file, default_df: pd.DataFrame, required_columns: set[str]) -> pd.DataFrame:
        if file is None:
            return default_df.copy()
        frame = CSVAdapter.load(file)
        missing = self.validate_frame(frame, required_columns)
        if missing:
            raise ValueError(f"Missing required columns: {', '.join(missing)}")
        return frame
