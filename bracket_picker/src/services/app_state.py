from __future__ import annotations

from dataclasses import dataclass
from io import StringIO

import pandas as pd
import streamlit as st

from src.config import DEFAULT_RANDOM_SEED, DEFAULT_SIMULATION_RUNS
from src.models.matchup_model import MatchupModel
from src.services.data_service import DataBundle, DataService
from src.simulation.engine import TournamentSimulator
from src.strategy.recommendations import build_pick_recommendations


APP_DATA_VERSION = "2026-bracket-v18-market-calibration"


@dataclass
class AppData:
    bundle: DataBundle
    predictions: pd.DataFrame
    recommendations: pd.DataFrame


@st.cache_data(show_spinner=False)
def get_sample_app_data() -> AppData:
    service = DataService()
    bundle = service.load_sample_bundle()
    model = MatchupModel()
    predictions = model.predict_games(bundle.teams, bundle.games, bundle.odds)
    recommendations = build_pick_recommendations(predictions)
    return AppData(bundle=bundle, predictions=predictions, recommendations=recommendations)


def build_uploaded_app_data(teams_file=None, games_file=None, odds_file=None) -> AppData:
    service = DataService()
    bundle = service.load_uploaded_bundle(teams_file=teams_file, games_file=games_file, odds_file=odds_file)
    model = MatchupModel()
    predictions = model.predict_games(bundle.teams, bundle.games, bundle.odds)
    recommendations = build_pick_recommendations(predictions)
    return AppData(bundle=bundle, predictions=predictions, recommendations=recommendations)


@st.cache_data(show_spinner=False)
def get_default_simulation_results(teams_csv: str, games_csv: str, odds_csv: str, runs: int = DEFAULT_SIMULATION_RUNS, seed: int = DEFAULT_RANDOM_SEED):
    teams = pd.read_csv(StringIO(teams_csv))
    games = pd.read_csv(StringIO(games_csv))
    odds = pd.read_csv(StringIO(odds_csv))
    simulator = TournamentSimulator(teams, games, odds)
    return simulator.simulate(runs=runs, seed=seed)


def get_active_app_data() -> AppData:
    if st.session_state.get("app_data_version") != APP_DATA_VERSION:
        st.session_state.app_data = get_sample_app_data()
        st.session_state.app_data_version = APP_DATA_VERSION
    elif "app_data" not in st.session_state:
        st.session_state.app_data = get_sample_app_data()
    return st.session_state.app_data


def set_active_app_data(app_data: AppData) -> None:
    st.session_state.app_data = app_data
    st.session_state.app_data_version = APP_DATA_VERSION
