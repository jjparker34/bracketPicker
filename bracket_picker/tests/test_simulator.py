from src.services.data_service import DataService
from src.simulation.engine import TournamentSimulator


def test_simulation_outputs_are_probability_tables():
    bundle = DataService().load_sample_bundle()
    advancement_df, upset_df = TournamentSimulator(bundle.teams, bundle.games, bundle.odds).simulate(runs=200, seed=2026)
    assert len(advancement_df) == 64
    assert advancement_df["Champion"].between(0, 1).all()
    assert not upset_df.empty
    assert upset_df["upset_rate"].between(0, 1).all()
